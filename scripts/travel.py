"""해외여행 글 조사 — 무엇을 많이 찾고, 지금 위에 뜬 글은 무엇이고, 누가 잘 나오나 (2026-12-26, 매주 화요일, 무료).

MJ: "해외여행은 왜 무료로는 안되는거지? 같은 글인데." (2027-01-01)
처음 한 번은 크레딧으로 글을 읽혀 봤지만 화면에 쓰는 값은 모두 센 값이었다. 그래서 AI 없이 매주 돈다.

  1. 도시 × 하고 싶은 것(카페·맛집·코스·쇼핑…)의 한 달 검색 수
  2. 많이 찾는 말로 통합검색과 블로그 탭을 열어, 위에 뜬 글과 블로그를 모은다
  3. 위에 뜬 글을 열어 길이와 사진 수를 센다(본문은 저장하지 않는다)
  4. 자주 뜬 블로그는 이름·방문자·요즘 글 제목까지 본다

저장소가 공개라 남의 글 본문·사진은 저장하지 않는다. 주소·제목과 센 값만 남긴다.
결과: analysis/travel/summary.json, posts.jsonl → travel_report.py가 추려 report.json
"""

import json
import os
import random
import re
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402
import hotmenu  # noqa: E402
import plan  # noqa: E402
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "travel"
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
N_SERP = int(_env("TRAVEL_SERP", "130"))
READ_N = int(_env("TRAVEL_READ", "600"))
TIME_LIMIT = float(_env("TRAVEL_MINUTES", "100")) * 60
T0 = time.time()
plan.TIME_LIMIT = 10 ** 9
ERRORS = plan.ERRORS

CITIES = """도쿄 오사카 교토 후쿠오카 삿포로 오키나와 나고야 고베 유후인 벳푸 다카마쓰 마쓰야마 시즈오카 가고시마 구마모토 히로시마 나가사키 요코하마
타이베이 대만 타이중 가오슝 타이난 홍콩 마카오 상하이 칭다오 베이징 충칭 다낭 나트랑 푸꾸옥 호치민 하노이 달랏 호이안 방콕 치앙마이 푸켓 파타야
싱가포르 쿠알라룸푸르 코타키나발루 발리 세부 보홀 보라카이 마닐라 괌 사이판 하와이 파리 런던 로마 바르셀로나 스위스 프라하 이스탄불 뉴욕 LA 시드니 멜버른 몽골""".split()
NOW = anatomy.clova.today_kst()                    # 한국 날짜. 크레딧은 부르지 않는다
WEATHER = [f"{NOW.month}월 날씨", f"{NOW.month % 12 + 1}월 날씨"]          # 이달과 다음 달
WANTS = ["", "여행", "자유여행", "여행 코스", "2박3일", "3박4일", "4박5일", "카페", "카페 추천", "맛집", "맛집 추천", "디저트", "빵집", "브런치", "이자카야",
         "쇼핑리스트", "기념품", "편의점", "호텔 추천", "숙소 추천", "여행 경비", "여행 준비물", *WEATHER, "야경", "가볼만한곳", "공항에서 시내", "이심"]
KIND = {"카페": "카페", "카페 추천": "카페", "디저트": "카페", "빵집": "카페", "브런치": "카페",
        "맛집": "맛집", "맛집 추천": "맛집", "이자카야": "맛집",
        "쇼핑리스트": "쇼핑", "기념품": "쇼핑", "편의점": "쇼핑",
        "호텔 추천": "숙소", "숙소 추천": "숙소"}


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


