"""후기 칸 해부 — 통합검색 후기 칸에 든 글과 못 든 글은 무엇이 다른가 (2026-12-06, 매일 밤, 크레딧).

MJ: "후기 칸에 든 글과 아닌 글들을 분석해서 어떻게 하면 드는지. 매일 밤 돌리고 자료가 쌓이면 더 유의미해진다."

검색어 하나마다
  든 글     통합검색 블로그 후기 칸(사진 줄 카드) 위 7편
  못 든 글  같은 검색어 블로그 탭 1~30위 중 후기 칸에 없는 글, 위에서 7편
            (네이버가 '관련 있다'고 본 글인데 통합검색에는 못 든 글이라 견주기 좋다)

글 하나마다
  공짜로 세는 것   글자 수, 사진·영상 수, 지도, 해시태그, 댓글 수, 글 나이, 제목에 검색어가 있는지,
                   본문에 검색어를 몇 번 썼는지, 블로그 하루 방문자
  크레딧으로 읽는 것  본문(하이퍼클로바X HCX-005): 가격·영업시간·주차·웨이팅 같은 정보, 맛 묘사, 겪은 일,
                   아쉬운 점, 내돈내산·협찬 표시, 말투, 글 짜임
                   사진 줄 앞 4장(HCX-005 사진 읽기): 종류, 얹은 글자, 거리, 사람, 밝기

쌓기
  읽은 글은 다시 읽지 않는다(posts.jsonl). 검색어는 한 번씩 다 본 뒤 7일 지난 것부터 다시 잰다.
  다시 잴 때 새로 들어온 글만 크레딧을 쓴다. 자리 기록은 obs.jsonl에 날짜와 함께 쌓인다.

돈
  오늘 밤 쓸 돈 = (전체 상한까지 남은 돈 - 남은 밤의 신상 가게 카드 몫) / 12/30까지 남은 밤.
  그래서 남은 크레딧을 12/30까지 고르게 나눠 쓴다. 상한·기한은 clova.py가 지킨다.
  저장소가 공개라 남의 글 본문·사진은 저장하지 않는다. 주소·제목과 센 값, 붙인 칸만 남긴다.

  python scripts/anatomy.py              Actions에서
  NO_CLOVA=1 KEYWORDS=3 python scripts/anatomy.py   크레딧 없이 공짜로 세는 것만(PC 시험용)
"""

import json
import os
import random
import re
import statistics
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clova  # noqa: E402
import serp  # noqa: E402
import thumbs  # noqa: E402  (사진 받기·사진 읽기 물음을 같이 쓴다)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "anatomy"
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
IN_N = int(_env("IN_N", "7"))                       # 후기 칸 위 몇 편
OUT_N = int(_env("OUT_N", "7"))                     # 못 든 글 몇 편
BLOGTAB_N = 30
STRIP_N = int(_env("STRIP_N", "4"))                 # 사진 줄 앞 몇 장
MAX_KEYWORDS = int(_env("KEYWORDS", "80"))          # 오늘 밤 검색어 상한
TIME_LIMIT = float(_env("TIME_LIMIT_MIN", "210")) * 60
WORKERS = int(_env("WORKERS", "3"))
REMEASURE_DAYS = int(_env("REMEASURE_DAYS", "7"))
RESERVE_PER_NIGHT = float(_env("RESERVE_PER_NIGHT", "1000"))   # 신상 가게 카드 몫(하루)
NO_CLOVA = _env("NO_CLOVA", "0") == "1"
SMALL = 1000
MY_BLOGS = {b.strip().lower() for b in _env("MY_BLOG_IDS", "").split(",") if b.strip()}
T0 = time.time()
KST = clova.KST

# '동네 + 업종' 검색어의 업종 → 묶음
AREA_TYPES = {"카페": "동네 카페", "맛집": "동네 맛집", "디저트": "동네 빵·디저트", "베이커리": "동네 빵·디저트",
              "술집": "동네 술집", "브런치": "동네 브런치"}
