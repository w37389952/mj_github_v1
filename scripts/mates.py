"""통합검색 1~3위에 든 메이트 블로그 (2027-01-01, 매주, 무료).

MJ: "메이트 글은 어차피 통합검색 3위까지 뜨는게 메이트 글 아니야? 메이트만 모아서 보는게 안되는거야?"

네이버 메이트는 달마다 바뀌고, 뽑힌 블로그는 첫 화면에 '몇 년 몇 월, 어떤 주제' 메이트인지 배지가 달린다.
밤 작업이 쌓은 자리 기록(analysis/anatomy)에서 1~3위에 든 블로그를 뽑아 그 배지를 읽고,
메이트가 자리를 얼마나 차지했는지와 메이트가 쓴 글만 모은다. AI도 크레딧도 쓰지 않는다.
결과: analysis/report/mates.json (분석 탭이 읽고, blogs.py가 메이트 표시에 쓴다)
"""

import html
import json
import statistics as st
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402
import report  # noqa: E402
import thumbs  # noqa: E402
from collect_blog import MY_BLOGS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "report" / "mates.json"
WEEKS = 4                    # 요즘 네 주의 자리만 본다. 메이트가 달마다 바뀐다
SMALL = 1000


def badge(blog):
    """{"name", "topic", "ym"} 또는 메이트가 아니면 {}. 못 읽으면 None."""
    time.sleep(0.25)
    for wait in (3, 0):
        try:
            req = Request(f"https://m.blog.naver.com/api/blogs/{blog}", headers={"User-Agent": thumbs.UA_M, "Referer": f"https://m.blog.naver.com/{blog}"})
            with urlopen(req, timeout=15) as r:
                d = json.load(r)
            d = d.get("result") or d
            i = d.get("mateInfo") or {}
            return {"name": html.unescape(d.get("blogName") or blog), "topic": i.get("topic") or "", "ym": [i.get("year"), i.get("month")]} if d.get("isNaverMateBlog") else {}
        except Exception:
            time.sleep(wait)
    return None


def pct(some, total):
    return round(100 * some / total) if total else None


def main(read=badge):
    posts = {p["key"]: p for p in anatomy.load_jsonl(ROOT / "analysis/anatomy/posts.jsonl")}
    obs = [o for o in anatomy.load_jsonl(ROOT / "analysis/anatomy/obs.jsonl") if o["side"] == "in" and o["rank"] <= 3]
    line = (date.fromisoformat(max(o["d"] for o in obs)) - timedelta(weeks=WEEKS)).isoformat()
    obs = [o for o in obs if o["d"] > line]
    blog = lambda o: o["key"].split("/")[0]
    names = sorted({blog(o) for o in obs} - set(MY_BLOGS))
    with ThreadPoolExecutor(3) as ex:
        got = dict(zip(names, ex.map(read, names)))
    known = {b for b, v in got.items() if v is not None}
    if len(known) < len(names) * 0.8:                       # 막힌 날은 지난주 것을 그대로 둔다
        print(f"배지를 {len(known)}/{len(names)}곳밖에 못 읽어서 저장하지 않음")
        sys.exit(1)
    mate = {b for b in known if got[b]}
    size = {k.split("/")[0]: p["visitors"] for k, p in posts.items() if p.get("visitors") is not None}
    obs = [o for o in obs if blog(o) in known]
    part = lambda g: pct(sum(blog(o) in mate for o in g), len(g))

    # 같은 크기끼리: 하루 1,000명 넘는 블로그가 1~3위에 올린 글을 메이트와 아닌 곳으로 나눈다
    once = {o["key"]: posts[o["key"]] for o in obs if o["key"] in posts and size.get(blog(o), 0) >= SMALL}
    sides = [[p for k, p in once.items() if (k.split("/")[0] in mate) == yes] for yes in (True, False)]
    title = lambda p: html.unescape(p.get("title") or "")
    mid = lambda k: [round(st.median(v for p in g if (v := p.get(k)) is not None)) for g in sides]
    has = lambda f: [pct(sum(map(f, g)), len(g)) for g in sides]
    vs = {"posts": list(map(len, sides)), "chars": mid("chars"), "photos": mid("photos"),
          "titleLen": [round(st.median(len(title(p)) for p in g)) for g in sides],
          "menu": has(lambda p: bool(report.MENU.search(title(p)))), "tip": has(lambda p: any(w in title(p) for w in ("추천", "가격", "주차", "웨이팅", "예약", "메뉴"))),
          "money": has(lambda p: "내돈내산" in title(p)), "marks": has(lambda p: any(c in title(p) for c in report.BAR + "[")), "links": has(lambda p: (p.get("links") or 0) > 0)}

    # 메이트마다 1~3위에 든 글. 같은 글은 가장 높은 자리로 한 번만
    best = defaultdict(dict)
    for o in sorted(obs, key=lambda o: o["d"]):
        b = blog(o)
        if b in mate and o["key"] in posts and (o["key"] not in best[b] or o["rank"] <= best[b][o["key"]][1]):
            best[b][o["key"]] = [o["kw"], o["rank"], o["key"], title(posts[o["key"]])[:70], o["type"], posts[o["key"]].get("posted")]
    rows = [{"blog": b, "name": got[b]["name"], "topic": got[b]["topic"], "visitors": size.get(b), "tops": len({o["kw"] for o in obs if blog(o) == b}),
             "posts": sorted(v.values(), key=lambda x: (x[1], x[0]))[:5]} for b, v in best.items()]
    rows.sort(key=lambda r: (-r["tops"], -(r["visitors"] or 0)))
    kinds = sorted(({"type": t, "mate": part([o for o in obs if o["type"] == t])} for t in {o["type"] for o in obs}), key=lambda x: -x["mate"])
    bands = [(0, 500), (500, 1000), (1000, 3000), (3000, 10 ** 9)]
    yms = [tuple(got[b]["ym"]) for b in mate if got[b]["ym"][0]]
    out = {"generatedAt": anatomy.now_iso(), "from": min(o["d"] for o in obs), "to": max(o["d"] for o in obs), "ym": max(set(yms), key=yms.count) if yms else None,
           "blogs": [len(known), len(mate)], "seats": [part([o for o in obs if o["rank"] == r]) for r in (1, 2, 3)], "seatsBig": [part([o for o in obs if o["rank"] == r and size.get(blog(o), 0) >= SMALL]) for r in (1, 2, 3)],
           "all": part(obs), "kinds": kinds,
           "sizes": [{"from": lo, "to": hi if hi < 10 ** 9 else None, "mate": pct(sum(b in mate and lo <= size.get(b, -1) < hi for b in known), sum(lo <= size.get(b, -1) < hi for b in known))} for lo, hi in bands],
           "vs": vs, "rows": rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"블로그 {len(known)}곳 중 메이트 {len(mate)}곳 · 1~3위의 {out['all']}% · 자리별 {out['seats']} · {out['ym']}")
    print(kinds, out["sizes"], vs, sep="\n")


if __name__ == "__main__":
    main()
