"""다음 글감 조사 — 실제로 많이 찾는 말, 작은 블로그가 들어갈 자리, 이름으로 찾는 신상 (2026-12-26, 매주, 무료).

MJ: "이번에 다시 조사해서 내년 1월 글 주제 정해서 어디 갈지 미리 정해 놓고 활동하고 싶어.
     주기적으로 날 정해서 볼 수 있나? 무료야?"

  1. 얼마나 찾나   검색광고 키워드 도구의 한 달 검색 수(PC+모바일). 상대값이 아니라 실제 횟수다.
  2. 1월엔 얼마나  검색어트렌드로 지난겨울을 되짚어, 12월에 견준 1월의 크기를 구해 곱한다.
  3. 들어갈 자리   통합검색을 열어 블로그 글 묶음(사진 줄이 붙는 카드) 위 7곳의 하루 방문자와 글 나이를 본다.
  4. 누가 찾나     '날씨'를 기준으로 삼아 나이·성별마다 평균보다 몇 배 찾는지.
  5. 이름으로 찾는 신상  레이더에 새로 든 가게 이름을 하나하나 검색 수로 재고,
                   지난겨울에는 없던 말만 남긴다. '보물섬' 같은 흔한 말은 작년에도 찾던 말이라 여기서 걸러진다.

하이퍼클로바X는 부르지 않는다. 결과: analysis/plan/latest.json (분석 탭과 글쓰기 탭이 읽는다)
"""

import json
import os
import random
import re
import statistics
import sys
import time
import urllib.parse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_keywords as ck  # noqa: E402
import hotmenu  # noqa: E402
import naver  # noqa: E402
import searchad  # noqa: E402
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "plan"
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
N_SERP = int(_env("PLAN_SERP", "200"))
N_WHO = int(_env("PLAN_WHO", "48"))
TREND_CALLS = int(_env("PLAN_TREND_CALLS", "130"))      # 검색어트렌드는 하루 1,000번. 밤 수집이 600번쯤 쓴다
TIME_LIMIT = float(_env("PLAN_MINUTES", "80")) * 60
SMALL = 1000
KST = timezone(timedelta(hours=9))
MY_BLOGS = hotmenu.MY_BLOGS
T0 = time.time()
ERRORS = []

# 사람들은 '성수동 카페'보다 '성수 카페'로 더 찾는다. 동네 표에 없는 짧은 이름과 역 이름을 더한다.
SHORT_AREAS = """연남 성수 망원 합정 상수 연희 한남 신사 청담 삼성역 선릉 역삼 강남역 신논현 교대 서초 양재 방배 사당 이수
건대 왕십리 군자 송리단길 석촌호수 석촌 문정동 천호 길동 강동 성내동 샤로수길 서울대입구 낙성대 신림 노량진 목동 마곡 발산 까치산
신도림 구로디지털단지 영등포구청 선유도 당산 문래 용리단길 신용산 용산역 남영역 숙대입구 서울역 만리동 충정로 서대문 시청 광화문 경복궁
안국 안국역 종각 종로3가 혜화 대학로 성신여대 한성대입구 동대문 신당 약수 금호동 옥수 뚝섬 회기 청량리 노원 공릉 수유 쌍문
미아사거리 은평 상암 마포 이대 경리단길 도산공원 압구정로데오 몽촌토성 올림픽공원 고덕 서래마을 남산 회현 부암동 평창동""".split()

