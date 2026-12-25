"""해외여행 글 조사 — 무엇을 많이 찾고, 잘 나오는 글은 어떻게 썼고, 누가 잘 나오나 (2026-12-26, 필요할 때, 크레딧).

MJ: "곧 해외여행 가서 관련 글 쓰거든. 국내 카페·맛집과 다른 카테고리라 어떻게 쓰면 좋을지,
     가장 유명한 계정들을 참고하고 싶어. 남겨 둔 크레딧을 무료 사용량 안에서 알아서 조절해 줘."

  1. 도시 × 하고 싶은 것(카페·맛집·코스·쇼핑…)의 한 달 검색 수와 1월 크기(무료)
  2. 많이 찾는 말로 통합검색과 블로그 탭을 열어, 위에 뜬 글과 블로그를 모은다(무료)
  3. 위에 뜬 글을 하이퍼클로바X가 읽고 칸을 채운다(크레딧, 글 한 편에 5원 안팎, 상한 TRAVEL_BUDGET)
  4. 자주 뜬 블로그는 이름·방문자·요즘 글 제목까지 본다(무료)

저장소가 공개라 남의 글 본문·사진은 저장하지 않는다. 주소·제목과 센 값, 붙인 칸만 남긴다.
결과: analysis/travel/summary.json, posts.jsonl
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
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402
import clova  # noqa: E402
import hotmenu  # noqa: E402
import plan  # noqa: E402
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "travel"
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
BUDGET = float(_env("TRAVEL_BUDGET", "9000"))
N_SERP = int(_env("TRAVEL_SERP", "130"))
READ_N = int(_env("TRAVEL_READ", "950"))
TIME_LIMIT = float(_env("TRAVEL_MINUTES", "130")) * 60
T0 = time.time()
plan.TIME_LIMIT, plan.TREND_CALLS = 10 ** 9, 40
ERRORS = plan.ERRORS

CITIES = """도쿄 오사카 교토 후쿠오카 삿포로 오키나와 나고야 고베 유후인 벳푸 다카마쓰 마쓰야마 시즈오카 가고시마 구마모토 히로시마 나가사키 요코하마
타이베이 대만 타이중 가오슝 타이난 홍콩 마카오 상하이 칭다오 베이징 충칭 다낭 나트랑 푸꾸옥 호치민 하노이 달랏 호이안 방콕 치앙마이 푸켓 파타야
싱가포르 쿠알라룸푸르 코타키나발루 발리 세부 보홀 보라카이 마닐라 괌 사이판 하와이 파리 런던 로마 바르셀로나 스위스 프라하 이스탄불 뉴욕 LA 시드니 멜버른 몽골""".split()
WANTS = ["", "여행", "자유여행", "여행 코스", "2박3일", "3박4일", "4박5일", "카페", "카페 추천", "맛집", "맛집 추천", "디저트", "빵집", "브런치", "이자카야",
         "쇼핑리스트", "기념품", "편의점", "호텔 추천", "숙소 추천", "여행 경비", "여행 준비물", "1월 날씨", "2월 날씨", "야경", "가볼만한곳", "공항에서 시내", "이심"]
KIND = {"카페": "카페", "카페 추천": "카페", "디저트": "카페", "빵집": "카페", "브런치": "카페",
        "맛집": "맛집", "맛집 추천": "맛집", "이자카야": "맛집",
        "쇼핑리스트": "쇼핑", "기념품": "쇼핑", "편의점": "쇼핑",
        "호텔 추천": "숙소", "숙소 추천": "숙소"}

SYSTEM = """너는 여행 블로그 글 분석기다. 답은 언제나 { 로 시작해서 } 로 끝나는 JSON 한 개다.
설명 문장, 목록 기호, 마크다운은 쓰지 않는다. 글에 실제로 있는 것만 근거로 삼는다."""
ASK = """아래는 해외여행 네이버 블로그 글 하나의 제목과 본문이다(사진은 빠져 있다). 칸마다 보기 중 하나를 골라 JSON 한 개로만 답하라.
글꼴: 가게 한 곳, 여러 곳 모음, 하루 일정, 여러 날 일정, 숙소, 쇼핑 목록, 교통, 정보 정리, 비용 정리, 일기
무엇: 카페, 빵·디저트, 식당, 술집, 관광지, 숙소, 쇼핑, 교통, 준비, 여러 가지
가격: 현지 돈만, 원화도 적음, 없음
총경비: 있음, 없음
영업시간: 있음, 없음
주소나지도: 있음, 없음
가는길: 있음, 없음 (역·출구·버스·걸어서 몇 분)
웨이팅: 있음, 없음
예약방법: 있음, 없음
주문방법: 있음, 없음 (메뉴판 읽는 법, 현지 말, 키오스크, 추천 조합)
한국인: 있음, 없음 (한국인이 많다, 한국어 메뉴가 있다, 현지인 맛집이다 같은 이야기)
날씨옷차림: 있음, 없음
주의할점: 있음, 없음 (현금만, 휴무, 사기, 줄 서는 법 같은 조심할 것)
아쉬운점: 있음, 없음
직접겪은일: 있음, 없음
맛묘사: 자세함, 보통, 짧음, 해당 없음
할인링크: 있음, 없음 (쿠폰, 제휴 링크, 할인 코드)
표시: 내돈내산, 협찬·제공, 제휴 수수료, 없음
말투: 해요체, 습니다체, 반말·혼잣말, 섞임
시작: 바로 정보, 인사·일상, 질문·공감, 요약 먼저
마무리: 정보 정리, 총평·추천 대상, 다음 글 안내, 인사, 없음

