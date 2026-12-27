"""내 글이 목표 검색어에서 몇 위인지 날마다 재서 쌓는다.

제목·글자수를 바꾼 것이 효과가 있었는지 알려면 순위를 시간에 걸쳐
봐야 한다. 하루치 순위는 아무것도 말해 주지 않는다.

등록은 받지 않는다. RSS에서 최근 글을 집어 제목에서 목표 검색어를
뽑아낸다. 사람이 손댈 것이 없어야 빠뜨리지 않는다.

검색 결과는 로그인 없이 긁는다. 인증키가 필요 없다.

2026-12-26부터 '블로그'가 아니라 '글'을 센다. 전에는 화면에서 내 블로그 주소가 처음 나오는
자리를 그 검색어를 쓴 모든 글에 똑같이 적었다. 그래서 '연희동 카페'로 쓴 글 여섯 편이 전부
1위로 찍혔다(실제로는 12월 4일 글 한 편만 떠 있었다). 이제 검색어마다 화면을 한 번만 열고,
거기 뜬 내 글의 번호와 자리를 있는 그대로 적는다.

data/ranks-by-query.json
  posts    {글번호: {title, date, name, keywords}}
  queries  {검색어: {monthly, days: {날짜: {all: [[자리, 글번호]…], n, tab: [[자리, 글번호]…], where: {칸: [글번호…]}}},
                     old: {날짜: [통합검색, 블로그 탭]}}}
  days의 all은 통합검색의 블로그 글 묶음, tab은 블로그 탭. 못 읽은 화면은 칸 자체가 없다(빈 목록은 '안 떴음').
  old는 12월 25일까지의 옛 기록이다. 어느 글의 자리인지 모르고 '내 블로그에서 가장 위에 뜬 글'이라는 것만 안다.
"""

import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import searchad  # noqa: E402
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
STORE = DATA / "ranks-by-query.json"
OLD_STORE = DATA / "ranks.json"        # 12월 25일까지의 기록. 더 쓰지 않고 읽기만 한다

BLOG_ID = "haranalice"
KEEP_POSTS = 24          # 최근 글 몇 편까지 좇을지
KEEP_DAYS = 90           # 기록을 며칠치 남길지
PAST_DAYS = 120          # 24편 밖으로 밀려난 글의 제목과 날짜를 남기는 날수
KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# 업종어를 고르는 차례. 앞자리일수록 먼저 고른다.
#
# 맨 앞의 것을 집던 때는 '빙수 맛집 카페 틸데'에서 '맛집'을 골라
# '후암동 맛집'을 쟀다. 카페 글인데 맛집으로 잰 셈이다. 자리가 아니라
# 구체성으로 고른다 — 무엇을 파는지가 가장 또렷한 말이 먼저다.
TYPE_TIERS = [
    # 1. 무엇을 파는지
    ["빙수", "파르페", "젤라또", "바베큐", "야장", "곱창", "막창", "삼겹살",
     "국수", "칼국수", "쌀국수", "냉면", "파스타", "라멘", "우동", "초밥",
     "돈까스", "치킨", "피자", "김밥", "떡볶이", "덮밥", "약과", "소금빵", "케이크"],
    # 2. 어떤 집인지 · 무엇으로 내리는지
    #    '핸드드립 맛집'이라 적었더니 '맛집'을 집어 '상수동 맛집'을 쟀다.
    #    카페 글을 맛집으로 잰 셈이다. 커피 말들도 업종 노릇을 한다.
    ["북카페", "LP카페", "한옥카페", "감성카페", "대형카페", "베이커리", "브런치",
     "디저트", "찻집", "와인바", "위스키바", "이자카야", "고기집", "빵집",
     "포차", "호프",
     "핸드드립", "드립커피", "스페셜티", "로스터리", "에스프레소", "무인카페"],
    # 3. 뭉뚱그린 말. 위에 아무것도 없을 때만 쓴다.
    ["카페", "맛집", "술집", "바", "펍", "레스토랑"],
]
TYPE_WORDS_ALL = [w for tier in TYPE_TIERS for w in tier]

# 제목 끝에 붙는 일반 낱말. 가게 이름이 아니다.
GENERIC_TAIL = {"본점", "지점", "점", "커피", "집", "식당", "펍",
                "가게", "공간", "방문", "위치",
                # 의도어. '내돈내산 솔직후기'로 끝나는 제목에서 '솔직후기'를
                # 가게 이름으로 집어 순위를 재고 있었다.
                "후기", "솔직후기", "내돈내산", "추천", "강추", "리뷰",
                "데이트", "코스", "신상", "오픈", "가오픈"} | set(TYPE_WORDS_ALL)