THEMES = """딸기 뷔페|호텔 딸기 뷔페|딸기 디저트|딸기 케이크|딸기 케이크 맛집|딸기 파르페|딸기 모찌|딸기 타르트|딸기라떼|서울 딸기 뷔페|딸기 카페|서울 딸기 카페
겨울 데이트|서울 데이트|서울 데이트 코스|서울 실내 데이트|서울 실내 가볼만한곳|서울 가볼만한곳|서울 겨울 가볼만한곳|1월 가볼만한곳|서울 놀거리|서울 이색 데이트|커플 데이트 코스
눈 오는 날 카페|눈 오는 날 데이트|서울 찜질방|족욕 카페|서울 족욕 카페|온실 카페|식물원 카페|서울 식물 카페|한옥카페|서울 한옥카페|벽난로 카페|통창 카페|서울 뷰 카페|한강뷰 카페|서울 대형카페
서울 이색카페|이색 카페|서울 감성카페|서울 북카페|북카페|LP바|LP카페|서울 LP바|음악감상실|서울 음악감상실|재즈바|서울 재즈바|서울 조용한 카페|공부하기 좋은 카페|서울 카공|카공하기 좋은 카페|24시 카페|강남 24시 카페|홍대 24시 카페|작업하기 좋은 카페
서울 전시|서울 전시회|1월 전시|서울 무료 전시|서울 전시 추천|팝업스토어|성수 팝업|서울 팝업|더현대 팝업|서울 팝업스토어
신년회 장소|신년회|서울 신년회 장소|신년 모임 장소|서울 모임장소|서울 룸식당|새해 일출|서울 일출 명소|해돋이 명소|신년운세|사주카페|홍대 사주|성수 사주|타로카페
떡국 맛집|서울 떡국 맛집|만두 맛집|서울 만두 맛집|만두전골 맛집|손만두|팥죽 맛집|단팥죽|단팥죽 맛집|서울 팥죽 맛집|호박죽|굴 맛집|서울 굴 맛집|석화|굴찜|방어 맛집|서울 방어 맛집|복어 맛집|꼬막 맛집|새조개 샤브샤브|대게 맛집|서울 대게 맛집
오뎅바|서울 오뎅바|어묵바|사케바|서울 이자카야|서울 와인바|와인바|위스키바|서울 위스키바|칵테일바|서울 칵테일바|전통주 바|막걸리 맛집|스키야키 맛집|서울 스키야키|서울 샤브샤브|전골 맛집|서울 칼국수 맛집|서울 국밥 맛집|서울 곰탕 맛집|서울 순대국 맛집|서울 우동 맛집|서울 라멘 맛집|서울 돈까스 맛집
뱅쇼|뱅쇼 맛집|쌍화차|쌍화차 카페|대추차|핫초코 맛집|서울 핫초코|초콜릿 카페|서울 초콜릿 카페|수제 초콜릿|초콜릿 맛집|서울 초콜릿 맛집|군고구마|붕어빵 맛집|호떡 맛집|약과 맛집|양갱|수제 양갱|양갱 선물|전통 디저트|전통찻집|서울 전통찻집|인사동 찻집|북촌 찻집|서울 찻집|티룸|서울 티룸|애프터눈티|서울 애프터눈티|티 오마카세
설 선물|설날 선물|설 선물 디저트|명절 선물 디저트|구움과자 선물|쿠키 선물세트|약과 선물세트|설날 영업 식당|설날 영업 카페|설날 서울 가볼만한곳
발렌타인 초콜릿|발렌타인데이 초콜릿|발렌타인데이 선물|발렌타인데이 데이트|발렌타인 케이크|졸업식 식당|졸업 케이크|졸업식 꽃다발
서울 카페|서울 카페 추천|서울 카페 투어|서울 신상카페|신상카페|서울 맛집|서울 맛집 추천|서울 디저트|서울 디저트 맛집|서울 디저트 카페|서울 베이커리|서울 빵집|서울 빵지순례|서울 브런치|서울 브런치 맛집|서울 브런치 카페|서울 케이크 맛집|서울 소금빵 맛집|서울 베이글 맛집|서울 휘낭시에 맛집|서울 도넛 맛집|서울 크루아상 맛집|서울 에그타르트 맛집|서울 푸딩 맛집|서울 젤라또 맛집|서울 말차 맛집|말차 디저트|말차 케이크|서울 말차 카페|서울 핸드드립|서울 핸드드립 카페|스페셜티 커피|서울 스페셜티 커피|서울 로스터리 카페|서울 에스프레소바
서울 핫플|서울 핫플레이스|서울 오마카세|서울 파스타 맛집|서울 레스토랑|서울 분위기 좋은 식당|서울 기념일 식당|서울 파인다이닝|빕구르망|미쉐린 빕구르망|서울 미쉐린|흑백요리사 식당|흑백요리사3 식당|또간집 서울|생활의 달인 빵집|서울 혼밥|서울 혼술|서울 노포|서울 노포 맛집|을지로 노포
머랭롤|머랭롤 맛집|파블로바|파블로바 맛집|두쫀쿠|두쫀쿠 맛집|두바이 쫀득쿠키|버터떡|버터떡 맛집|얼그레이 케이크|바스크 치즈케이크|밤 디저트|몽블랑 디저트|몽블랑 맛집|고구마 디저트|흑임자 디저트|쑥 디저트|곶감 디저트|단호박 디저트|시나몬롤|시나몬롤 맛집|크림브륄레|크레페 맛집|밀크레이프|수플레 팬케이크|프렌치토스트 맛집|아인슈페너 맛집|크림라떼 맛집|에스프레소바
서울 반려견 동반 카페|애견동반 카페|서울 애견동반 식당|아이랑 서울 실내|서울 아이랑 가볼만한곳|서울 키즈카페""".replace("\n", "|").split("|")
AREA_TAILS = ["카페", "맛집", "베이커리", "브런치", "디저트", "술집", "신상카페", "데이트"]