제목: {title}
본문: {text}"""
FIELDS = ["글꼴", "무엇", "가격", "총경비", "영업시간", "주소나지도", "가는길", "웨이팅", "예약방법", "주문방법", "한국인", "날씨옷차림",
          "주의할점", "아쉬운점", "직접겪은일", "맛묘사", "할인링크", "표시", "말투", "시작", "마무리"]


def left():
    return TIME_LIMIT - (time.time() - T0)


def pages(q):
    """(통합검색 칸들, 블로그 탭 글 순서) 또는 None."""
    e = urllib.parse.quote(q)
    out = []
    for url in (f"https://search.naver.com/search.naver?query={e}",
                f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={e}"):
        html = ""
        for attempt in range(2):
            try:
                html = hotmenu.fetch(url)
            except Exception:
                html = ""
            if serp.SEC_RE.search(html or "") or serp.POST_RE.search(serp.unescape(html or "")):
                break
            html = ""
            time.sleep(12)
        if not html:
            return None
        out.append(html)
        time.sleep(random.uniform(1.8, 3.4))
    return serp.sections(out[0]), serp.main_posts(out[1])


def read(meter, key):
    info = anatomy.parse_post(key)
    if not info:
        return None
    row = {k: v for k, v in info.items() if not k.startswith("_")}
    row["key"] = key
    row["title"] = row["title"][:120]
    text = info["_text"]
    user = ASK.replace("{title}", info["title"]).replace("{text}", text[:3500])
    content, status = clova.chat(meter, SYSTEM, user, max_tokens=420, guess_won=7)
    got = clova.parse_json(content) if status == "ok" else None
    if got:
        row["ai"] = {k: str(got.get(k) or "")[:20] for k in FIELDS}
    row["aiState"] = status if not got else "ok"
    return row


def blog_card(blog):
    """블로그 이름과 요즘 글(제목·날짜). 공개 RSS."""
    try:
        xml = hotmenu.fetch(f"https://rss.blog.naver.com/{blog}.xml", timeout=15)
    except Exception:
        return {}
    clean = lambda t: re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", t or "", flags=re.S).strip()
    head = xml.split("<item>")[0]
    name = clean((re.search(r"<title>(.*?)</title>", head, re.S) or [None, ""])[1])
    posts = []
    for block in re.findall(r"<item>(.*?)</item>", xml, re.S)[:50]:
        t = clean((re.search(r"<title>(.*?)</title>", block, re.S) or [None, ""])[1])
        c = clean((re.search(r"<category>(.*?)</category>", block, re.S) or [None, ""])[1])
        d = (re.search(r"<pubDate>(.*?)</pubDate>", block) or [None, ""])[1]
        n = (re.search(rf"{re.escape(blog)}/(\d+)", block, re.I) or [None, ""])[1]
        try:
            d = datetime.strptime(d[5:16], "%d %b %Y").date().isoformat()
        except ValueError:
            d = ""
        posts.append({"t": t[:80], "c": c[:30], "d": d, "n": n})
    return {"name": name[:40], "recent": posts}


def main():
    today = date.today()
    pool = {}
    for c in CITIES:
        for w in WANTS:
            pool[f"{c} {w}".strip()] = (c, w)
    vol = plan.volumes(pool)
    rows = [{"q": q, "city": pool[q][0], "want": pool[q][1], "monthly": v["monthly"]}
            for q, v in vol.items() if v["monthly"] >= 100]
    rows.sort(key=lambda r: -r["monthly"])
    print(f"여행 후보 {len(pool)}개 · 검색 수를 받은 것 {len(vol)}개", flush=True)

    end = plan.monday(today) - timedelta(days=1)
    start = plan.monday(today) - timedelta(weeks=60)
    series = plan.weekly_series([r["q"] for r in rows if r["want"]][:200], start, end)
    weeks = [start + timedelta(days=7 * i) for i in range(60)]
    back = plan.monday(today) - timedelta(days=364)
    for r in rows:
        s = series.get(r["q"])
        if not s:
            continue
        a = statistics.mean(s[i] for i, w in enumerate(weeks) if back - timedelta(weeks=4) <= w < back)
        for name, m in (("jan", 1), ("feb", 2)):
            idx = [i for i, w in enumerate(weeks) if (w + timedelta(days=3)).month == m and w < today - timedelta(weeks=20)]
            if a and idx:
                r[name] = round(statistics.mean(s[i] for i in idx) / a, 2)

    # 도시마다 고르게: 글로 쓸 만한 말(날씨·이심은 빼고)을 검색 수 차례로, 한 도시에 최대 여덟 개
    skip = {"", "여행", "자유여행", "1월 날씨", "2월 날씨", "이심", "공항에서 시내"}
    todo, per = [], Counter()
    for r in rows:
        if r["want"] in skip or per[r["city"]] >= 8:
            continue
        per[r["city"]] += 1
        todo.append(r)
    must = [r for r in rows if r["want"] in ("카페", "카페 추천", "디저트", "빵집", "맛집") and r not in todo[:N_SERP]]
    todo = todo[: N_SERP - 40] + must[:40]

    seen_in, blind = defaultdict(list), 0
    for i, r in enumerate(todo):
        if left() < 60 * 60 or blind >= 6:
            ERRORS.append(f"화면: {i}개에서 멈춤(빈 화면 {blind})")
            break
        got = pages(r["q"])
        if got is None:
            blind += 1
            time.sleep(60)
            continue
        secs, tab = got
        r["order"] = secs["_order"][:8]
        for name in ("review", "influencer", "ai_briefing", "intentblock"):
            for k, (b, n) in enumerate(secs.get(name, [])[:10]):
                seen_in[f"{b}/{n}"].append((r["q"], name, k + 1))
        for k, (b, n) in enumerate(tab[:10]):
            seen_in[f"{b}/{n}"].append((r["q"], "tab", k + 1))
        r["top"] = [f"{b}/{n}" for b, n in secs.get("review", [])[:7]]
        r["tab"] = [f"{b}/{n}" for b, n in tab[:10]]
    looked = [r for r in todo if "order" in r]
    print(f"화면 {len(looked)}곳 · 글 {len(seen_in)}편", flush=True)

    blogs = defaultdict(lambda: {"qs": set(), "review": 0, "tab": 0, "influencer": 0, "ai_briefing": 0, "keys": set()})
    for key, spots in seen_in.items():
        b = blogs[key.split("/")[0]]
        b["keys"].add(key)
        for q, name, _ in spots:
            b["qs"].add(q)
            if name in b:
                b[name] += 1
    top_blogs = sorted(blogs.items(), key=lambda kv: (-len(kv[1]["qs"]), -kv[1]["review"]))

    # 읽을 글: 통합검색에 든 것 먼저, 그다음 블로그 탭 위쪽. 검색어마다 번갈아.
    order, done = [], set()
    for depth in range(10):
        for r in looked:
            for lst in (r["top"], r["tab"]):
                if depth < len(lst) and lst[depth] not in done:
                    done.add(lst[depth])
                    order.append(lst[depth])
    old = {r["key"]: r for r in anatomy.load_jsonl(OUT / "posts.jsonl")}
    todo_read = [k for k in order if k not in old][:READ_N]
    budget = min(BUDGET, max(0, clova.CREDIT_WON - 12000 - clova.spent_total()))
    meter = clova.Meter("travel", budget)
    new = []
    for i in range(0, len(todo_read), 30):
        if left() < 15 * 60:
            ERRORS.append(f"글 읽기: 시간이 모자라 {i}편에서 멈춤")
            break
        with ThreadPoolExecutor(max_workers=3) as ex:
            got = [r for r in ex.map(lambda k: read(meter, k), todo_read[i:i + 30]) if r]
        anatomy.append_jsonl(OUT / "posts.jsonl", got)
        new += got
        if meter.stopped and meter.stopped != "budget":
            break
        if i % 150 == 0:
            print(f"  글 {i + 30}/{len(todo_read)} · {meter.spent:,.0f}원", flush=True)

    cards = []
    for blog, b in top_blogs[:90]:
        if left() < 5 * 60:
            break
        cards.append({"blog": blog, "queries": sorted(b["qs"]), "review": b["review"], "tab": b["tab"],
                      "influencer": b["influencer"], "ai": b["ai_briefing"], "posts": sorted(b["keys"])[:12],
                      "visitors": hotmenu.visitors(blog), **blog_card(blog)})
        time.sleep(0.2)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps({
        "generatedAt": anatomy.now_iso(), "candidates": len(pool), "measured": len(vol), "looked": len(looked),
        "read": len(new) + len(old), "errors": ERRORS[:40], "queries": rows, "blogs": cards,
        "minutes": round((time.time() - T0) / 60, 1),
    }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    if meter.calls or meter.errors:
        clova.append_usage(OUT / "usage.json", meter.entry(posts=len(new)))
    print(f"끝. 글 {len(new)}편 · HCX {meter.calls}회 · 약 {meter.spent:,.0f}원 · 멈춘 까닭 {meter.stopped} · 문제 {len(ERRORS)}건")


if __name__ == "__main__":
    main()