# 가게 이름 자리에 오면 안 되는 꼴. 꾸밈말과 풀이말이다.
# '감각적인 카페 바'에서 '감각적인'을 가게 이름으로 집은 일이 있었다.
NOT_A_NAME = re.compile(r"(적인|스러운|다운|같은|좋은|는|은|던|한|인|의|게|서|고|며|기|듯)$")

# 가게 이름처럼 보이지만 일상어로도 흔한 말. 이걸로 순위를 재면 남의 글이
# 잔뜩 잡혀 아무 뜻이 없다. 2026-09-05 첫 수집에서 '종묘', '프로젝트',
# '위사'가 목표 검색어로 잡혔다.
TOO_COMMON = {
    "종묘", "프로젝트", "익스프레스", "하우스", "가든", "스튜디오", "로스터리",
    "공장", "클럽", "라운지", "테라스", "정원", "다방", "골목", "시장", "광장",
    "공원", "거리", "비가", "운치", "오늘", "그날", "역시", "사람", "이야기",
    "시간", "하루", "우리", "여기", "그곳", "동네", "서울", "주말", "산책",
}
MIN_NAME_LEN = 3          # 두 글자 이름은 우연히 겹치기 쉬워 뺀다

# 동네 이름 판별.
#
# 처음에는 [가-힣]{2,4}(동|가) 하나로 봤는데, '커피가 맛있는'의 '커피가'가
# 걸렸다. 앞 두 글자 '커피' + 조사 '가'를 '종로1가' 같은 법정동으로 본 것이다.
# 그래서 2026-09-10 로그에 '커피가 카페 없음'이 찍혔다.
# '가'로 끝나는 법정동은 앞에 숫자가 붙으므로(종로1가·한강로3가) 숫자를 요구한다.
AREA_RE = re.compile(r"[가-힣]{2,4}동\d*가?|[가-힣]{2,5}\d+가")

# '동'으로 끝나지 않는 동네도 제목에 자주 쓴다. 이것들이 안 잡혀
# '여의도 맛집', '해방촌 카페' 같은 목표 검색어를 놓치고 있었다.
AREA_WORDS = {
    "합정", "여의도", "해방촌", "서촌", "북촌", "성수", "서울숲", "뚝섬",
    "연남", "연희", "홍대", "을지로", "명동", "종로", "신촌", "이대", "압구정",
    "청담", "삼청", "익선", "후암", "한남", "이태원", "강남", "역삼",
    "마포", "문래", "망원", "상수", "서교", "구산", "응암", "불광",
    "연신내", "가산", "독산", "효창공원", "봉천", "신림", "화곡", "등촌",
    "제기", "성북", "삼선", "당산", "송파", "잠실", "방이", "공덕",
    "아현", "충무로", "신당", "용산", "삼각지", "가로수길", "성수동",
    "노원", "수유", "왕십리", "건대", "청파", "남영", "영등포",
    "동대문역사문화공원", "동대문", "후암시장", "광장시장", "경리단길",
}


# 역 이름도 동네 노릇을 한다. '구산역 카페'로 찾는 사람이 있다.
STATION_RE = re.compile(r"[가-힣]{2,5}역")


# 동네 뒤에도 조사가 붙는다. '후암동에 2호점을'의 '후암동에'가 안 걸려
# 목표 검색어가 통째로 비던 일이 있었다.
AREA_JOSA = re.compile(r"(에서|으로|에|은|는|이|가|의|도|와|과|까지|부터|쪽)$")


def looks_area(w):
    return (bool(AREA_RE.fullmatch(w))
            or w in AREA_WORDS
            or bool(STATION_RE.fullmatch(w)))


def bare_area(word):
    """조사를 떼고 동네 이름만 남긴다.

    떼기 전에 먼저 그대로 맞는지 본다. '여의도'의 '도'를 조사로 보고 떼면
    '여의'가 되어 동네가 사라진다. 실제로 '여의도 찻집'을 통째로 놓쳤다.
    """
    if looks_area(word):
        return word
    cut = AREA_JOSA.sub("", word)
    return cut if len(cut) >= 2 and looks_area(cut) else word


def is_area(word):
    return looks_area(word) or looks_area(bare_area(word))