def nospace(s):
    return "".join((s or "").split())


def left():
    return TIME_LIMIT - (time.time() - T0)


# ── 1. 얼마나 찾나 ───────────────────────────────────────────────────

def candidates():
    """{검색어: 묶음}"""
    out = {}
    for a in ck.AREAS:
        for t in AREA_TAILS:
            out[f"{a} {t}"] = "동네 " + ("카페" if t in ("카페", "신상카페") else t)
    for a in SHORT_AREAS:
        for t in ("카페", "맛집"):
            out.setdefault(f"{a} {t}", "동네 " + t)
    for m in hotmenu.MENUS:
        out[f"{m} 맛집"] = "메뉴"
    for w in THEMES:
        if w.strip():
            out.setdefault(w.strip(), "주제")
    return out


def volumes(words):
    """검색광고 한 달 검색 수. 받지 않는 글자가 섞인 묶음이 통째로 비면 하나씩 다시 묻는다."""
    got = {}
    words = list(dict.fromkeys(words))
    for i in range(0, len(words), 5):
        if left() < 20 * 60:
            ERRORS.append(f"검색 수: 시간이 모자라 {i}개에서 멈춤")
            break
        batch = words[i:i + 5]
        searchad.last_error = ""
        res = searchad.stats(batch, pause=0.15)
        if not res and "HTTP 400" in searchad.last_error:
            for w in batch:
                res.update(searchad.stats([w], pause=0.1))
        got.update(res)
    return got


# ── 2. 흐름: 지난겨울을 되짚어 1월의 크기를 어림한다 ─────────────────

def weekly_series(words, start, end):
    """{말: [주마다 상대값]}. 값이 없는 주는 0으로 채운다(찾는 사람이 없던 주는 아예 안 온다)."""
    out, calls = {}, 0
    for i in range(0, len(words), 5):
        if calls >= TREND_CALLS or left() < 15 * 60:
            ERRORS.append(f"흐름: {i}개까지만 잼")
            break
        batch = words[i:i + 5]
        out.update(trend_points(batch, start, end))
        calls += 1
        time.sleep(0.12)
    return out


