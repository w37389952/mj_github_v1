"""주제 지도: 잘 나오는 블로그는 무엇을 쓰고, 그 글이 통합검색에 실제로 뜨나 (2026-12, 크레딧).

MJ가 본 것: 메이트들은 저마다 잘 나오는 분야가 있고, AI로 쓴 것 같지 않은데도 건재하다.
그 분야와 주제를 찾아 글감을 고르려고 만든다. 신상 카페만 보지 않는다.

하는 일
1) 메이트 블로그(analysis/mate/blogs.txt)와 내 블로그의 최근 글을 RSS로 읽는다(제목·요약만).
2) 하이퍼클로바X가 글마다 주제·세부·글꼴·누구랑·지역·시기와 '사람들이 칠 검색어'를 붙인다.
3) 그 검색어로 통합검색을 열어 이 블로그가 어느 칸(후기·AI 브리핑·주제 묶음·인플루언서)에
   몇 번째로 뜨는지 본다(serp.py). '잘 나오는 주제'를 말이 아니라 실제 노출로 잰다.
4) 그 검색어들의 검색 관심도(성수동 카페=100)를 잰다. 파이가 얼마나 큰지 본다.
5) 메이트 검색어의 후기 칸 1~3위에 자주 나온 다른 블로그(이긴 블로그)도 몇 곳 읽어 주제만 나눈다.

돈: 글 제목·요약만 읽으므로 한 회차 수백 원~천 원대다. TOKEN_BUDGET에 닿거나 12/28이 지나면 안 부른다.
저장소가 공개라 남의 글 본문·사진은 저장하지 않는다. 제목과 붙인 칸, 노출 자리만 남긴다.
"""

import json
import os
import random
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from html import unescape as html_unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "topics"
MATE_BLOGS = ROOT / "analysis" / "mate" / "blogs.txt"     # MJ가 고른 메이트 18곳(분야가 섞임)
FOUND_BLOGS = ROOT / "analysis" / "mate" / "found.txt"    # Claude가 찾은 카페·맛집 메이트(12/6)
STOP_AFTER = date(2026, 12, 28)
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
MY_BLOG = _env("MY_BLOG_IDS", "haranalice").split(",")[0].strip()
POSTS_PER_BLOG = int(_env("POSTS_PER_BLOG", "12"))   # 카페·맛집 메이트마다 최근 글 몇 편
PICKS_POSTS = int(_env("PICKS_POSTS", "8"))          # MJ가 고른 메이트마다(견줘 보기용)
MY_POSTS = int(_env("MY_POSTS", "25"))               # 내 블로그
EXPAND_BLOGS = int(_env("EXPAND_BLOGS", "15"))       # 이긴 블로그 몇 곳 더 읽을까
EXPAND_POSTS = int(_env("EXPAND_POSTS", "20"))
TOKEN_BUDGET = int(_env("TOKEN_BUDGET", "800000"))
import clova  # noqa: E402
TOKEN_BUDGET = min(TOKEN_BUDGET, clova.cap_tokens())    # 전체 상한(clova.py)을 넘지 않게
CHECK = _env("CHECK_EXPOSURE", "1") == "1"           # 통합검색 노출을 잴까
DEMAND = _env("DEMAND", "1") == "1"                  # 검색 관심도를 잴까
DEMAND_LIMIT = int(_env("DEMAND_LIMIT", "400"))      # 데이터랩 하루 1,000회 한도 안에서
TIME_LIMIT_MIN = int(_env("TIME_LIMIT_MIN", "200"))
BATCH = 15
MODEL = "HCX-005"
CLOVA_KEY = os.environ.get("CLOVA_STUDIO_KEY", "").strip()
CLOVA_URL = f"https://clovastudio.stream.ntruss.com/v3/chat-completions/{MODEL}"
CLOVA_OPENAI_URL = "https://clovastudio.stream.ntruss.com/v1/openai/chat/completions"
T0 = time.time()

UA_PC = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

SPENT = {"prompt": 0, "completion": 0, "calls": 0, "failed": 0, "budgetStop": False,
         "mode": "openaiJson", "lastError": "", "samples": []}

TOPICS = ("카페", "빵·디저트", "식당", "술집", "프랜차이즈·신메뉴", "편의점·마트 상품", "국내 여행·나들이",
          "해외 여행", "숙소", "행사·전시·팝업", "선물·쇼핑", "육아·임신", "반려동물", "뷰티·건강",
          "생활 정보", "자동차·전자", "일상·기타")