EXTRA = [  # 분석 탭 '한눈에'에서 본 검색어
    "서울 라멘 맛집", "딸기 케이크 맛집", "크리스마스 케이크 맛집", "크리스마스 카페", "트리 카페",
    "백화점 디저트", "서울 크리스마스 마켓", "서울 신상카페", "스페셜티 커피 서울", "로스터리 카페 서울",
    "가오픈 카페", "서울 데이트 코스", "서울 브런치 맛집", "서울 빵지순례", "서울 디저트 카페",
]


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def nospace(s):
    return "".join((s or "").split())


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def load_jsonl(path):
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    except FileNotFoundError:
        pass
    return out


def append_jsonl(path, rows):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


# ── 검색어 ───────────────────────────────────────────────────────────

def keyword_pool():
    """{검색어: {"type", "demand"}}. 메뉴·동네·신상·그 밖."""
    pool = {}
    try:
        import hotmenu
    except Exception:
        hotmenu = None
    hot = load_json(ROOT / "analysis" / "hotmenu" / "summary.json", {}) or {}
    for r in hot.get("items") or []:
        m = (r.get("menu") or "").strip()
        if m and not (hotmenu and hotmenu.NOT_MENU.search(m)):
            pool[f"{m} 맛집"] = {"type": "메뉴", "demand": r.get("demand")}
    for m in (hotmenu.MENUS if hotmenu else []):
        pool.setdefault(f"{m} 맛집", {"type": "메뉴", "demand": None})
    demand = (load_json(ROOT / "data" / "keywords.json", {}) or {}).get("demand") or {}
    area_cafe = {}
    for k, v in demand.items():
        parts = k.split()
        if len(parts) == 2 and parts[1] in AREA_TYPES:
            pool.setdefault(k, {"type": AREA_TYPES[parts[1]], "demand": v})
            if parts[1] == "카페":
                area_cafe[parts[0]] = v or 0
    for area, _ in sorted(area_cafe.items(), key=lambda kv: -kv[1])[:30]:
        pool.setdefault(f"{area} 신상카페", {"type": "신상", "demand": None})
    for k in EXTRA:
        pool.setdefault(k, {"type": "그 밖", "demand": None})
    return pool


def pick_keywords(pool, state, n):
    """처음 보는 검색어를 묶음별로 번갈아(찾는 사람 많은 것부터), 다 봤으면 오래된 것부터 다시."""
    today = clova.today_kst()
    fresh = defaultdict(list)
    for k, meta in pool.items():
        if k not in state:
            fresh[meta["type"]].append((-(meta.get("demand") or 0), k))
    for t in fresh:
        fresh[t].sort()
    order = []
    types = sorted(fresh, key=lambda t: -len(fresh[t]))
    while any(fresh[t] for t in types) and len(order) < n:
        for t in types:
            if fresh[t] and len(order) < n:
                order.append(fresh[t].pop(0)[1])
    if len(order) < n:
        old = []
        for k, st in state.items():
            if k not in pool:
                continue
            try:
                last = datetime.fromisoformat(st["last"]).date()
            except Exception:
                continue
            if (today - last).days >= REMEASURE_DAYS:
                old.append((last, k))
        order += [k for _, k in sorted(old)[: n - len(order)]]
    return order


# ── 검색 (공짜) ──────────────────────────────────────────────────────

BLIND = {"streak": 0, "total": 0, "searches": 0}


def search_html(url):
    for attempt in range(2):
        try:
            html = thumbs.get(url)
        except Exception:
            html = ""
        BLIND["searches"] += 1
        if serp.SEC_RE.search(html or "") or serp.POST_RE.search(serp.unescape(html or "")):
            BLIND["streak"] = 0
            return html
        time.sleep(10)
    BLIND["streak"] += 1
    BLIND["total"] += 1
    if BLIND["streak"] >= 3:
        print("  빈 화면이 이어져 90초 쉽니다.")
        time.sleep(90)
    return ""