def trend_points(batch, start, end, **who):
    """naver.search_trend는 값만 준다. 주가 빠질 수 있어 날짜까지 받아 자리를 맞춘다."""
    import urllib.request
    body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "timeUnit": "week",
            "keywordGroups": [{"groupName": k, "keywords": [k]} for k in batch]}
    body.update(who)
    headers = dict(naver.HEADERS)
    headers["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            req = urllib.request.Request(naver.TREND_URL, data=json.dumps(body).encode("utf-8"),
                                         headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=25) as r:
                payload = json.loads(r.read().decode("utf-8"))
            weeks = []
            d = start
            while d <= end:
                weeks.append(d.isoformat())
                d += timedelta(days=7)
            out = {}
            for res in payload.get("results") or []:
                pts = {p.get("period"): p.get("ratio") or 0 for p in res.get("data") or []}
                if pts:
                    out[res.get("title")] = [pts.get(w, 0) for w in weeks]
            return out
        except Exception as exc:
            if attempt == 2:
                ERRORS.append(f"흐름 {batch[:1]}: {type(exc).__name__} {str(exc)[:80]}")
            time.sleep(2 * (attempt + 1))
    return {}


def monday(d):
    return d - timedelta(days=d.weekday())


# ── 3. 들어갈 자리 ──────────────────────────────────────────────────

def lognos():
    """글번호 → 올린 날. 글번호는 시간 차례로 커지므로, 날짜를 아는 글들 사이에 끼워 어림한다."""
    pts = {}
    path = ROOT / "analysis" / "anatomy" / "posts.jsonl"
    try:
        for line in path.open(encoding="utf-8"):
            m = re.search(r'"key":"[^"/]+/(\d+)"', line)
            p = re.search(r'"posted":"(\d{4}-\d\d-\d\d)"', line)
            if m and p:
                pts.setdefault(p.group(1), []).append(int(m.group(1)))
    except OSError:
        return []
    return sorted((statistics.median(v), k) for k, v in pts.items())


def posted_on(log_no, table):
    import bisect
    if not table:
        return None
    i = bisect.bisect_left(table, (int(log_no), ""))
    if i >= len(table):
        return table[-1][1]
    return table[i][1]


VIS = {}


def visitors(blog):
    if blog not in VIS:
        VIS[blog] = hotmenu.visitors(blog)
        time.sleep(0.12)
    return VIS[blog]


def look(q, table, today):
    """통합검색 한 화면: 블로그 묶음이 있나, 위 7곳은 얼마나 큰 블로그고 며칠 된 글인가."""
    page = ""
    for attempt in range(2):
        try:
            page = hotmenu.fetch("https://search.naver.com/search.naver?query=" + urllib.parse.quote(q))
        except Exception:
            page = ""
        secs = serp.sections(page)
        if secs["_order"]:
            break
        time.sleep(12)
    else:
        return None
    posts, seen = [], set()
    for b, n in secs.get(serp.MAIN, []):
        if b not in seen:
            seen.add(b)
            posts.append((b, n))
    posts = posts[:7]
    vis = [visitors(b) for b, _ in posts]
    known = [v for v in vis if v is not None]
    ages = []
    for _, n in posts:
        day = posted_on(n, table)
        if day:
            ages.append((today - date.fromisoformat(day)).days)
    small = sum(1 for v in known if v < SMALL)
    top3 = [v for v in vis[:3] if v is not None]
    order = [s for s in secs["_order"] if s not in ("brand",)]
    return {
        "order": order[:8],
        "ai": bool(secs.get("_ai")),
        "blogAt": order.index(serp.MAIN) + 1 if serp.MAIN in order else None,
        "n": len(posts), "known": len(known), "small": small,
        "median": int(statistics.median(known)) if known else None,
        "top3": int(statistics.median(top3)) if top3 else None,
        "ages": ages,
        "blogs": [f"{b}/{n}" for b, n in posts],
        "mine": next((i + 1 for i, (b, _) in enumerate(posts) if b.lower() in MY_BLOGS), None),
    }