POST_RE = re.compile(r"(?s)<item>(.*?)</item>")
TITLE_RE = re.compile(r"(?s)<title><!\[CDATA\[(.*?)\]\]></title>")
LINK_RE = re.compile(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>")
DATE_RE = re.compile(r"<pubDate>(.*?)</pubDate>")

# 검색 결과에서 블로그 아이디를 순서대로 뽑는다. 주소가 /로 이스케이프
# 되어 오므로 먼저 풀어야 한다. 안 풀면 아이디를 'u002F…'로 잘못 읽는다.
BLOG_LINK_RE = re.compile(r"blog\.naver\.com/([A-Za-z0-9_\-]+)/(\d{6,})")


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=25) as resp:
        return resp.read().decode("utf-8", "replace")


def recent_posts():
    """RSS에서 최근 글의 제목·번호·날짜를 뽑는다."""
    try:
        xml = fetch(f"https://rss.blog.naver.com/{BLOG_ID}.xml")
    except Exception as exc:
        print(f"RSS를 읽지 못했습니다: {exc}", file=sys.stderr)
        return []

    posts = []
    for block in POST_RE.findall(xml)[:KEEP_POSTS]:
        match = TITLE_RE.search(block)
        title = match.group(1).strip() if match else ""
        link = LINK_RE.search(block)
        log_no = ""
        if link:
            found = re.search(rf"{BLOG_ID}/(\d+)", link.group(1))
            log_no = found.group(1) if found else ""
        when = ""
        stamp = DATE_RE.search(block)
        if stamp:
            try:
                when = datetime.strptime(
                    stamp.group(1)[5:16], "%d %b %Y").date().isoformat()
            except ValueError:
                when = ""
        if title and log_no:
            posts.append({"logNo": log_no, "title": title, "date": when})
    return posts


def tokens(text):
    """괄호 속과 기호를 걷어내고 낱말로 자른다. 가게 이름 뒤에 붙는 안 보이는 글자(U+FE0E)도 떨어진다."""
    text = re.sub(r"\([^)]*\)", " ", text)
    return [w for w in re.sub(r"[^\w가-힣A-Za-z0-9 ]|[\uFE0E\uFE0F]", " ", text).split() if w]


def known_names():
    """레이더가 아는 가게 이름들(붙여 쓴 꼴). 두 낱말짜리 이름을 어디까지 끊을지 여기서 본다."""
    out = set()
    for name in ("shops", "kakao-new", "naver-new"):
        try:
            data = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for row in data.get("rows") or data.get("places") or []:
            raw = row[0] if isinstance(row, list) else row.get("name")
            out.add("".join(re.sub(r"\([^)]*\)", " ", str(raw or "")).split()).lower())
    return out


_KNOWN = None
# 이름 앞에 붙어 업종을 꾸미는 말. '연남동 루프탑 와인바 이테티'의 '루프탑'.
BEFORE_NAME = set(TYPE_WORDS_ALL) | {"루프탑", "신상", "감성", "대형", "조용한", "이색", "숨은"}


def front_name(title):
    """요즘 제목은 '동네 업종 가게이름 설명' 꼴이다. 동네와 업종 바로 다음이 가게 이름이다.

    2026-12-26까지는 이모지 뒤나 제목 끝에서 이름을 찾았다. 그 규칙은 옛 제목
    ('…빙수 맛집 카페⛅ 틸데')에 맞춘 것이라, 요즘 제목에서는 '크레페', '감각적인',
    'LP음악' 같은 설명을 가게 이름으로 집었다.
    """
    global _KNOWN
    sep = next((c for c in ("ㅣ", "|", "｜") if c in title), "")
    head = title.split(sep)[0] if sep else title
    words = tokens(head)
    i = 0
    while i < len(words) and is_area(words[i]):
        i += 1
    if not i and len(words) > 1 and words[1] in TYPE_WORDS_ALL:      # '서래마을 맛집 …', '양재천 카페 …'
        i = 1
    kinds = i
    # '연희동 크리스마스 케이크 맛집 애니브'처럼 업종이 조금 뒤에 나오기도 한다. 앞 네 낱말 안에서 찾는다.
    at = next((j for j in range(i, min(len(words), i + 4)) if words[j] in TYPE_WORDS_ALL), None) if i else None
    if at is not None:
        i = at + 1
    while i < len(words) and words[i] in BEFORE_NAME:
        i += 1
    if not i or i >= len(words):                  # 동네로도 업종으로도 시작하지 않거나, 뒤에 남은 말이 없다
        return ""
    if i == kinds and not sep:                    # '서촌 우마뭉 …'처럼 업종이 없으면 다음 낱말 하나만 본다
        return "" if NOT_A_NAME.search(words[i]) or re.search(r"호점|[을를]$", words[i]) else words[i]
    rest = words[i:]
    if sep and len(rest) <= 4:                    # ㅣ 앞은 통째로 이름이다
        return " ".join(rest)
    if _KNOWN is None:
        _KNOWN = known_names()
    for n in (3, 2):                              # '피아짜 안티카'처럼 두세 낱말짜리로 등록된 이름
        if len(rest) >= n and "".join(rest[:n]).lower() in _KNOWN:
            while n > 1 and (is_area(rest[n - 1]) or rest[n - 1].endswith("점")):     # '크레페보이 연희'
                n -= 1
            return " ".join(rest[:n])
    return rest[0]