FORMS = ("가게 후기", "정보 총정리", "신상품 리뷰", "비교", "추천 모음", "코스·일정", "방법·꿀팁", "일기")
WHO = ("아이·가족", "연인", "혼자", "모임·회식", "반려견", "없음")
AREA = ("서울", "경기·인천", "그 밖의 국내", "해외", "없음")
WHEN = ("늘 찾음", "계절", "기간 한정")
KEYS = ("주제", "세부", "글꼴", "누구랑", "지역", "시기", "검색어", "넓은검색어")

SYSTEM = """너는 네이버 블로그 글 목록을 나누는 분류기다. 제목과 요약에 있는 말만 근거로 삼는다.
답은 언제나 { 로 시작해서 } 로 끝나는 JSON 한 개다. 설명 문장이나 마크다운은 쓰지 않는다."""

ASK = f"""아래 글마다 번호가 있다. 글마다 칸을 채워 모든 글을 한 JSON에 담아라.
- 주제: {" / ".join(TOPICS)} 중 하나
- 세부: 주제 안에서 더 좁게 4~10자 (예: 스타벅스 MD, 아이랑 실내 체험, 웨딩홀 하객, 오마카세, 빵지순례, 일본 편의점)
- 글꼴: {" / ".join(FORMS)} 중 하나
- 누구랑: {" / ".join(WHO)} 중 하나
- 지역: {" / ".join(AREA)} 중 하나
- 시기: {" / ".join(WHEN)} 중 하나
- 검색어: 이 글을 찾으려고 사람들이 검색창에 칠 짧은 말 한 개. 2~4 낱말. 가게·상품 이름이 있으면 넣는다. 제목을 그대로 옮기지 않는다.
- 넓은검색어: 가게·상품·브랜드 이름을 빼고, 이 글이 답하는 더 넓은 말 한 개. 2~3 낱말. (예: 목동 뷔페, 삿포로 수프카레, 제주 아이랑 실내, 크리스마스 선물)

예시:
{{"posts": [{{"n": 1, "주제": "프랜차이즈·신메뉴", "세부": "스타벅스 신메뉴", "글꼴": "신상품 리뷰", "누구랑": "없음", "지역": "없음", "시기": "기간 한정", "검색어": "스타벅스 딸기 케이크", "넓은검색어": "크리스마스 케이크"}}, {{"n": 2, "주제": "국내 여행·나들이", "세부": "아이랑 실내 체험", "글꼴": "가게 후기", "누구랑": "아이·가족", "지역": "그 밖의 국내", "시기": "늘 찾음", "검색어": "제주 바운스 슈퍼파크", "넓은검색어": "제주 아이랑 실내"}}]}}

글 목록:
"""

SCHEMA = {"type": "object", "properties": {"posts": {"type": "array", "items": {
    "type": "object",
    "properties": dict({"n": {"type": "integer"}}, **{k: {"type": "string"} for k in KEYS}),
    "required": ["n"] + list(KEYS)}}}, "required": ["posts"]}


# ── 받기 ─────────────────────────────────────────────────────────────