# ── 4. 누가 찾나 ────────────────────────────────────────────────────

SEGMENTS = [("20대 여성", "f", ["3", "4"]), ("30대 여성", "f", ["5", "6"]), ("40대 이상 여성", "f", ["7", "8", "9", "10", "11"]),
            ("20대 남성", "m", ["3", "4"]), ("30대 남성", "m", ["5", "6"]), ("40대 이상 남성", "m", ["7", "8", "9", "10", "11"])]
NEUTRAL = "날씨"             # 나이·성별에 덜 치우치는 말. 이것에 견줘 '평균보다 몇 배'를 낸다.


def who_searches(words, start, end):
    out = {w: {} for w in words}
    base = {}
    for label, gender, ages in [("모두", None, None)] + SEGMENTS:
        extra = {}
        if gender:
            extra["gender"] = gender
        if ages:
            extra["ages"] = ages
        for i in range(0, len(words), 4):
            if left() < 6 * 60:
                ERRORS.append(f"누가 찾나: {label}에서 멈춤")
                return out
            got = trend_points([NEUTRAL] + words[i:i + 4], start, end, **extra)
            ref = sum(got.get(NEUTRAL) or [])
            if not ref:
                continue
            for w in words[i:i + 4]:
                share = sum(got.get(w) or []) / ref
                if label == "모두":
                    base[w] = share
                elif base.get(w):
                    out[w][label] = round(share / base[w], 2)
            time.sleep(0.12)
    return out


# ── 5. 이름으로 찾는 신상 ───────────────────────────────────────────

BRANCH = re.compile(r"(본점|직영점|\d호점|점)$")
WORD_OK = re.compile(r"^[0-9A-Za-z가-힣]{2,20}$")


def bare_name(name):
    """'밸런티 송파 본점' → '밸런티 송파', '비욘드 로스터리 (Beyond Roastery)' → '비욘드 로스터리'."""
    raw = re.sub(r"\([^)]*\)|주식회사|유한회사|㈜|\[[^\]]*\]", " ", str(name or ""))
    words = [w for w in re.split(r"\s+", raw) if w]
    while len(words) > 1 and (BRANCH.search(words[-1]) or words[-1] in ("서울",)):
        words.pop()
    return " ".join(words).strip()


def shop_names():
    """레이더에 새로 든 가게들. {붙여 쓴 이름: {name, area, kind, src, when, link}}"""
    out = {}
    load = lambda p: hotmenu.load_json(ROOT / p, {}) or {}

    def put(name, area, kind, src, when, address="", link=""):
        n = bare_name(name)
        k = nospace(n)
        if not WORD_OK.match(k) or k.isdigit():
            return
        r = out.setdefault(k, {"name": n, "area": area or "", "kind": kind or "", "src": [], "when": when or "",
                               "address": address or "", "link": link or ""})
        if src not in r["src"]:
            r["src"].append(src)
        r["area"] = r["area"] or area or ""
        r["address"] = r["address"] or address or ""
        r["link"] = r["link"] or link or ""
        if when and (not r["when"] or when < r["when"]):
            r["when"] = when

    dong = lambda addr: (re.search(r"\(([가-힣0-9]+[동가])", addr or "") or [None, ""])[1]
    for p in load("data/latest.json").get("places") or []:
        if p.get("category") in ("즉석판매제조가공업",):
            continue
        put(p.get("name"), dong(p.get("address")) or p.get("district"), p.get("bizType"), "인허가",
            p.get("licenseDate"), p.get("address"))
    for f in ("kakao-new", "naver-new"):
        for p in load(f"data/{f}.json").get("places") or []:
            put(p.get("name"), dong(p.get("address")) or (p.get("address") or "").split(" ")[1:2] and " ".join((p.get("address") or "").split(" ")[2:3]),
                p.get("group") or p.get("category"), "지도", p.get("firstSeen"), p.get("road") or p.get("address"),
                p.get("url") or p.get("link") or "")
    one = lambda v: str((v[0] if isinstance(v, list) and v else v) or "")
    for c in load("analysis/shops/cards.json").get("shops") or []:
        state = one(c.get("open"))
        if state == "오래된 가게" or one(c.get("kind")) == "기타":
            continue
        put(one(c.get("name")), one(c.get("area")), one(c.get("kind")), "블로그", c.get("firstSeen"), c.get("address"),
            ((c.get("posts") or [{}])[0]).get("link"))
    return out