def shop_name(title):
    """제목에서 가게 이름을 집는다. 요즘 꼴이 아니면 옛 꼴(이모지 뒤가 이름)로 본다."""
    got = front_name(title)
    if got and got not in TOO_COMMON and got not in GENERIC_TAIL:
        return got
    marks = list(re.finditer(r"[\U0001F300-\U0001FAFF☀-➿]", title))
    if marks:
        bits = [w for w in tokens(title[marks[-1].end():]) if w not in GENERIC_TAIL and not NOT_A_NAME.search(w)]
        if bits and not is_area(bits[0]):
            return bits[0] if len(bits[0]) >= MIN_NAME_LEN or len(bits) < 2 else f"{bits[0]} {bits[1]}"
    return ""


def target_keywords(title):
    """제목에서 이 글이 노렸을 검색어를 뽑는다. (검색어들, 가게 이름)

    사람들이 실제로 치는 말은 '동네 + 업종'과 가게 이름이다.
    낱말 단위로만 본다. '유진막국수'를 '유진막 국수'로 쪼개던 실수를
    되풀이하지 않기 위해서다.
    """
    words = tokens(title)
    if not words:
        return [], ""
    out = []
    areas = [bare_area(w) for w in words if is_area(w)]

    # 업종어는 자리가 아니라 구체성으로 고른다. 둘까지 재서 결과로 판단한다 —
    # 어느 쪽이 걸릴지는 미리 알 수 없고 재보면 알 수 있는 일이다.
    kinds = []
    for tier in TYPE_TIERS:
        for w in words:
            if w in tier and w not in kinds:
                kinds.append(w)
    if "카페" not in kinds and any(k.endswith("카페") for k in kinds):      # '한옥카페'만 적었어도 '서촌 카페'로 찾는다
        kinds.append("카페")
    # 카페 글에 '맛집'을 같이 달지 않는다. 찾는 사람이 다르다 —
    # '상수동 맛집'을 치는 사람은 밥집을 찾는 것이지 카페를 찾는 것이 아니다.
    if "카페" in kinds:
        for weak in ("맛집", "바"):
            if weak in kinds:
                kinds.remove(weak)

    # 동네를 하나도 못 찾았으면 첫 낱말을 동네로 본다. 내 제목은 늘
    # 동네로 시작한다. '까치산 카페 맥파이마운틴'의 까치산이 표에 없어
    # 목표 검색어가 가게 이름 하나뿐이던 일이 있었다.
    if not areas and kinds:
        head = words[0]
        if (re.fullmatch(r"[가-힣]{2,5}", head) and head not in TYPE_WORDS_ALL
                and head not in TOO_COMMON and not NOT_A_NAME.search(head)):
            areas = [head]

    for kind in kinds[:2]:
        if areas:
            out.append(f"{areas[0]} {kind}")

    name = shop_name(title)
    if name:
        # '하긴', '결', '러프'처럼 짧은 이름은 그냥 치면 딴 뜻이 나온다. 사람들도 동네를 붙여 찾는다.
        short = len("".join(name.split())) < MIN_NAME_LEN or name.lower() == "ddd"
        q = f"{areas[0]} {name}" if short and areas else name
        if q not in out:
            out.append(q)
    return out[:4], name


