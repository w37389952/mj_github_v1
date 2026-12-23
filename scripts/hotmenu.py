"""찾아갈 메뉴 — 요즘 뜨는 메뉴와, 그 메뉴로 통합검색 후기 칸에 들어갈 틈이 있는지 (2026-12-06, 매주, 무료).

MJ: "요즘 뜨고 있는 메뉴나 주제들. 이런 게 있어야 찾아서 다니지."

한 메뉴마다 세 가지를 본다.
  1. 찾는 사람   네이버 검색어트렌드. '성수동 카페'를 100으로 놓은 값, 지난주·석 달 흐름.
                 NAVER API HUB라 한시 무료다(크레딧이 줄지 않는다).
  2. 들어갈 틈   '{메뉴} 맛집'으로 통합검색을 열어 블로그 후기 칸(사진 줄 카드) 위 7곳의 하루 방문자를 본다.
                 하루 1천 명 아래 블로그가 절반 넘게 앉아 있으면 작은 블로그도 들어갈 수 있는 판이다.
                 사람이 검색창에 치는 것과 같아서 돈이 들지 않는다.
  3. 신상 가게   밤마다 모으는 신상 블로그 글(data/blog.json)에서 그 메뉴가 나온 글. 바로 찾아갈 곳.

하이퍼클로바X는 부르지 않는다. 크레딧 분석이 뽑은 '신상 글에 많이 나온 말'(analysis/trend)이 있으면 후보에 더할 뿐이다.
결과: analysis/hotmenu/summary.json (분석 탭 '찾아갈 메뉴'가 읽는다)

2026-12-14 더함(MJ: "데이터랩·검색광고 키워드를 써서 더 유의미한 결과를 내보자", 둘 다 무료):
  4. 실제 검색 수  검색광고 키워드 도구(searchad.py). 지난 30일 PC·모바일 검색 수, 광고 경쟁, 연관 검색어.
                   키가 없으면 건너뛴다.
  5. 글 ÷ 검색     '{메뉴} 맛집'에 쌓인 블로그 글 수 ÷ 한 달 검색 수. 작을수록 글에 견줘 찾는 사람이 많다.
  6. 누가 늘었나   데이터랩을 20대·30대 여성/남성, 40대 이상으로 걸러 최근 4주가 그 앞 8주보다 몇 배인지.
                   데이터랩은 걸러도 상대값이라 '여성 비중'은 알 수 없다. 어느 층에서 오르는지만 본다.
"""

import json
import math
import os
import random
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_keywords as ck  # noqa: E402
import naver  # noqa: E402
import searchad  # noqa: E402
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "hotmenu"

N_SEARCH = int(os.environ.get("HOTMENU_SEARCH", "60"))       # 통합검색을 열어 볼 메뉴 수
MIN_DEMAND = float(os.environ.get("HOTMENU_MIN_DEMAND", "10"))
TIME_LIMIT = float(os.environ.get("HOTMENU_MINUTES", "50")) * 60
SMALL = 1000                                                # 하루 방문자 이 아래면 '작은 블로그'
N_DEEP = int(os.environ.get("HOTMENU_DEEP", "20"))         # 연관 검색어·글 수·누가 늘었나를 볼 메뉴 수
SEGMENTS = [("20대 여성", "f", ["3", "4"]), ("30대 여성", "f", ["5", "6"]),
            ("20대 남성", "m", ["3", "4"]), ("30대 남성", "m", ["5", "6"]),
            ("40대 이상", None, ["7", "8", "9", "10", "11"])]
