"""해외여행 조사(travel.py) 원본을 분석 탭이 읽을 만큼만 추린다 (2027-01-01, 매주, 무료). 네이버를 부르지 않는다.

읽는 곳: analysis/travel/summary.json, posts.jsonl · 쓰는 곳: analysis/travel/report.json
"""

import json
import re
import statistics as st
import sys
from collections import defaultdict
from datetime import date
from html import unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "analysis" / "travel"
MANY = re.compile(r"\d+\s?(곳|군데|선|가지|개|종|위)|best|top|베스트|모음|총정리|리스트|추천\s?\d|\d\s?추천", re.I)
ADS = {"r4kvw-obe7_d", "reserve001"}                       # 업체가 도배한 글
MEDIA = {"trip_atoz", "the_trip_", "the_trip", "travie2005", "bricksmagazine", "gotokyo-kr"}      # 여행 매체와 관광청
FOOD = {"맛집", "카페", "디저트", "빵집", "카페 추천"}
SWEET = {"카페", "디저트", "빵집", "카페 추천"}
SMALL = 1000


def main():
    t = anatomy.load_json(OUT / "summary.json", {}) or {}
    posts = {r["key"]: r for r in anatomy.load_jsonl(OUT / "posts.jsonl")}
    today = date.fromisoformat(t["generatedAt"][:10])
    cards = {b["blog"]: b for b in t["blogs"]}
    size = {**{b: c.get("visitors") for b, c in cards.items()}, **(t.get("visitors") or {})}
    queries = t["queries"]
    seen = [x for x in queries if x.get("order") and "review" in x["order"]]
    blog = lambda k: k.split("/")[0]
    vis = lambda k: size.get(blog(k))
    slot = lambda x: x["order"].index("review") + 1
    ai = lambda x: "ai_briefing" in x["order"][:slot(x) - 1]
    title = lambda k: unescape(unescape((posts.get(k) or {}).get("title") or "")).strip()

    def days(k):
        p = (posts.get(k) or {}).get("posted")
        return (today - date.fromisoformat(p)).days if p else None

    # 1) 무엇을 많이 찾나
    kinds = []
    for w in ("가볼만한곳", "맛집", (t.get("weather") or ["1월 날씨"])[0], "이심", "쇼핑리스트", "기념품", "숙소 추천", "여행 코스", "호텔 추천", "여행 준비물", "공항에서 시내", "2박3일", "카페"):
        rows, look = [x for x in queries if x["want"] == w], [x for x in seen if x["want"] == w]
        if not rows:
            continue
        top = [v for x in look for v in map(vis, x["top"][:3]) if v is not None]
        kinds.append({"name": w, "monthly": sum(x["monthly"] for x in rows), "looked": len(look),
                      "slot": int(st.median(map(slot, look))) if look else None, "ai": round(100 * sum(map(ai, look)) / len(look)) if look else None,
                      "small": [sum(v < SMALL for v in top), len(top)]})
    kinds.sort(key=lambda k: -k["monthly"])

    # 2) 도시마다
    name = {x["city"]: x["monthly"] for x in queries if not x["want"]}
    late = set((t.get("weather") or ["", "2월 날씨"])[1:]) | {"여행", "맛집 추천", "카페 추천"}
    cities = []
    for c in sorted(name, key=lambda c: -sum(x["monthly"] for x in queries if x["city"] == c)):
        words = sorted((x for x in queries if x["city"] == c and x["want"] and x["want"] not in late), key=lambda x: -x["monthly"])
        shown = [{"q": x["q"], "monthly": x["monthly"], "slot": slot(x), "ai": ai(x),
                  "top": [[i + 1, k, title(k), days(k), vis(k)] for i, k in enumerate(x["top"][:5]) if title(k) and blog(k) not in ADS][:3]}
                 for x in sorted((x for x in seen if x["city"] == c), key=lambda x: -x["monthly"])]
        if words:
            cities.append({"name": c, "monthly": name[c], "words": [[x["want"], x["monthly"]] for x in words[:10]], "seen": [s for s in shown if s["top"]]})

    # 3) 참고할 블로그
    seat = defaultdict(list)
    for x in seen:
        for i, k in enumerate(x["top"][:5]):
            seat[blog(k)].append((i + 1, -x["monthly"], x["q"], k, x["want"]))
    places = sorted(name, key=len, reverse=True) + ["일본", "베트남", "태국", "중국", "유럽", "해외", "호텔", "공항", "항공", "여행"]

    def share(b):
        titles = [r["t"] for r in (cards.get(b) or {}).get("recent") or []]
        return round(100 * sum(any(c in x for c in places) for x in titles) / len(titles)) if titles else None

    def line(b, want=None):
        rows, used = [], set()
        for r, _, q, k, w in sorted(seat.get(b, [])):
            if (not want or w in want) and q not in used:
                used.add(q)
                rows.append([q, r, k])
        return {"blog": b, "name": unescape((cards.get(b) or {}).get("name") or b), "visitors": size.get(b), "travel": share(b), "seats": rows[:4]}

    sweet = lambda b: len({q for r, _, q, _, w in seat[b] if w in SWEET and r <= 3})
    cafe = sorted((b for b in seat if sweet(b) and b in cards and b not in MEDIA | ADS), key=lambda b: (-sweet(b), -(size.get(b) or 0)))[:14]
    big = sorted((b for b in cards if (size.get(b) or 0) >= 2000 and (share(b) or 0) >= 60 and b not in cafe and b not in MEDIA | ADS), key=lambda b: -size[b])
    media = sorted((b for b in MEDIA if seat.get(b)), key=lambda b: -len(seat[b]))
    blogs = [{"group": g, "rows": [line(b, w) for b in bs]} for g, bs, w in (
        ("여행지 카페 글이 위에 뜨는 블로그", cafe, FOOD), ("방문자가 많은 여행 블로그", big, None), ("여행 매체와 관광청", media, None)) if bs]

    # 4) 어떻게 썼나
    def pct(want, side):
        keys = [k for x in seen if x["want"] == want for k in (x["top"][:3] if side == "top" else [k for k in x["tab"][:10] if k not in x["top"]]) if title(k)]
        return round(100 * sum(bool(MANY.search(title(k))) for k in keys) / len(keys)) if keys else None
    age = [d for d in (days(k) for x in seen for k in x["top"][:3]) if d is not None]
    small = [v for x in seen if x["want"] == "카페" for v in map(vis, x["top"][:3]) if v is not None]
    how = {"many": {w: [pct(w, "top"), pct(w, "tab")] for w in ("카페", "맛집", "가볼만한곳", "숙소 추천", "호텔 추천")},
           "age": [int(st.median(age)), sum(d <= 29 for d in age), len(age)], "cafeSmall": int(st.median(small)) if small else None}
    out = {"generatedAt": t["generatedAt"][:10], "measured": t["measured"], "looked": len(seen), "read": t["read"], "kinds": kinds, "cities": cities, "blogs": blogs, "how": how}
    (OUT / "report.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"도시 {len(cities)}곳 · 화면 {len(seen)}곳 · {how}")
    for g in blogs:
        print(g["group"], len(g["rows"]), [r["name"] for r in g["rows"][:5]])


if __name__ == "__main__":
    main()