def breath():
    """검색 사이에 쉬는 시간(초).

    0.8초로 규칙적으로 두드리면 기계로 보인다. 사람이 검색하는 속도에 가깝게
    2~5초로 늘리고 들쭉날쭉하게 둔다. 마흔 번이면 2분 남짓 더 걸리지만,
    한 회차를 통째로 날리는 것보다 낫다.
    """
    return random.uniform(2.0, 5.0)


def look(query, attempts=3):
    """검색어 하나의 두 화면을 읽는다. {"all": …, "n": …, "where": …, "tab": …}. 못 읽은 화면은 빠진다.

    '상수동 카페'는 블로그 탭 1위인데 통합검색에는 아예 없었다. 유입분석을 보면 통합검색이
    19.2%, 블로그 검색이 8.2%다. 사람이 더 많이 오는 쪽까지 둘 다 잰다.

    네이버는 한 IP에서 검색이 잦으면 빈 화면을 준다. 2026-09-12에 마흔 번을 내리 그렇게 받아
    순위가 다 무너진 것처럼 찍혔다. 그래서 빈 화면이면 쉬었다 다시 묻고, 그래도 비면 안 적는다.
    """
    q = urllib.parse.quote(query)
    out = {}
    for surface, url in (("tab", f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q}"),
                         ("all", f"https://search.naver.com/search.naver?query={q}")):
        for attempt in range(1, attempts + 1):
            try:
                html = fetch(url)
            except Exception:
                html = ""
            secs = serp.sections(html)
            posts = serp.main_posts(html)
            if posts or secs["_order"]:
                out[surface] = [[i + 1, n] for i, (b, n) in enumerate(posts) if b.lower() == BLOG_ID]
                if surface == "all":
                    out["n"] = len(posts)
                    where = {}
                    for name, items in secs.items():       # 블로그 글 묶음 말고 AI 브리핑·이미지 칸 등에 뜬 것
                        if name.startswith("_") or name == serp.MAIN:
                            continue
                        mine = [n for b, n in items if b.lower() == BLOG_ID]
                        if mine:
                            where[name] = mine
                    if where:
                        out["where"] = where
                break
            if attempt < attempts:
                time.sleep(5 * attempt)
        time.sleep(breath())
    return out


def load_store():
    try:
        store = json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        store = {}
    store.setdefault("posts", {})
    store.setdefault("queries", {})
    return store


def bring_old(store):
    """옛 기록(블로그 기준)을 검색어마다 한 줄로 옮긴다. 처음 한 번만."""
    if store.get("oldUntil") or not OLD_STORE.exists():
        return
    try:
        posts = drop_blind_days((json.loads(OLD_STORE.read_text(encoding="utf-8")) or {}).get("posts") or {})
    except ValueError:
        return
    last = ""
    for post in posts.values():
        for day, row in (post.get("history") or {}).items():
            wide = (post.get("historyAll") or {}).get(day) or {}
            for q, tab in row.items():
                store["queries"].setdefault(q, {}).setdefault("old", {})[day] = [wide.get(q), tab]
                last = max(last, day)
    store["oldUntil"] = last


def drop_blind_days(posts):
    """이미 남아 있는 '통째로 못 잰 날'을 지운다.

    막히기 전에 쌓인 기록에는 하루치가 전부 '없음'인 날이 섞여 있다.
    그날을 그대로 두면 화면에서 순위가 무너진 것처럼 보인다. 한 글의
    검색어가 하나도 안 잡힌 날은 잰 것이 아니므로 지운다. 다만 정말로
    다 밀린 날과 구별할 수 없으므로, 같은 날 모든 글이 그랬을 때만 지운다.
    """
    days = {}
    for entry in posts.values():
        for day, row in (entry.get("history") or {}).items():
            got = sum(1 for v in row.values() if v is not None)
            hit, total = days.get(day, (0, 0))
            days[day] = (hit + got, total + len(row))

    bad = [day for day, (hit, total) in days.items() if total and hit == 0]
    for day in bad:
        for entry in posts.values():
            (entry.get("history") or {}).pop(day, None)
            (entry.get("historyAll") or {}).pop(day, None)
            (entry.get("whereAll") or {}).pop(day, None)
    if bad:
        print(f"  통째로 못 잰 날을 지웠습니다: {', '.join(sorted(bad))}")
    return posts