MY_BLOGS = [b.strip().lower() for b in os.environ.get("MY_BLOG_IDS", "").split(",") if b.strip()]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# 후보 메뉴. 동네와 상관없이 '무엇을 먹으러 가나'로 찾는 말만 둔다.
MENUS = [
    # 빵·디저트
    "소금빵", "베이글", "휘낭시에", "에그타르트", "스콘", "카눌레", "크루아상", "크로플", "도넛", "약과",
    "마카롱", "티라미수", "파블로바", "머랭쿠키", "머랭롤", "르뱅쿠키", "타르트", "바스크 치즈케이크", "당근케이크",
    "딸기케이크", "롤케이크", "슈톨렌", "붕어빵", "호떡", "국화빵", "계란빵", "군고구마", "찹쌀떡", "인절미",
    "빙수", "젤라또", "푸딩", "크림빵", "식빵", "깜빠뉴", "포카치아", "프레첼", "브라우니", "마들렌",
    "애플파이", "에클레어", "슈크림", "몽블랑", "크레페", "와플", "팬케이크", "프렌치토스트", "츄러스",
    "레드벨벳", "카스테라", "치즈케이크", "생크림케이크", "밀푀유",
    "두바이 초콜릿", "버터떡", "버터바", "카이막", "요거트 아이스크림",
    # 마실 것
    "뱅쇼", "핫초코", "말차라떼", "호지차", "밀크티", "아인슈페너", "고구마라떼", "유자차", "쌍화차",
    "하이볼", "막걸리", "내추럴 와인", "칵테일", "위스키", "사케", "에스프레소바", "수제맥주",
    # 식사
    "돈까스", "카츠산도", "라멘", "우동", "소바", "파스타", "리조또", "피자", "수제버거", "샌드위치",
    "브런치", "오마카세", "스시", "텐동", "규동", "카레", "쌀국수", "마라탕", "훠궈", "딤섬", "샤브샤브",
    "스키야키", "칼국수", "수제비", "국밥", "냉면", "곰탕", "굴보쌈", "굴국밥", "대방어", "과메기",
    "꼬막비빔밥", "어묵", "곱창", "양꼬치", "삼겹살", "닭갈비", "족발", "떡볶이", "김밥", "타코",
    "스테이크", "감바스", "오코노미야키", "야키토리", "솥밥", "경양식", "함박스테이크", "덮밥",
]
# 신상 글에서 셀 때 같이 찾는 다른 표기
ALIASES = {
    "돈까스": ["돈가스", "돈카츠"], "카눌레": ["까눌레"], "크루아상": ["크로와상", "크로아상"], "붕어빵": ["잉어빵"],
    "마카롱": ["뚱카롱"], "바스크 치즈케이크": ["바스크"], "수제버거": ["햄버거"], "스시": ["초밥"],
    "수제맥주": ["크래프트 맥주", "크래프트비어"], "두바이 초콜릿": ["두바이 쫀득", "두쫀쿠"],
    "함박스테이크": ["함박"], "꼬막비빔밥": ["꼬막"], "대방어": ["방어회"],
    "에스프레소바": ["에스프레소 바"], "프렌치토스트": ["프렌치 토스트"],
}
# 신상 글은 '동네 + 신상카페'로 모아서 서울 밖 글도 섞인다. 찾아갈 곳 예시에서는 뺀다.
NOT_SEOUL = re.compile(
    r"부산|대구|대전|광주|울산|인천|송도|수원|성남|분당|판교|일산|고양|파주|김포|부천|안양|범계|평촌|과천|용인|동탄|"
    r"화성|평택|천안|청주|세종|전주|강릉|속초|춘천|제주|경주|포항|창원|여수|순천|양평|가평|남양주|하남|의정부|"
    r"광안리|해운대|서면|센텀|"
    r"도쿄|오사카|후쿠오카|교토|일본|대만|타이베이|홍콩|방콕|다낭|하노이|파리|뉴욕|런던|여행")
# 크레딧 분석이 뽑은 말 중 메뉴로 보기 어려운 것
GENERIC = {"커피", "디저트", "케이크", "빵", "음료", "라떼", "아메리카노", "메뉴", "음식", "요리", "차", "술"}
# 신상 글에서 뽑힌 말 중 먹는 것이 아닌 말(12/6 결과에 '사우나'가 메뉴로 끼었다)
NOT_MENU = re.compile(r"사우나|스파|찜질|호텔|숙소|펜션|팝업|전시|공연|마켓|트리|크리스마스|연말|뷰|루프탑|테라스|반려|애견|"
                      r"키즈|주차|예약|웨이팅|오픈|신상|분위기|데이트|감성|인테리어|포토|사진|굿즈|선물|플리|공방|클래스|체험")


def nospace(s):
    return "".join((s or "").split())


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def visitors(blog):
    """최근 며칠 하루 방문자 가운데값(오늘 치는 덜 찼으니 뺀다). 숨긴 블로그는 None."""
    try:
        xml = fetch(f"https://blog.naver.com/NVisitorgp4Ajax.naver?blogId={blog}", timeout=15)
    except Exception:
        return None
    nums = [int(n) for _, n in re.findall(r'<visitorcnt id="(\d+)" cnt="(\d+)"', xml)]
    return int(statistics.median(nums[:-1])) if len(nums) >= 2 else None