def read(key):
    time.sleep(random.uniform(0.2, 0.5))
    info = anatomy.parse_post(key)
    if not info:
        return None
    row = {k: v for k, v in info.items() if not k.startswith("_")}
    row["key"], row["title"] = key, row["title"][:120]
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
    pool = {}
    for c in CITIES:
        for w in WANTS:
            pool[f"{c} {w}".strip()] = (c, w)
    vol = plan.volumes(pool)
    rows = [{"q": q, "city": pool[q][0], "want": pool[q][1], "monthly": v["monthly"]}
            for q, v in vol.items() if v["monthly"] >= 100]
    rows.sort(key=lambda r: -r["monthly"])
    print(f"여행 후보 {len(pool)}개 · 검색 수를 받은 것 {len(vol)}개", flush=True)

    # 도시마다 고르게: 글로 쓸 만한 말(날씨·이심은 빼고)을 검색 수 차례로, 한 도시에 최대 여덟 개
    skip = {"", "여행", "자유여행", *WEATHER, "이심", "공항에서 시내"}
    todo, per = [], Counter()
    for r in rows:
        if r["want"] in skip or per[r["city"]] >= 8:
            continue
        per[r["city"]] += 1
        todo.append(r)
    must = [r for r in rows if r["want"] in ("카페", "카페 추천", "디저트", "빵집", "맛집") and r not in todo[:N_SERP]]
    todo = todo[: N_SERP - 40] + must[:40]
    # 날씨·이심·시내 가는 길은 글감이 아니라 화면 짜임만 본다. 가장 많이 찾는 도시 세 곳씩.
    todo += [r for w in (WEATHER[0], "이심", "공항에서 시내") for r in [x for x in rows if x["want"] == w][:3]]

    seen_in, blind = defaultdict(list), 0
    for i, r in enumerate(todo):
        if left() < 35 * 60 or blind >= 6:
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
    new = []
    for i in range(0, len(todo_read), 30):
        if left() < 12 * 60:
            ERRORS.append(f"글 읽기: 시간이 모자라 {i}편에서 멈춤")
            break
        with ThreadPoolExecutor(max_workers=3) as ex:
            new += [r for r in ex.map(read, todo_read[i:i + 30]) if r]
        if i % 150 == 0:
            print(f"  글 {i + 30}/{len(todo_read)}", flush=True)
    # 이번에 뜬 글과 요즘 읽은 글만 남긴다. 매주 돌아도 파일이 끝없이 자라지 않게.
    keep = {**old, **{r["key"]: r for r in new}}
    line = (NOW - timedelta(days=45)).isoformat()
    keep = [r for k, r in keep.items() if k in seen_in or (r.get("posted") or "") >= line]
    if len(looked) >= 30:
        (OUT / "posts.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in keep), encoding="utf-8")

    # 위 다섯 자리에 든 블로그의 하루 방문자
    seated = sorted({k.split("/")[0] for r in looked for k in r["top"][:5]})
    with ThreadPoolExecutor(max_workers=3) as ex:
        visitors = dict(zip(seated, ex.map(hotmenu.visitors, seated)))

    cards = []
    for blog, b in top_blogs[:90]:
        if left() < 5 * 60:
            break
        cards.append({"blog": blog, "queries": sorted(b["qs"]), "review": b["review"], "tab": b["tab"],
                      "influencer": b["influencer"], "ai": b["ai_briefing"], "posts": sorted(b["keys"])[:12],
                      "visitors": visitors[blog] if blog in visitors else hotmenu.visitors(blog), **blog_card(blog)})
        time.sleep(0.2)

    if len(looked) < 30:                          # 검색이 막힌 날은 지난주 것을 그대로 둔다
        print(f"화면을 {len(looked)}곳밖에 못 봐서 저장하지 않음. {ERRORS[:5]}")
        sys.exit(1)
    (OUT / "summary.json").write_text(json.dumps({
        "generatedAt": NOW.isoformat(), "candidates": len(pool), "measured": len(vol), "looked": len(looked),
        "read": len({k for k in order if k in {r["key"] for r in keep}}), "errors": ERRORS[:40], "queries": rows, "blogs": cards, "visitors": visitors,
        "weather": WEATHER, "minutes": round((time.time() - T0) / 60, 1),
    }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"끝. 화면 {len(looked)}곳 · 새로 읽은 글 {len(new)}편 · {(time.time() - T0) / 60:.0f}분 · 문제 {len(ERRORS)}건")


if __name__ == "__main__":
    main()