def get(url, ua=UA_PC, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "ko-KR,ko;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def clean(text):
    text = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", text or "", flags=re.S)
    text = re.sub(r"<[^>]+>", " ", html_unescape(text))
    return re.sub(r"\s+", " ", text).strip()


def rss_items(blog_id, limit):
    """최근 글 (글번호, 제목, 요약 앞 160자, 블로그 분류, 날짜). 본문은 안 읽는다."""
    try:
        xml = get(f"https://rss.blog.naver.com/{blog_id}.xml", ua=UA_M)
    except Exception as exc:
        print(f"  {blog_id} RSS 못 읽음: {exc}", file=sys.stderr)
        return []
    out = []
    for block in re.findall(r"(?s)<item>(.*?)</item>", xml):
        pick = lambda tag: (re.search(rf"(?s)<{tag}>(.*?)</{tag}>", block) or [None, ""])[1]
        m = re.search(rf"{re.escape(blog_id)}/(\d{{9,}})", pick("link") + pick("guid"))
        if not m:
            continue
        try:
            day = datetime.strptime(clean(pick("pubDate"))[:25], "%a, %d %b %Y %H:%M:%S").date().isoformat()
        except ValueError:
            day = ""
        out.append({"blog": blog_id, "logNo": m.group(1), "title": clean(pick("title")),
                    "desc": clean(pick("description"))[:160], "category": clean(pick("category")), "date": day})
        if len(out) >= limit:
            break
    return out


def visitors(blog_id):
    """최근 닷새 방문자 수 가운데값(오늘 칸 뺌). 숨긴 블로그는 None."""
    try:
        xml = get(f"https://blog.naver.com/NVisitorgp4Ajax.naver?blogId={blog_id}")
    except Exception:
        return None
    nums = [int(n) for _, n in re.findall(r'<visitorcnt id="(\d+)" cnt="(\d+)"', xml)]
    return int(statistics.median(nums[:-1])) if len(nums) >= 2 else None


_PAGES = {}
_BLIND = {"streak": 0, "stopped": False}


def serp_of(query):
    """통합검색 화면을 칸별로. 같은 검색어는 한 번만 연다. 못 읽으면 None.

    한 회차에 검색을 수백 번 한다. 네이버는 한 IP에서 잦으면 빈 화면을 준다(2026-09-12 마흔 번 연달아).
    연달아 세 번 못 읽으면 1분 반 쉬고, 여덟 번이면 검색을 접고 읽은 데까지 남긴다."""
    if query in _PAGES:
        return _PAGES[query]
    if _BLIND["stopped"]:
        return None
    url = "https://search.naver.com/search.naver?query=" + urllib.parse.quote(query)
    secs = None
    for attempt in range(3):
        try:
            secs = serp.sections(get(url))
        except Exception:
            secs = None
        if secs and secs["_order"]:
            break
        secs = None
        time.sleep(6 * (attempt + 1))          # 네이버가 잠깐 빈 화면을 줄 때가 있다
    _PAGES[query] = secs
    if secs is None:
        _BLIND["streak"] += 1
        if _BLIND["streak"] >= 8:
            _BLIND["stopped"] = True
            print("검색 화면을 여덟 번 연달아 못 읽어 노출 재기를 접습니다.", file=sys.stderr, flush=True)
        elif _BLIND["streak"] >= 3:
            time.sleep(90)
    else:
        _BLIND["streak"] = 0
    time.sleep(random.uniform(2.0, 4.5))       # 사람이 검색하는 속도로
    return secs


# ── 하이퍼클로바X ────────────────────────────────────────────────────

def clova(text):
    """글 묶음 하나를 읽혀 {번호: 칸} dict를 돌려준다. 못 읽으면 None."""
    if not CLOVA_KEY or date.today() > STOP_AFTER:
        return None
    if SPENT["prompt"] + SPENT["completion"] + len(text) + 3000 > TOKEN_BUDGET:
        SPENT["budgetStop"] = True
        return None
    user = ASK + text
    for _ in range(2):
        mode = SPENT["mode"]
        if mode == "openaiJson":
            url, payload = CLOVA_OPENAI_URL, {
                "model": MODEL, "messages": [{"role": "system", "content": SYSTEM},
                                             {"role": "user", "content": user}],
                "max_tokens": 2500, "temperature": 0.1,
                "response_format": {"type": "json_schema", "json_schema": {"name": "topics", "schema": SCHEMA}}}
        else:
            url, payload = CLOVA_URL, {
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                "maxTokens": 2500, "temperature": 0.1}
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
            "Authorization": f"Bearer {CLOVA_KEY}", "Content-Type": "application/json",
            "X-NCP-CLOVASTUDIO-REQUEST-ID": uuid.uuid4().hex})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                got = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as exc:
            msg = exc.read().decode("utf-8", "replace")[:300]
            SPENT["lastError"] = f"{exc.code} {msg}"
            print(f"  HCX 오류 {exc.code}: {msg[:200]}", file=sys.stderr)
            if exc.code in (401, 403):
                raise
            if exc.code == 429:
                time.sleep(30)
                continue
            if mode == "openaiJson" and exc.code == 400:
                SPENT["mode"] = "v3"              # 꼴 강제 옵션을 안 받으면 보통 방식으로
                continue
            return None
        except Exception as exc:
            SPENT["lastError"] = str(exc)[:200]
            return None
    else:
        return None
    if "choices" in got:
        content = ((got.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        usage = got.get("usage") or {}
        prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    else:
        result = got.get("result") or {}
        content = (result.get("message") or {}).get("content") or ""
        usage = result.get("usage") or {}
        prompt, completion = usage.get("promptTokens"), usage.get("completionTokens")
    SPENT["prompt"] += int(prompt or 0)
    SPENT["completion"] += int(completion or 0)
    SPENT["calls"] += 1
    m = re.search(r"\{.*\}", content, re.S)
    try:
        rows = json.loads(m.group(0)).get("posts") if m else None
    except (json.JSONDecodeError, AttributeError):
        rows = None
    if not isinstance(rows, list):
        if len(SPENT["samples"]) < 5:
            SPENT["samples"].append(content[:300])
        return None
    out = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            n = int(str(row.get("n")).strip())
        except ValueError:
            continue
        out[n] = {k: str(row.get(k) or "").strip() for k in KEYS}
    return out


def snap(value, allowed, default):
    """보기 밖의 답('카페·디저트' 등)은 가장 가까운 보기로, 없으면 기본값으로."""
    if not value:
        return default
    if value in allowed:
        return value
    for a in allowed:
        if a.split("·")[0] in value or value in a:
            return a
    return default


def label(posts):
    """글들에 칸을 붙인다. 묶음 하나를 못 읽으면 한 번 더 묻고, 그래도 안 되면 건너뛴다."""
    for i in range(0, len(posts), BATCH):
        chunk = posts[i:i + BATCH]
        text = "\n".join(
            f"{n + 1}. [제목] {p['title']}" + (f" [블로그 분류] {p['category']}" if p["category"] else "")
            + (f" [요약] {p['desc']}" if p["desc"] else "") for n, p in enumerate(chunk))
        got = clova(text) or (None if SPENT["budgetStop"] else clova(text))
        if not got:
            SPENT["failed"] += 1
            if SPENT["budgetStop"] or not CLOVA_KEY or date.today() > STOP_AFTER:
                return
            continue
        for n, p in enumerate(chunk):
            row = got.get(n + 1)
            if not row:
                continue
            p.update({
                "주제": snap(row["주제"], TOPICS, "일상·기타"), "세부": row["세부"][:20],
                "글꼴": snap(row["글꼴"], FORMS, "가게 후기"), "누구랑": snap(row["누구랑"], WHO, "없음"),
                "지역": snap(row["지역"], AREA, "없음"), "시기": snap(row["시기"], WHEN, "늘 찾음"),
                "검색어": re.sub(r"\s+", " ", row["검색어"])[:40],
                "넓은검색어": re.sub(r"\s+", " ", row["넓은검색어"])[:30]})


# ── 노출 재기 ────────────────────────────────────────────────────────

def expose(posts, winners):
    """글마다 자기 검색어로 통합검색을 열어 이 블로그가 어느 칸에 몇 번째인지 적는다."""
    for k, p in enumerate(posts):
        if (time.time() - T0) / 60 > TIME_LIMIT_MIN:
            print(f"{TIME_LIMIT_MIN}분이 지나 노출 재기를 멈춥니다.", flush=True)
            return
        # 좁은 검색어(가게·상품 이름 포함)는 '선점'을, 넓은 검색어(이름 없이)는 그 주제에서 버티는 힘을 본다.
        for key, seen_key in (("검색어", "seen"), ("넓은검색어", "seenBroad")):
            q = p.get(key)
            if not q:
                continue
            secs = serp_of(q)
            if secs is None:
                continue                           # 못 읽음: 칸을 안 만든다
            p[seen_key] = serp.where(secs, p["blog"])
            if key == "검색어":
                p["exact"] = bool(serp.where(secs, p["blog"], p["logNo"]))
                p["aiPage"] = secs["_ai"]
            else:
                p["aiPageBroad"] = secs["_ai"]
                for b, _ in secs.get(serp.MAIN, [])[:3]:
                    winners[b] += 1
        if k and k % 50 == 0:
            print(f"    … 검색 {k}/{len(posts)} · {(time.time() - T0) / 60:.0f}분", flush=True)


def shown(p, key="seen"):
    """보이는 칸(후기 10위 안, AI 브리핑, 주제 묶음, 인플루언서, 함께 찾는 질문) 어딘가에 떴나."""
    seen = p.get(key) or {}
    return any(name in seen and (name != serp.MAIN or seen[name] <= 10) for name in serp.VISIBLE)


def top3(p, key="seen"):
    seen = p.get(key) or {}
    return seen.get(serp.MAIN, 99) <= 3 or "ai_briefing" in seen


# ── 정리 ─────────────────────────────────────────────────────────────

def pct(a, b):
    return round(a * 100 / b) if b else None


def table(posts, key):
    """칸 값별: 글 수, 비중, (잰 글 중) 통합검색에 보인 %, 후기 1~3위·AI 인용 %, 관심도 가운데값."""
    rows = []
    groups = defaultdict(list)
    for p in posts:
        if p.get(key):
            groups[p[key]].append(p)
    total = sum(len(v) for v in groups.values())
    for value, ps in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        checked = [p for p in ps if p.get("seen") is not None]
        broad = [p for p in ps if p.get("seenBroad") is not None]
        dem = [p["demand"] for p in ps if p.get("demand") is not None]
        rows.append({
            "value": value, "posts": len(ps), "share": pct(len(ps), total), "checked": len(checked),
            "shownPct": pct(sum(shown(p) for p in checked), len(checked)),
            "broadChecked": len(broad),
            "broadShownPct": pct(sum(shown(p, "seenBroad") for p in broad), len(broad)),
            "broadTop3Pct": pct(sum(top3(p, "seenBroad") for p in broad), len(broad)),
            "aiCitedPct": pct(sum("ai_briefing" in (p.get("seen") or {}) or "ai_briefing" in (p.get("seenBroad") or {})
                                  for p in checked), len(checked)),
            "aiPagePct": pct(sum(bool(p.get("aiPageBroad")) for p in broad), len(broad)),
            "demandMedian": round(statistics.median(dem), 1) if dem else None})
    return rows


def md_table(rows, head, mine=None):
    mine = {r["value"]: r for r in (mine or [])}
    lines = [f"| {head} | 메이트 글 | 비중 | 이름 검색에 보임 | 넓은 검색에 보임 | 넓은 검색 1~3위·AI 인용 | AI 브리핑 뜨는 화면 | 넓은 검색 관심도 | 내 글 비중 | 내 글 넓은 검색 보임 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda v, suf="%": "—" if v is None else f"{v}{suf}"
    for r in rows:
        m = mine.get(r["value"]) or {}
        lines.append(f"| {r['value']} | {r['posts']} | {f(r['share'])} | {f(r['shownPct'])} | {f(r['broadShownPct'])} "
                     f"| {f(r['broadTop3Pct'])} | {f(r['aiPagePct'])} | {f(r['demandMedian'], '')} "
                     f"| {f(m.get('share'))} | {f(m.get('broadShownPct'))} |")
    return "\n".join(lines)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    def ids(path):
        if not path.exists():
            return []
        return [b for b in (ln.split("#")[0].strip() for ln in path.read_text(encoding="utf-8").splitlines()) if b]

    found = ids(FOUND_BLOGS)
    picks = [b for b in ids(MATE_BLOGS) if b not in found]
    blogs = [(b, "found") for b in found] + [(b, "mate") for b in picks] + [(MY_BLOG, "mine")]
    size = {"found": POSTS_PER_BLOG, "mate": PICKS_POSTS, "mine": MY_POSTS}
    posts = []
    for b, group in blogs:
        items = rss_items(b, size[group])
        for it in items:
            it["group"] = group
        posts += items
        time.sleep(0.5)
    print(f"카페·맛집 메이트 {len(found)}곳 + 고른 메이트 {len(picks)}곳 + 내 블로그: 글 {len(posts)}편", flush=True)

    label(posts)
    print(f"칸 붙임: {sum(1 for p in posts if p.get('주제'))}/{len(posts)}편 · HCX {SPENT['calls']}회", flush=True)

    winners = Counter()
    if CHECK:
        expose(sorted([p for p in posts if p.get("검색어")], key=lambda p: p["group"] != "mine"), winners)
        print(f"노출 잼: {sum(1 for p in posts if p.get('seen') is not None)}편", flush=True)

    # 이긴 블로그: 메이트 검색어의 후기 칸 1~3위에 자주 나온 다른 블로그. 주제만 나눈다.
    known = {b for b, _ in blogs}
    extra = [b for b, _ in winners.most_common() if b not in known][:EXPAND_BLOGS]
    for b in extra:
        items = rss_items(b, EXPAND_POSTS)
        for it in items:
            it["group"] = "winner"
        label(items)
        posts += items
        time.sleep(0.5)
    if extra:
        print(f"이긴 블로그 {len(extra)}곳 더 읽음", flush=True)

    if DEMAND:
        try:
            import naver
            import collect_keywords
            if naver.enabled():
                queries = list(dict.fromkeys(p["넓은검색어"] for p in posts
                                             if p.get("넓은검색어") and p["group"] != "winner"))[:DEMAND_LIMIT]
                demand, _, trend = collect_keywords.collect_demand(queries)
                for p in posts:
                    q = p.get("넓은검색어")
                    if q in demand:
                        p["demand"] = demand[q]
                        p["trend"] = trend.get(q)
                print(f"관심도 잰 검색어 {len(demand)}/{len(queries)}개", flush=True)
        except Exception as exc:
            print(f"관심도는 건너뜁니다: {exc}", file=sys.stderr)

    # 블로그별: 많이 쓰는 주제(분야)와 노출, 하루 방문자
    per_blog = []
    for b, group in blogs + [(b, "winner") for b in extra]:
        ps = [p for p in posts if p["blog"] == b and p.get("주제")]
        if not ps:
            continue
        top = Counter(p["주제"] for p in ps).most_common(2)
        sub = Counter(p["세부"] for p in ps if p.get("세부")).most_common(3)
        checked = [p for p in ps if p.get("seen") is not None]
        per_blog.append({
            "blog": b if group != "mine" else "내 블로그", "group": group, "posts": len(ps),
            "topics": [{"topic": t, "share": pct(n, len(ps))} for t, n in top],
            "sub": [s for s, _ in sub], "shownPct": pct(sum(shown(p) for p in checked), len(checked)),
            "broadShownPct": pct(sum(shown(p, "seenBroad") for p in ps if p.get("seenBroad") is not None),
                                 sum(1 for p in ps if p.get("seenBroad") is not None)),
            "visitors": visitors(b)})
        time.sleep(0.3)

    # 견줄 기준은 카페·맛집 메이트(found). found.txt가 없으면 고른 메이트로.
    base_group = "found" if any(p["group"] == "found" for p in posts) else "mate"
    base = [p for p in posts if p["group"] == base_group]
    mate = [p for p in posts if p["group"] == "mate"]
    mine = [p for p in posts if p["group"] == "mine"]
    win = [p for p in posts if p["group"] == "winner"]
    sub_rows = [r for r in table(base, "세부") if r["posts"] >= 2][:40]
    hits = sorted([p for p in base if top3(p, "seenBroad")], key=lambda p: -(p.get("demand") or 0))[:50]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    summary = {
        "generatedAt": now, "model": MODEL,
        "note": ("shownPct는 그 글의 이름 든 검색어로, broadShownPct는 이름 뺀 넓은 검색어로 통합검색을 열었을 때 "
                 "이 블로그가 후기 칸 10위 안·AI 브리핑·주제 묶음·인플루언서·함께 찾는 질문 중 어딘가에 보인 비율. "
                 "broadTop3Pct는 넓은 검색어에서 후기 칸 1~3위이거나 AI 브리핑에 인용된 비율. "
                 "aiPagePct는 넓은 검색어 화면에 AI 브리핑이 뜬 비율. demand는 넓은 검색어의 관심도(성수동 카페=100)."),
        "base": base_group,
        "groupNames": {"found": "카페·맛집 메이트", "mate": "MJ가 고른 메이트", "mine": "내 블로그",
                       "winner": "검색 1~3위에 자주 나온 블로그"},
        "counts": {"found": len(base) if base_group == "found" else 0, "mate": len(mate), "mine": len(mine),
                   "winner": len(win), "checked": sum(1 for p in posts if p.get("seen") is not None)},
        "found": {k: table(base, k) for k in ("주제", "글꼴", "누구랑", "지역", "시기")},
        "mate": {k: table(mate, k) for k in ("주제", "글꼴", "누구랑", "지역", "시기")},
        "mine": {k: table(mine, k) for k in ("주제", "글꼴", "누구랑", "지역", "시기")},
        "winner": {k: table(win, k) for k in ("주제", "글꼴", "누구랑", "지역")},
        "mateSub": sub_rows, "blogs": per_blog,
        "mateHits": [{"query": p["넓은검색어"], "narrow": p["검색어"], "topic": p["주제"], "sub": p.get("세부"),
                      "form": p.get("글꼴"), "blog": p["blog"], "seen": p.get("seenBroad"), "demand": p.get("demand")}
                     for p in hits],
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    keep = ("group", "blog", "logNo", "date", "title", "category") + KEYS + (
        "seen", "exact", "aiPage", "seenBroad", "aiPageBroad", "demand", "trend")
    rows = [{k: p.get(k) for k in keep if p.get(k) not in (None, "")} for p in posts]
    for r in rows:
        if r.get("group") == "mine":
            r["blog"] = "내 블로그"
    (OUT / "posts.json").write_text(json.dumps({"generatedAt": now, "note": "제목과 붙인 칸만. 본문·사진은 담지 않는다.",
                                                "posts": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    md = [f"# 주제 지도 ({now[:10]})", "",
          f"카페·맛집 메이트 글 {len(base)}편 · 고른 메이트 글 {len(mate)}편 · 내 글 {len(mine)}편 · "
          f"이긴 블로그 글 {len(win)}편. 표의 '메이트'는 {summary['groupNames'][base_group]}. {summary['note']}", "",
          "## 주제", md_table(summary["found"]["주제"], "주제", summary["mine"]["주제"]), "",
          "## 글꼴", md_table(summary["found"]["글꼴"], "글꼴", summary["mine"]["글꼴"]), "",
          "## 누구랑", md_table(summary["found"]["누구랑"], "누구랑", summary["mine"]["누구랑"]), "",
          "## 지역", md_table(summary["found"]["지역"], "지역", summary["mine"]["지역"]), "",
          "## 시기", md_table(summary["found"]["시기"], "시기", summary["mine"]["시기"]), "",
          "## MJ가 고른 메이트의 주제(견줘 보기)", md_table(summary["mate"]["주제"], "주제"), "",
          "## 메이트가 자주 쓰는 세부 주제(2편 이상)", md_table(sub_rows, "세부"), "",
          "## 블로그별 분야", "| 블로그 | 무리 | 많이 쓰는 주제 | 세부 | 이름 검색 보임 | 넓은 검색 보임 | 하루 방문자 |",
          "|---|---|---|---|---|---|---|"]
    for b in per_blog:
        tops = ", ".join(f"{t['topic']} {t['share']}%" for t in b["topics"])
        f = lambda v: "—" if v is None else f"{v}%"
        md.append(f"| {b['blog']} | {b['group']} | {tops} | {', '.join(b['sub'])} | "
                  f"{f(b['shownPct'])} | {f(b['broadShownPct'])} | {b['visitors'] or '—'} |")
    md += ["", "## 메이트 글이 넓은 검색어에서 후기 1~3위·AI 인용에 든 것 (관심도 큰 차례)",
           "| 넓은 검색어 | 이름 든 검색어 | 주제 | 세부 | 글꼴 | 자리 | 관심도 |", "|---|---|---|---|---|---|---|"]
    for h in summary["mateHits"]:
        spot = ", ".join(f"{k} {v}" for k, v in (h["seen"] or {}).items())
        md.append(f"| {h['query']} | {h['narrow']} | {h['topic']} | {h['sub'] or ''} | {h['form'] or ''} | {spot} "
                  f"| {h['demand'] if h['demand'] is not None else '—'} |")
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    log_path = OUT / "usage.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    won = SPENT["prompt"] * 1.25 / 1000 + SPENT["completion"] * 5 / 1000
    log.append({"at": now, "model": MODEL, "mode": SPENT["mode"], "calls": SPENT["calls"],
                "promptTokens": SPENT["prompt"], "completionTokens": SPENT["completion"], "wonGuess": round(won, 1),
                "budget": TOKEN_BUDGET, "budgetStop": SPENT["budgetStop"], "failedBatches": SPENT["failed"],
                "lastError": SPENT["lastError"], "unparsedSamples": SPENT["samples"],
                "searches": len(_PAGES), "blindSearches": sum(1 for v in _PAGES.values() if v is None),
                "searchStopped": _BLIND["stopped"],
                "minutes": round((time.time() - T0) / 60)})
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"글 {len(posts)}편 · HCX {SPENT['calls']}회 · 약 {won:,.0f}원(어림) · 검색 {len(_PAGES)}번", flush=True)


if __name__ == "__main__":
    main()