def rank_shops(start, end, min_monthly=150):
    """이름의 한 달 검색 수를 재고, 지난겨울~가을에는 거의 안 찾던 말만 '새로 찾는 이름'으로 남긴다."""
    names = shop_names()
    vol = volumes([v["name"] for v in names.values()])
    rows = []
    for v in names.values():
        r = vol.get(v["name"])
        if r and r["monthly"] >= min_monthly:
            rows.append({**v, "monthly": r["monthly"]})
    rows.sort(key=lambda r: -r["monthly"])
    series = weekly_series([r["name"] for r in rows[:500]], start, end)
    kept = []
    for r in rows:
        s = series.get(r["name"])
        if not s or len(s) < 30:
            continue
        now = statistics.mean(s[-4:])
        old = statistics.mean(s[:-12])               # 석 달보다 앞선 때
        peak = max(s)
        r["grew"] = round(now / old, 1) if old else None        # None: 전에는 아예 없던 말
        r["last"] = round(s[-1] / peak, 2) if peak else None    # 지난주가 가장 높던 주의 몇 배인가
        r["prev"] = round(s[-1] / statistics.mean(s[-3:-1]), 2) if statistics.mean(s[-3:-1]) else None
        r["spark"] = [round(x / peak * 100) for x in s[-12:]] if peak else []
        if old == 0 or now / old >= 2.5:
            kept.append(r)
    for r in kept[:200]:
        if left() < 5 * 60:
            break
        r["blogTotal"] = naver.total_count("blog", f"{r['name']} {r['area']}".strip())
        time.sleep(0.06)
    return kept, {"names": len(names), "measured": len(vol), "enough": len(rows), "new": len(kept)}


# ── 한데 ────────────────────────────────────────────────────────────

def target_month(today):
    """25일부터는 다음 달 글감을 본다."""
    first = today.replace(day=1)
    if today.day >= 25:
        first = (first + timedelta(days=32)).replace(day=1)
    return first