def korean_day(store):
    """2026-12-27까지는 잰 날을 러너의 시계(UTC)로 적어 한국 날짜보다 하루 일렀다. 그 파일이면 마지막 날을 한 번 고친다."""
    at = store.get("generatedAt") or ""
    if not at.endswith("+00:00"):
        return
    at = datetime.fromisoformat(at)
    was, day = at.date().isoformat(), at.astimezone(KST).date().isoformat()
    if was == day or was < "2026-12-27":
        return
    for v in store["queries"].values():
        days = v.get("days") or {}
        if was in days and day not in days:
            days[day] = days.pop(was)


def main():
    # 러너의 시계는 9시간 늦다. 그대로 쓰면 한국의 아침 수집이 '어제'로 적혀, 어제 잰 것이 있으면 통째로 건너뛴다.
    now = datetime.now(KST)
    today = now.date().isoformat()
    store = load_store()
    korean_day(store)
    bring_old(store)

    fresh = recent_posts()
    if not fresh:
        print("최근 글을 읽지 못해 이번 회차는 건너뜁니다.", file=sys.stderr)
        return

    posts, wanted = {}, []
    for post in fresh:
        kws, name = target_keywords(post["title"])
        posts[post["logNo"]] = {"title": post["title"], "date": post["date"], "name": name, "keywords": kws}
        wanted += [q for q in kws if q not in wanted]
    print(f"글 {len(posts)}편, 검색어 {len(wanted)}개를 잽니다")

    queries = store["queries"]
    blind = 0
    for q in wanted:
        done = (queries.get(q, {}).get("days") or {}).get(today) or {}
        if "all" in done and "tab" in done:      # 오늘 이미 잰 말(다시 돌린 날)
            continue
        got = look(q)
        if not got:                       # 못 읽은 것을 '안 떴음'으로 적으면 순위가 무너진 것처럼 보인다
            blind += 1
            continue
        queries.setdefault(q, {}).setdefault("days", {})[today] = got
        say = lambda k: "못 읽음" if k not in got else ", ".join(
            f"{posts.get(n, {}).get('name') or n} {i}위" for i, n in got[k]) or "없음"
        print(f"  {q:<14} 통합 {say('all')} · 블로그 탭 {say('tab')}")
    if blind:
        print(f"  검색어 {len(wanted)}개 중 {blind}개는 못 읽어 건너뜁니다.", file=sys.stderr)

    # 한 달에 몇 번 찾는 말인지(검색광고 키워드 도구, 무료). 키가 없으면 지난 값을 둔다.
    if searchad.enabled():
        for q, v in searchad.stats(wanted).items():
            if q in queries:
                queries[q]["monthly"] = v["monthly"]

    # 오래된 기록과 더 안 재는 검색어는 버린다. 파일이 계속 부풀면 화면이 무거워진다.
    cutoff = (now.date() - timedelta(days=KEEP_DAYS)).isoformat()
    for q in list(queries):
        for key in ("days", "old"):
            if key in queries[q]:
                queries[q][key] = {d: v for d, v in sorted(queries[q][key].items()) if d >= cutoff}
        if q not in wanted:
            del queries[q]
    # 24편 밖으로 밀려난 글도 제목과 날짜, 검색어를 남긴다. 분석·글쓰기 탭과 갈 곳 고르기가 '이미 쓴 가게'를 여기서 안다.
    try:
        old = json.loads(OLD_STORE.read_text(encoding="utf-8")).get("posts") or {}
    except (OSError, ValueError):
        old = {}
    edge = (now.date() - timedelta(days=PAST_DAYS)).isoformat()
    past = {n: {k: p.get(k) for k in ("title", "date", "keywords")}
            for n, p in {**old, **store["posts"], **(store.get("past") or {})}.items()
            if n not in posts and (p.get("date") or "") >= edge}
    # 지금은 24편 밖이지만 아직 떠 있는 옛 글의 제목은 남겨 둔다
    alive = {n for v in queries.values() for day in v.get("days", {}).values()
             for k in ("all", "tab") for _, n in day.get(k, [])}
    for n in alive - set(posts):
        if n in store["posts"]:
            posts[n] = {**store["posts"][n], "keywords": []}

    DATA.mkdir(exist_ok=True)
    STORE.write_text(json.dumps({
        "generatedAt": datetime.now(KST).isoformat(timespec="seconds"),
        "blogId": BLOG_ID, "oldUntil": store.get("oldUntil", ""),
        "posts": posts, "past": past, "queries": queries,
    }, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    print(f"검색어 {len(wanted) - blind}개, 글 {len(posts)}편을 기록했습니다.")


if __name__ == "__main__":
    main()