def load_json(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def candidates():
    words = list(MENUS)
    trend = load_json(ROOT / "analysis" / "trend" / "summary.json", {}) or {}
    for r in trend.get("menus") or []:
        w = (r.get("word") or "").strip()
        if 2 <= len(w) <= 12 and w not in GENERIC and not NOT_MENU.search(w) and w not in words:
            words.append(w)
    return words


def count_posts(words):
    """신상 블로그 글(최근 2주쯤)에서 메뉴가 나온 글 수와 최근 글 3편."""
    blog = load_json(ROOT / "data" / "blog.json", {}) or {}
    posts = sorted(blog.get("posts") or [], key=lambda p: p.get("date") or "", reverse=True)
    titles = [nospace(p.get("title")) for p in posts]
    descs = [nospace(p.get("description")) for p in posts]
    out = {}
    for w in words:
        keys = [nospace(k) for k in [w] + ALIASES.get(w, [])]
        in_title = [p for p, t in zip(posts, titles) if any(k in t for k in keys)]
        in_desc = [p for p, t, d in zip(posts, titles, descs)
                   if not any(k in t for k in keys) and any(k in d for k in keys)]
        hits = in_title + in_desc
        ex, seen = [], set()
        for p in in_title:                      # 예시는 제목에 메뉴가 나온 서울 글만
            if p.get("link") in seen or NOT_SEOUL.search(p.get("title") or ""):
                continue
            seen.add(p.get("link"))
            ex.append({"title": (p.get("title") or "")[:60], "area": p.get("area") or "",
                       "date": p.get("date") or "", "link": p.get("link") or ""})
            if len(ex) >= 3:
                break
        out[w] = (len(hits), ex)
    return out, blog.get("period") or {}


def fill_missing(words, demand, hot, trend):
    """2026-12-21에 첫 네 묶음(소금빵~르뱅쿠키 16개)이 통째로 비어, 한 달 29만 번 찾는 머랭롤이
    통합검색 확인 순서에서 밀려났다. 빈 것만 한 번 더 묻고, 그래도 없으면 검색광고의 실제 검색 수로 메운다."""
    missing = [w for w in words if w not in demand]
    if not missing:
        return
    time.sleep(20)
    for got, into in zip(ck.collect_demand(missing), (demand, hot, trend)):
        into.update(got)
    still = [w for w in missing if w not in demand]
    if still and searchad.enabled():
        st = searchad.stats([ck.ANCHOR] + still)
        base = (st.get(ck.ANCHOR) or {}).get("monthly")
        for w in still:
            monthly = (st.get(w) or {}).get("monthly")
            if base and monthly:
                demand[w] = round(monthly / base * 100, 1)
    print(f"처음에 비었던 메뉴 {len(missing)}개, 다시 채운 것 {sum(w in demand for w in missing)}개", flush=True)


def demand_of(words):
    """찾는 사람 수와 흐름. 인증키가 없으면(내 PC 시험) 밤 수집이 재 둔 주제어 값만 쓴다."""
    if naver.enabled():
        demand, hot, trend = ck.collect_demand(words)
        week = ck.collect_weekly(words)
        fill_missing(words, demand, hot, trend)
        return demand, hot, trend, week, "api"
    kw = load_json(ROOT / "data" / "keywords.json", {}) or {}
    th = {t["word"]: t for t in kw.get("themes") or []}
    pick = lambda key: {w: th[w][key] for w in words if w in th and th[w].get(key) is not None}
    return pick("demand"), pick("hot"), pick("trend"), pick("week"), "keywords.json"


def more_examples(menu, have, days=30):
    """신상 글 모음에 없으면 블로그 검색(API HUB, 무료)으로 '서울 {메뉴} 신상' 최근 글을 더 찾는다."""
    if not naver.enabled():
        return have
    keys = [nospace(k) for k in [menu] + ALIASES.get(menu, [])]
    cutoff = (date.today() - timedelta(days=days)).strftime("%Y%m%d")
    seen = {e["link"] for e in have}
    for q in (f"서울 {menu} 신상", f"서울 {menu} 맛집"):
        if len(have) >= 3:
            break
        for item in naver.search("blog", q, display=20, sort="date"):
            title = naver.clean_text(item.get("title"))
            link = item.get("link") or ""
            if (not link or link in seen or (item.get("postdate") or "") < cutoff
                    or not any(k in nospace(title) for k in keys) or NOT_SEOUL.search(title)
                    or any(m in link.lower() for m in MY_BLOGS)):
                continue
            seen.add(link)
            pd = item.get("postdate") or ""
            have.append({"title": title[:60], "area": "", "date": f"{pd[:4]}-{pd[4:6]}-{pd[6:8]}", "link": link})
            if len(have) >= 3:
                break
        time.sleep(0.1)
    return have


def is_rising(hot, week, trend):
    return bool((week and week >= 1.2) or (hot and hot >= 1.3) or (trend and trend >= 2))


def who_rises(words):
    """층마다 최근 4주가 그 앞 8주보다 몇 배인지. 월요일 아침에 돌므로 어제(일요일)까지가 꽉 찬 주다."""
    end = date.today() - timedelta(days=1)
    start = end - timedelta(weeks=12) + timedelta(days=1)
    out = {w: {} for w in words}
    for label, gender, ages in SEGMENTS:
        for i in range(0, len(words), 5):
            series = naver.search_trend(words[i:i + 5], start.isoformat(), end.isoformat(), "week",
                                        gender=gender, ages=ages)
            for w, vals in series.items():
                vals = [v for v in vals if v is not None]
                if len(vals) < 8 or w not in out:
                    continue
                before = statistics.mean(vals[:-4])
                if before > 0:
                    out[w][label] = round(statistics.mean(vals[-4:]) / before, 2)
            time.sleep(0.15)
    return out


def enrich(items):
    """실제 검색 수·연관 검색어(검색광고)와 글 ÷ 검색·누가 늘었나(블로그 검색·데이터랩)를 붙인다."""
    deep = [i for i in items if i["room"] != "큰 블로그 판"][:N_DEEP]
    note = {"searchad": searchad.enabled(), "error": ""}
    if searchad.enabled():
        st = searchad.stats([i["menu"] for i in items] + [i["query"] for i in items if i["query"]])
        for it in items:
            for field, word in (("ad", it["menu"]), ("adQuery", it["query"])):
                r = st.get(word) if word else None
                if r:
                    it[field] = {k: r[k] for k in ("monthly", "mobileShare", "comp")}
        # 2026-12-16 MJ: "ㅇㅇ동 (키워드)처럼 옆에 붙는 키워드들도 포함된 건가?" — 품은 검색어까지 더한다.
        for it in items:
            if not it.get("ad"):
                continue
            fam = searchad.family(it["menu"], ck.AREAS)
            if fam:
                it["related"] = fam.pop("related")
                it["wide"] = fam
            time.sleep(0.3)
        note["measured"] = sum(1 for i in items if i.get("ad"))
        note["error"] = searchad.last_error if not note["measured"] else ""
    if naver.enabled():
        for it in deep:
            q = it["query"] or f"{it['menu']} 맛집"
            total = naver.total_count("blog", q)
            if total is not None:
                it["blogTotal"] = total
                base = (it.get("adQuery") or {}).get("monthly")
                if base:
                    it["saturation"] = round(total / base, 1)
            time.sleep(0.1)
        who = who_rises([i["menu"] for i in deep])
        for it in deep:
            if who.get(it["menu"]):
                it["who"] = who[it["menu"]]
    return note


def main():
    started = time.time()
    words = candidates()
    counts, period = count_posts(words)
    demand, hot, trend, week, source = demand_of(words)
    print(f"후보 {len(words)}개, 찾는 사람을 잰 것 {len(demand)}개 ({source})", flush=True)

    # 통합검색으로 볼 메뉴: 뜨는 것 먼저, 그다음 많이 찾는 것. 값이 없어도 신상 글에 3편 넘게 나오면 본다.
    def priority(w):
        d = demand.get(w)
        rising = is_rising(hot.get(w), week.get(w), trend.get(w))
        return (0 if rising else 1, -(d or 0))
    pool = [w for w in words if (demand.get(w) or 0) >= MIN_DEMAND or (w not in demand and counts[w][0] >= 3)]
    pool.sort(key=priority)
    pool = pool[:N_SEARCH]

    sections, blind_run, blind_total = {}, 0, 0
    for w in pool:
        if time.time() - started > TIME_LIMIT:
            print("시간 상한에 닿아 검색을 멈춥니다", flush=True)
            break
        q = f"{w} 맛집"
        secs = None
        for attempt in range(2):
            try:
                page = fetch("https://search.naver.com/search.naver?query=" + urllib.parse.quote(q))
            except Exception:
                page = ""
            s = serp.sections(page)
            if any(v for k, v in s.items() if not k.startswith("_")):
                secs = s
                break
            time.sleep(10)
        if secs is None:
            blind_run += 1
            blind_total += 1
            print("빈 화면", q, flush=True)
            if blind_run >= 8:
                print("빈 화면이 여덟 번 이어져 검색을 멈춥니다", flush=True)
                break
            if blind_run >= 3:
                time.sleep(90)
            continue
        blind_run = 0
        rev = []
        for b, _ in secs.get(serp.MAIN, []):
            if b not in rev:
                rev.append(b)
        sections[w] = {"query": q, "review": rev[:7], "ai": bool(secs.get("_ai"))}
        time.sleep(random.uniform(2.5, 5.0))

    vis = {}
    for b in sorted({b for v in sections.values() for b in v["review"]}):
        vis[b] = visitors(b)
        time.sleep(0.2)

    items = []
    for w in words:
        d = demand.get(w)
        n_posts, examples = counts[w]
        if d is None and w not in sections and not n_posts:
            continue
        sec = sections.get(w)
        known = [vis[b] for b in (sec or {}).get("review", []) if vis.get(b) is not None]
        small = sum(1 for v in known if v < SMALL)
        if not sec:
            room = None
        elif len(known) >= 3 and small == 0:
            room = "큰 블로그 판"
        elif len(known) >= 3 and small / len(known) >= 0.5:
            room = "틈 있음"
        elif known:
            room = "보통"
        else:
            room = "모름"
        rising = is_rising(hot.get(w), week.get(w), trend.get(w))
        factor = {"틈 있음": 1.0, "보통": 0.6, "모름": 0.4, "큰 블로그 판": 0.15, None: 0.3}[room]
        score = math.sqrt(min(d or 0, 1500)) * (1.6 if rising else 1.0) * factor * (1 + min(n_posts, 10) / 20)
        pick = room == "틈 있음" and (rising or (d or 0) >= 150)
        items.append({
            "menu": w, "query": (sec or {}).get("query"), "demand": d,
            "hot": hot.get(w), "week": week.get(w), "trend": trend.get(w), "rising": rising,
            "room": room, "small": small if sec else None, "known": len(known) if sec else None,
            "median": int(statistics.median(known)) if known else None, "ai": (sec or {}).get("ai"),
            "posts": n_posts, "examples": examples, "score": round(score, 2), "pick": pick,
        })
    items.sort(key=lambda x: -x["score"])
    # 표에 오를 만한 것만 찾아갈 곳을 더 찾는다(큰 블로그 판은 뺀다).
    for it in [i for i in items if i["room"] != "큰 블로그 판"][:30]:
        if len(it["examples"]) < 3:
            it["examples"] = more_examples(it["menu"], it["examples"])

    extra = enrich(items)
    print(f"검색광고 키워드 도구: {'켜짐' if extra['searchad'] else '키 없음'}"
          + (f", 실제 검색 수 {extra.get('measured', 0)}개" if extra["searchad"] else "")
          + (f" (오류: {extra['error']})" if extra.get("error") else ""), flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    summary = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "anchor": ck.ANCHOR,
        "demandSource": source,
        "postsPeriod": period,
        "candidates": len(words),
        "measured": len(demand),
        "searched": len(sections),
        "blind": blind_total,
        "minutes": round((time.time() - started) / 60, 1),
        "searchad": extra,
        "segments": [s[0] for s in SEGMENTS],
        "items": items,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    picks = [i["menu"] for i in items if i["pick"]]
    print(f"통합검색 {len(sections)}곳을 봤습니다 (빈 화면 {blind_total}). 추천 {len(picks)}개: {', '.join(picks[:15])}")


if __name__ == "__main__":
    main()