def main():
    today = datetime.now(KST).date()                         # 러너는 UTC라 월요일 아침 7시를 일요일로 안다. 25일 월요일에 다음 달을 봐야 한다
    base = monday(today - timedelta(days=1))                 # 월요일 아침에는 검색어트렌드에 어제(일요일) 수가 아직 없어 한 주 앞까지만 본다
    month = target_month(today)
    end = base - timedelta(days=1)                           # 지난 일요일까지
    start = base - timedelta(weeks=60)                       # 작년 이맘때와 그 뒤 두 달까지 들어가게
    pool = candidates()
    vol = volumes(pool)
    print(f"후보 {len(pool)}개 · 검색 수를 받은 것 {len(vol)}개", flush=True)
    rows = [{"q": q, "type": pool[q], **{k: v[k] for k in ("monthly", "mobileShare", "comp")}}
            for q, v in vol.items() if v["monthly"] >= 300]
    rows.sort(key=lambda r: -r["monthly"])

    series = weekly_series([r["q"] for r in rows], start, end)
    weeks = [start + timedelta(days=7 * i) for i in range(60)]
    last_year = lambda d: d - timedelta(days=364)            # 같은 요일
    ref_now = [i for i, w in enumerate(weeks) if w >= base - timedelta(weeks=4)]
    ref_old = [i for i, w in enumerate(weeks)
               if last_year(base) - timedelta(weeks=4) <= w < last_year(base)]
    m_old = [i for i, w in enumerate(weeks)
             if month.month == (w + timedelta(days=3)).month and w < today - timedelta(weeks=20)]
    for r in rows:
        s = series.get(r["q"])
        if not s:
            continue
        mean = lambda idx: statistics.mean([s[i] for i in idx if i < len(s)]) if idx else 0
        a, b, c = mean(ref_old), mean(m_old), mean(ref_now)
        if a:
            r["next"] = round(b / a, 2)                      # 지난해: 이맘때의 몇 배가 됐나
            r["yoy"] = round(c / a, 2)                       # 지난해 이맘때보다 몇 배 찾나
        r["expect"] = int(r["monthly"] * min(r.get("next") or 1, 6))
        if m_old and max(s[i] for i in m_old if i < len(s)):
            best = max(m_old, key=lambda i: s[i] if i < len(s) else 0)
            r["peakWeek"] = (weeks[best] + timedelta(days=364)).isoformat()
        r["spark"] = [round(x / max(s) * 100) for x in s] if max(s) else []
    print(f"흐름을 잰 것 {len(series)}개", flush=True)

    # 통합검색을 열어 볼 말: 묶음마다 많이 찾는 것부터 번갈아
    groups = {}
    for r in sorted(rows, key=lambda r: -(r.get("expect") or r["monthly"])):
        groups.setdefault(r["type"], []).append(r)
    share = {"주제": .42, "동네 카페": .2, "메뉴": .14, "동네 맛집": .1, "동네 디저트": .04, "동네 베이커리": .04,
             "동네 브런치": .03, "동네 술집": .02, "동네 데이트": .01}
    todo = []
    for t, part in share.items():
        todo += groups.get(t, [])[: max(2, round(N_SERP * part))]
    table = lognos()
    blind = 0
    for i, r in enumerate(todo):
        if left() < 12 * 60 or blind >= 8:
            ERRORS.append(f"통합검색: {i}개에서 멈춤(빈 화면 {blind})")
            break
        got = look(r["q"], table, today)
        if got is None:
            blind += 1
            time.sleep(60)
            continue
        r.update(got)
        time.sleep(random.uniform(2.2, 4.2))
    looked = [r for r in todo if "order" in r]
    print(f"통합검색 {len(looked)}곳", flush=True)

    room = lambda r: r.get("known") and r["small"] / r["known"] >= .4
    pick = sorted([r for r in looked if room(r)], key=lambda r: -(r.get("expect") or 0))[:N_WHO]
    who = who_searches([r["q"] for r in pick], end - timedelta(weeks=8) + timedelta(days=1), end)
    for r in pick:
        if who.get(r["q"]):
            r["who"] = who[r["q"]]

    shops, shop_note = [], {}
    try:
        shops, shop_note = rank_shops(start, end)
    except Exception as exc:                                  # 가게 쪽이 넘어져도 글감은 남긴다
        ERRORS.append(f"가게: {type(exc).__name__} {str(exc)[:200]}")
    print(f"이름으로 찾는 신상 {len(shops)}곳 {shop_note}", flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    for r in rows:
        if "order" not in r:
            r.pop("spark", None)
    (OUT / "latest.json").write_text(json.dumps({
        "generatedAt": datetime.now(KST).isoformat(timespec="seconds"),
        "month": month.strftime("%Y-%m"), "until": end.isoformat(), "from": start.isoformat(),
        "minutes": round((time.time() - T0) / 60, 1),
        "candidates": len(pool), "measured": len(vol), "looked": len(looked),
        "searchadError": searchad.last_error if not vol else "", "errors": ERRORS[:40],
        "queries": rows, "shopNote": shop_note, "shops": shops,
    }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"끝. {round((time.time() - T0) / 60, 1)}분, 문제 {len(ERRORS)}건")


if __name__ == "__main__":
    main()