def measure(kw):
    """(든 글 [(키, 자리)], 못 든 글 [(키, 블로그 탭 자리)]) 또는 None(화면을 못 읽음)."""
    q = urllib.parse.quote(kw)
    h1 = search_html(f"https://search.naver.com/search.naver?query={q}")
    thumbs.pause(2.0, 4.0)
    h2 = search_html(f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q}")
    thumbs.pause(2.0, 4.0)
    if not h1 or not h2:
        return None
    review = serp.sections(h1).get("review", [])
    in_keys = {f"{b}/{n}" for b, n in review}
    ins = [(f"{b}/{n}", i + 1) for i, (b, n) in enumerate(review[:IN_N]) if b.lower() not in MY_BLOGS]
    outs = []
    for i, (b, n) in enumerate(serp.main_posts(h2)[:BLOGTAB_N]):
        key = f"{b}/{n}"
        if key in in_keys or b.lower() in MY_BLOGS:
            continue
        outs.append((key, i + 1))
        if len(outs) >= OUT_N:
            break
    return ins, outs


# ── 글 열기 (공짜) ───────────────────────────────────────────────────

def parse_post(key):
    """글 하나를 열어 센 값과 본문 글자(저장 안 함)·사진 줄 주소를 돌려준다. 못 열면 None."""
    blog, log_no = key.split("/")
    try:
        html = thumbs.get(f"https://m.blog.naver.com/{blog}/{log_no}", ua=thumbs.UA_M)
    except Exception:
        return None
    prop = re.search(r'id="_post_property"(.*?)></div>', html, re.S)
    prop = prop.group(1) if prop else ""
    attr = lambda name: (re.search(rf'{name}\s*=\s*"([^"]*)"', prop) or [None, ""])[1]
    title = re.search(r'<meta property="og:title" content="([^"]*)"', html)
    title = (title.group(1) if title else "").replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"')
    m = re.search(r"(?s)se-main-container(.*)", html)
    body = m.group(1) if m else ""
    if not body:
        return None
    text = re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", body))
    text = re.sub(r"\s+", " ", text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'")).strip()
    og = re.search(r'<meta property="og:image" content="([^"]+)"', html)
    thumb = og.group(1).replace("&amp;", "&") if og else ""
    pics, seen = [], ({thumbs.photo_key(thumb)} if thumb else set())
    for u in re.findall(r'https://(?:mblogthumb-phinf|postfiles|blogfiles)\.pstatic\.net/[^"\s]+', body):
        u = u.replace("&amp;", "&")
        k = thumbs.photo_key(u)
        if k not in seen:
            seen.add(k)
            pics.append(u)
    comp = Counter(re.findall(r'class="se-component se-([a-zA-Z]+)', html))
    photo_keys = {thumbs.photo_key(u) for u in re.findall(
        r'https://(?:mblogthumb-phinf|postfiles|blogfiles)\.pstatic\.net/[^"\s]+', body)}
    # 소제목: 그 글의 보통 글씨보다 3 이상 큰 짧은 줄. 글 전체를 큰 글씨로 쓰는 사람이 있어 크기만으로는 못 센다.
    paras = []
    for p in re.findall(r'<p class="se-text-paragraph[^"]*"[^>]*>(.*?)</p>', body, re.S):
        t = re.sub(r"<[^>]+>", "", p).replace("&nbsp;", " ").strip()
        if t:
            sz = [int(x) for x in re.findall(r"se-fs-?(?:fs)?(\d+)", p)]
            paras.append((max(sz) if sz else 15, len(t)))
    usual = Counter(s for s, _ in paras).most_common(1)[0][0] if paras else 15
    heads = sum(1 for s, n in paras if s >= usual + 3 and n < 40)
    added = attr("addDate")
    posted = ""
    if added.isdigit():
        posted = datetime.fromtimestamp(int(added) / 1000, KST).date().isoformat()
    place = re.search(r"data-linkdata='(\{[^']*\"placeId\"[^']*\})'", html)
    place_info = {}
    if place:
        try:
            pj = json.loads(place.group(1).replace("&quot;", '"'))
            place_info = {"placeId": pj.get("placeId"), "name": pj.get("name"), "address": pj.get("address")}
        except Exception:
            place_info = {}
    comments = attr("commentCount")
    # 글에 걸어 둔 주소. 링크 카드와 글자에 건 링크를 함께 세고, 그중 자기 다른 글이 몇 개인지 나눈다.
    urls = set()
    for a in re.findall(r"<a\s[^>]*>", body):
        u = re.search(r'href="(https?://[^"]+)"', a)
        if u and re.search(r'class="[^"]*se-(?:oglink|link)', a):
            urls.add(u.group(1).replace("&amp;", "&"))
    own = sum(bool(re.search(rf"blog\.naver\.com/(?:PostView\.\w+\?blogId=)?{re.escape(blog)}(?![\w-])", u, re.I)) for u in urls)
    return {
        "title": title,
        "posted": posted,
        "dir": urllib.parse.unquote(attr("directoryName")),
        "chars": len(nospace(text)),
        "photos": len(photo_keys),
        "videos": comp.get("video", 0) + comp.get("oembed", 0),
        "map": int(comp.get("placesMap", 0) + comp.get("map", 0) > 0),
        "links": comp.get("oglink", 0),
        "urls": len(urls),
        "own": own,
        "quotes": comp.get("quotation", 0),
        "lines": comp.get("horizontalLine", 0),
        "stickers": comp.get("sticker", 0),
        "bigText": heads,
        "bold": body.count("<b>") + body.count("<strong"),
        "hashtags": html.count('class="__se-hash-tag"'),
        "comments": int(comments) if comments.isdigit() else None,
        "_text": text,
        "_strip": ([thumb] if thumb else []) + pics[: max(0, STRIP_N - 1)],
        "_place": place_info,
    }


def kw_feats(kw, title, text):
    """검색어와 글의 관계(공짜): 제목에 검색어가 다 있나, 제목 앞쪽에 있나, 본문에 몇 번 썼나."""
    words = [w for w in kw.split() if w]
    t, b = nospace(title), nospace(text)
    core = words[0]
    return {
        "titleKw": all(w in t for w in words),
        "titleFront": core in t[:14],
        "bodyExact": b.count(nospace(kw)),
        "bodyCore": b.count(core),
    }


# ── 크레딧으로 읽기 ──────────────────────────────────────────────────

SYSTEM_T = """너는 블로그 글 분석기다. 답은 언제나 { 로 시작해서 } 로 끝나는 JSON 한 개다.
설명 문장, 목록 기호, 마크다운은 쓰지 않는다. 글에 실제로 있는 것만 근거로 삼는다."""

ASK_T = """아래는 네이버 블로그 글 하나의 제목과 본문이다(사진은 빠져 있다). 칸마다 보기 중 하나를 골라 JSON 한 개로만 답하라.
가격: 있음, 없음 (메뉴 값이 숫자로 나오면 있음)
영업시간: 있음, 없음
휴무: 있음, 없음
주차: 있음, 없음
웨이팅: 있음, 없음 (줄·대기·웨이팅 이야기)
예약: 있음, 없음
가는길: 있음, 없음 (몇 번 출구, 역에서 몇 분, 찾아가는 법)
메뉴구성: 있음, 없음 (메뉴 여럿을 소개)
맛묘사: 자세함, 보통, 짧음
직접겪은일: 있음, 없음 (그날 있었던 구체적인 일·상황)
아쉬운점: 있음, 없음
표시: 내돈내산, 협찬·제공, 없음
말투: 해요체, 합니다체, 반말·음슴체, 섞임
시작: 인사·잡담, 바로 가게·메뉴, 요약·정보, 기타
짜임: 소제목으로 나눔, 사진과 짧은 글 반복, 긴 문단
마무리: 총평·추천, 재방문 의사, 없음
누구랑: 데이트, 아이·가족, 친구·모임, 혼자, 없음
주제: 카페, 빵·디저트, 식당, 술집, 여러 곳 모음, 기타
답 예시(이 꼴 그대로, 값만 바꿔서):
{"가격": "있음", "영업시간": "있음", "휴무": "없음", "주차": "없음", "웨이팅": "있음", "예약": "없음", "가는길": "있음", "메뉴구성": "있음", "맛묘사": "자세함", "직접겪은일": "있음", "아쉬운점": "없음", "표시": "내돈내산", "말투": "해요체", "시작": "인사·잡담", "짜임": "사진과 짧은 글 반복", "마무리": "재방문 의사", "누구랑": "데이트", "주제": "카페"}

"""
TEXT_CHARS = 3500


def read_text(meter, title, text):
    if NO_CLOVA:
        return None
    user = ASK_T + f"제목: {title}\n본문: {text[:TEXT_CHARS]}"
    content, status = clova.chat(meter, SYSTEM_T, user, max_tokens=350, guess_won=7)
    got = clova.parse_json(content) if status == "ok" else None
    if status == "ok" and got is None:
        content, status = clova.chat(meter, SYSTEM_T, user + "\n설명하지 말고 예시와 같은 JSON 한 줄만 답하라.",
                                     max_tokens=350, temperature=0.0, guess_won=7)
        got = clova.parse_json(content) if status == "ok" else None
    return got


def read_photo(meter, url):
    if NO_CLOVA:
        return None
    data = thumbs.image_bytes(url)
    if not data:
        return None
    content, status = clova.chat(meter, thumbs.SYSTEM, thumbs.ASK, max_tokens=300, guess_won=3.5, image=data)
    label = thumbs.parse_label(content) if status == "ok" else None
    if status == "ok" and label is None:
        content, status = clova.chat(meter, thumbs.SYSTEM, thumbs.ASK + thumbs.STRICT, max_tokens=300,
                                     temperature=0.0, guess_won=3.5, image=data)
        label = thumbs.parse_label(content) if status == "ok" else None
    if not label:
        return None
    keep = ("종류", "글자", "모음", "거리", "사람", "밝기", "계절감")
    return {k: str(label.get(k, "")).split("(")[0].strip()[:12] for k in keep}


# ── 한 검색어 ────────────────────────────────────────────────────────

VIS = {}


def visitors(blog):
    if blog not in VIS:
        VIS[blog] = thumbs.visitors(blog)
    return VIS[blog]


def work_post(meter, kw, key, known):
    """(새 글 기록 또는 None, 검색어 관계)."""
    info = parse_post(key)
    if not info:
        return None, None
    rel = kw_feats(kw, info["title"], info["_text"])
    if key in known and (known[key].get("text") or NO_CLOVA or meter.stopped):
        return None, rel
    blog, log_no = key.split("/")
    rec = {k: v for k, v in info.items() if not k.startswith("_")}
    rec.update({"key": key, "readAt": clova.today_kst().isoformat(), "visitors": visitors(blog)})
    rec["text"] = read_text(meter, info["title"], info["_text"])
    strip = []
    for url in info["_strip"][:STRIP_N]:
        strip.append(read_photo(meter, url))
    rec["strip"] = strip if any(strip) else None
    if key in known and not rec["text"]:
        return None, rel                                  # 다시 열었는데도 못 읽었으면 옛 기록을 둔다
    return rec, rel


# ── 정리 (공짜) ──────────────────────────────────────────────────────

FOOD = ("음식", "음료", "디저트·빵", "디저트")
INFO = ("가격", "영업시간", "휴무", "주차", "웨이팅", "예약", "가는길", "메뉴구성")


def feats(post, ob):
    """비교할 값들. 값이 없으면 None(그 칸에서 빼고 센다)."""
    t = post.get("text") or {}
    s = post.get("strip") or []
    first = s[0] if s and s[0] else None
    yes = lambda k: (t.get(k) == "있음") if t.get(k) else None
    is_ = lambda k, v: (t.get(k) == v) if t.get(k) else None
    age = None
    if post.get("posted") and ob.get("d"):
        try:
            age = (datetime.fromisoformat(ob["d"]).date() - datetime.fromisoformat(post["posted"]).date()).days
        except Exception:
            age = None
    food4 = [x for x in s if x]
    return {
        "visitors": post.get("visitors"),
        "chars": post.get("chars"), "photos": post.get("photos"), "videos": (post.get("videos") or 0) > 0,
        "map": bool(post.get("map")), "hashtags": post.get("hashtags"), "comments": post.get("comments"),
        "ageDays": age, "titleLen": len(post.get("title") or ""),
        "titleKw": ob.get("titleKw"), "titleFront": ob.get("titleFront"), "bodyExact": ob.get("bodyExact"),
        "bodyCore": ob.get("bodyCore"), "bigText": (post.get("bigText") or 0) > 0, "quotes": (post.get("quotes") or 0) > 0,
        **{f"i_{k}": yes(k) for k in INFO},
        "infoCount": sum(1 for k in INFO if t.get(k) == "있음") if t else None,
        "tasteRich": is_("맛묘사", "자세함"), "story": yes("직접겪은일"), "cons": yes("아쉬운점"),
        "ownMoney": is_("표시", "내돈내산"), "sponsored": is_("표시", "협찬·제공"),
        "haeyo": is_("말투", "해요체"), "startGreet": is_("시작", "인사·잡담"),
        "sections": is_("짜임", "소제목으로 나눔"), "verdict": (t.get("마무리") in ("총평·추천", "재방문 의사")) if t.get("마무리") else None,
        "firstFood": (first.get("종류") in FOOD) if first else None,
        "firstOutside": (first.get("종류") == "외관") if first else None,
        "firstText": (first.get("글자") not in ("없음", "", "?")) if first else None,
        "firstCollage": (first.get("모음") == "여러장") if first else None,
        "firstClose": (first.get("거리") == "가까이") if first else None,
        "food4": sum(1 for x in food4 if x.get("종류") in FOOD) if food4 else None,
        "person4": any(x.get("사람") in ("있음",) for x in food4) if food4 else None,
        "bright4": (sum(1 for x in food4 if x.get("밝기") == "밝음") / len(food4) >= 0.5) if food4 else None,
    }


# (키, 이름, 꼴) 꼴: num(가운데값) · pct(비율) · avg(평균)
FEATURES = [
    ("visitors", "블로그 하루 방문자", "num"),
    ("chars", "글자 수", "num"), ("photos", "사진 수", "num"), ("videos", "영상이 있다", "pct"),
    ("map", "지도를 붙였다", "pct"), ("hashtags", "해시태그 수", "num"), ("comments", "댓글 수", "num"),
    ("ageDays", "글 나이(일)", "num"), ("titleLen", "제목 글자 수", "num"),
    ("titleKw", "제목에 검색어 말이 다 있다", "pct"), ("titleFront", "제목 앞쪽에 검색어", "pct"),
    ("bodyExact", "본문에 검색어를 그대로 쓴 횟수", "avg"), ("bodyCore", "본문에 검색어 첫 말을 쓴 횟수", "avg"),
    ("bigText", "큰 글씨 소제목", "pct"), ("quotes", "인용구 꾸밈", "pct"),
    ("i_가격", "가격을 적었다", "pct"), ("i_영업시간", "영업시간을 적었다", "pct"), ("i_휴무", "휴무일을 적었다", "pct"),
    ("i_주차", "주차를 적었다", "pct"), ("i_웨이팅", "웨이팅을 적었다", "pct"), ("i_예약", "예약을 적었다", "pct"),
    ("i_가는길", "가는 길을 적었다", "pct"), ("i_메뉴구성", "메뉴를 여럿 소개했다", "pct"),
    ("infoCount", "정보 가짓수(8개 중)", "avg"),
    ("tasteRich", "맛을 자세히 묘사", "pct"), ("story", "그날 겪은 일을 썼다", "pct"), ("cons", "아쉬운 점도 썼다", "pct"),
    ("ownMoney", "내돈내산 표시", "pct"), ("sponsored", "협찬·제공 표시", "pct"), ("haeyo", "해요체", "pct"),
    ("startGreet", "인사·잡담으로 시작", "pct"), ("sections", "소제목으로 나눴다", "pct"), ("verdict", "총평·재방문 의사로 마무리", "pct"),
    ("firstFood", "첫 사진이 먹을 것", "pct"), ("firstOutside", "첫 사진이 가게 외관", "pct"),
    ("firstText", "첫 사진에 글자를 얹었다", "pct"), ("firstCollage", "첫 사진이 여러 장 모음", "pct"),
    ("firstClose", "첫 사진을 가까이 찍었다", "pct"), ("food4", "앞 4장 중 먹을 것 사진", "avg"),
    ("person4", "앞 4장에 사람이 나온다", "pct"), ("bright4", "앞 4장이 대체로 밝다", "pct"),
]


def stat(vals, kind):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, 0
    if kind == "pct":
        return round(100 * sum(1 for v in vals if v) / len(vals)), len(vals)
    if kind == "avg":
        return round(sum(vals) / len(vals), 1), len(vals)
    return round(statistics.median(vals)), len(vals)


def compare(rows):
    """rows: [(side, feats)] → [{key, label, kind, in, out, nIn, nOut}]"""
    out = []
    for key, label, kind in FEATURES:
        a, na = stat([f[key] for s, f in rows if s == "in"], kind)
        b, nb = stat([f[key] for s, f in rows if s == "out"], kind)
        out.append({"key": key, "label": label, "kind": kind, "in": a, "out": b, "nIn": na, "nOut": nb})
    return out


def gap(r):
    """차이의 크기(정렬용). 비율은 %p, 수는 몇 배인지를 %p 비슷한 크기로 바꾼다."""
    if r["in"] is None or r["out"] is None or min(r["nIn"], r["nOut"]) < 25:
        return 0
    if r["kind"] == "pct":
        return r["in"] - r["out"]
    lo, hi = sorted([abs(r["in"]), abs(r["out"])])
    if hi == 0:
        return 0
    ratio = (hi / lo) if lo else 3
    return (1 if r["in"] >= r["out"] else -1) * min(60, (ratio - 1) * 40)


def summarize(posts, obs, pool):
    latest = {}
    for ob in obs:
        if ob["kw"] not in latest or ob["d"] > latest[ob["kw"]]:
            latest[ob["kw"]] = ob["d"]
    rows, by_type, small = [], defaultdict(list), []
    for ob in obs:
        if ob["d"] != latest[ob["kw"]] or ob["key"] not in posts:
            continue
        f = feats(posts[ob["key"]], ob)
        rows.append((ob["side"], f))
        by_type[ob.get("type") or "그 밖"].append((ob["side"], f))
        if f["visitors"] is not None and f["visitors"] < SMALL:
            small.append((ob["side"], f))
    allc, smallc = compare(rows), compare(small)
    for r, s in zip(allc, smallc):
        r["smallIn"], r["smallOut"], r["nSmallIn"], r["nSmallOut"] = s["in"], s["out"], s["nIn"], s["nOut"]
    for r in allc:
        r["gap"] = round(gap(r), 1)
        r["smallGap"] = round(gap({"in": r["smallIn"], "out": r["smallOut"], "nIn": r["nSmallIn"],
                                   "nOut": r["nSmallOut"], "kind": r["kind"]}), 1)
    types = {}
    for t, trs in by_type.items():
        c = compare(trs)
        for r in c:
            r["gap"] = round(gap(r), 1)
        nin = sum(1 for s, _ in trs if s == "in")
        nout = len(trs) - nin
        types[t] = {"nIn": nin, "nOut": nout,
                    "top": [r for r in sorted(c, key=lambda r: -abs(r["gap"])) if abs(r["gap"]) >= 8][:6]}
    # 첫 사진 종류: 든 글과 못 든 글에서 각각 몇 %
    kinds = {"in": Counter(), "out": Counter()}
    for ob in obs:
        if ob["d"] != latest[ob["kw"]] or ob["key"] not in posts:
            continue
        s = posts[ob["key"]].get("strip") or []
        if s and s[0] and s[0].get("종류"):
            kinds[ob["side"]][s[0]["종류"]] += 1
    first_kinds = []
    for k in sorted(set(kinds["in"]) | set(kinds["out"]), key=lambda k: -(kinds["in"][k] + kinds["out"][k])):
        ti, to = sum(kinds["in"].values()) or 1, sum(kinds["out"].values()) or 1
        first_kinds.append({"kind": k, "in": round(100 * kinds["in"][k] / ti), "out": round(100 * kinds["out"][k] / to)})
    read = [p for p in posts.values() if p.get("text")]
    return {
        "generatedAt": now_iso(),
        "postsSeen": len(posts), "postsRead": len(read),
        "photosRead": sum(1 for p in posts.values() for x in (p.get("strip") or []) if x),
        "keywords": len(latest), "keywordsInPool": len(pool),
        "nights": len({ob["d"] for ob in obs}), "firstDay": min((ob["d"] for ob in obs), default=None),
        "compared": {"in": sum(1 for s, _ in rows if s == "in"), "out": sum(1 for s, _ in rows if s == "out"),
                     "smallIn": sum(1 for s, _ in small if s == "in"), "smallOut": sum(1 for s, _ in small if s == "out")},
        "features": allc,
        # 못 든 글은 블로그 탭 1~30위라 제목에 검색어가 있는 글이 많을 수밖에 없다(블로그 탭이 제목을 크게 본다).
        # 그래서 제목·본문 속 검색어 칸은 '차이가 큰 것'과 이번 주 할 일에서 뺀다. 표에는 남긴다.
        "highlights": [r for r in sorted(allc, key=lambda r: -abs(r["gap"])) if abs(r["gap"]) >= 8
                       and r["key"] not in ("visitors", "titleKw", "titleFront", "bodyExact", "bodyCore")][:10],
        "byType": types,
        "firstPhoto": first_kinds[:10],
    }


# ── 차례 ─────────────────────────────────────────────────────────────

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    left, nights = clova.cap_left(), clova.nights_left()
    auto = max(0.0, (left - RESERVE_PER_NIGHT * max(0, nights - 1)) / max(1, nights)) if nights else 0.0
    budget = min(float(_env("NIGHT_BUDGET", str(auto))), max(0.0, left))
    meter = clova.Meter("anatomy", 0 if NO_CLOVA else budget)
    print(f"상한까지 남은 돈 {left:,.0f}원 · 남은 밤 {nights} · 오늘 밤 {budget:,.0f}원")

    known = {p["key"]: p for p in load_jsonl(OUT / "posts.jsonl")}
    obs_all = load_jsonl(OUT / "obs.jsonl")
    state = load_json(OUT / "keywords.json", {}) or {}
    pool = keyword_pool()
    todo = pick_keywords(pool, state, MAX_KEYWORDS)
    print(f"검색어 {len(pool)}개 중 오늘 {len(todo)}개 · 읽은 글 {len(known)}편")

    new_posts, new_obs, done = [], [], 0
    today = clova.today_kst().isoformat()
    for kw in todo:
        if time.time() - T0 > TIME_LIMIT:
            print("시간이 다 돼 멈춥니다.")
            break
        if BLIND["total"] >= 8:
            print("빈 화면이 많아 검색을 멈춥니다.")
            break
        got = measure(kw)
        if got is None:
            continue
        ins, outs = got
        jobs = [("in", k, r) for k, r in ins] + [("out", k, r) for k, r in outs]
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            results = list(ex.map(lambda j: work_post(meter, kw, j[1], known), jobs))
        for (side, key, rank), (rec, rel) in zip(jobs, results):
            if rec:
                known[key] = rec
                new_posts.append(rec)
            if rel is not None:
                new_obs.append({"d": today, "kw": kw, "type": pool[kw]["type"], "side": side, "rank": rank,
                                "key": key, **rel})
        st = state.setdefault(kw, {"times": 0})
        st.update({"type": pool[kw]["type"], "last": today, "times": st.get("times", 0) + 1,
                   "in": len(ins), "out": len(outs)})
        done += 1
        print(f"  {kw}: 든 글 {len(ins)} · 못 든 글 {len(outs)} · 새로 읽음 {sum(1 for r, _ in results if r)}"
              f" · {meter.spent:,.0f}원")
        # 끊겨도 남도록 검색어마다 쌓는다
        append_jsonl(OUT / "posts.jsonl", [r for r, _ in results if r])
        append_jsonl(OUT / "obs.jsonl", [o for o in new_obs if o["kw"] == kw])
        (OUT / "keywords.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    # posts.jsonl에 같은 글이 두 번 있으면(다시 읽은 글) 뒤의 것이 이긴다
    posts = {p["key"]: p for p in load_jsonl(OUT / "posts.jsonl")}
    summary = summarize(posts, load_jsonl(OUT / "obs.jsonl"), pool)
    summary["tonight"] = {"keywords": done, "newPosts": len(new_posts), "won": round(meter.spent)}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if meter.calls or not NO_CLOVA:
        clova.append_usage(OUT / "usage.json", meter.entry(keywords=done, newPosts=len(new_posts),
                                                         searches=BLIND["searches"], blind=BLIND["total"]))
    print(f"검색어 {done}개 · 새 글 {len(new_posts)}편 · HCX {meter.calls}회 · 약 {meter.spent:,.0f}원 · "
          f"429 {meter.rate_limited}번 · 멈춘 까닭 {meter.stopped}")


if __name__ == "__main__":
    main()
