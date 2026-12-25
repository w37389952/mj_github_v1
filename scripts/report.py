"""통합검색에 뜨는 글의 공통점 — 밤마다 쌓은 자료를 한 장으로 셈한다 (2026-12-26, 무료).

밤 작업(anatomy.py)이 검색어 460개쯤을 돌아가며 통합검색에 뜬 글과 못 뜬 글을 쌓는다. 그 표를 그대로 견주면
'못 뜬 글'이 블로그 탭 윗자리 글이라 댓글도 검색어도 많아 보이는 착시가 생긴다. 그래서 여기서는
  1) 글 나이, 블로그 크기처럼 자리를 크게 가르는 것부터 세고
  2) 나머지는 같은 검색어·같은 날 안에서, 글 나이와 블로그 크기를 맞춘 뒤 남는 차이만 본다.

읽는 곳: analysis/anatomy/posts.jsonl, obs.jsonl · 쓰는 곳: analysis/report/serp.json (분석 탭과 글쓰기 탭이 읽는다)
12월에 크레딧으로 한 번 읽어 둔 사진 줄(thumbs)과 메이트 글(mate)도 같은 파일에 요약한다.
크레딧을 쓰지 않고 네이버도 부르지 않는다. 몇 초면 끝난다.
"""

import html
import json
import math
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "report"
BAR = "ㅣ|｜│"
AGE_BINS = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 7), (8, 15), (16, 26), (27, 60), (61, 10 ** 6)]
SIZES = [(0, 100), (100, 200), (200, 500), (500, 1000), (1000, 2000), (2000, 5000), (5000, 10 ** 9)]
SMALL = 1000

# 글쓰기 항목: (이름, 글에서 값을 꺼내는 법). 숫자는 로그로 눌러 한 표준편차만큼 커질 때를 본다.
def writing(p, f):
    t = p.get("title") or ""
    log = lambda v: None if v is None else math.log1p(v)
    return {
        "첫 사진이 가게 외관": f["firstOutside"], "첫 사진이 먹을 것": f["firstFood"], "앞 4장이 밝다": f["bright4"],
        "앞 4장 중 먹을 것이 많다": f["food4"], "첫 사진에 글자를 얹었다": f["firstText"], "첫 사진이 여러 장 모음": f["firstCollage"],
        "해시태그가 많다": log(p.get("hashtags")), "글이 길다": log(p.get("chars")), "사진이 많다": log(p.get("photos")),
        "영상이 있다": f["videos"], "지도를 붙였다": f["map"], "댓글이 많다": log(p.get("comments")),
        "가격을 적었다": f["i_가격"], "영업시간을 적었다": f["i_영업시간"], "주차를 적었다": f["i_주차"], "웨이팅을 적었다": f["i_웨이팅"],
        "예약을 적었다": f["i_예약"], "가는 길을 적었다": f["i_가는길"], "맛을 자세히 썼다": f["tasteRich"], "겪은 일을 썼다": f["story"],
        "아쉬운 점도 썼다": f["cons"], "내돈내산 표시": f["ownMoney"], "해요체": f["haeyo"], "인사로 시작": f["startGreet"],
        "소제목으로 나눴다": f["sections"], "총평으로 끝냈다": f["verdict"],
        "제목이 길다": float(len(t)), "제목에 세로줄": any(c in t for c in BAR), "제목에 ‘추천’": "추천" in t,
        "제목에 ‘후기’": "후기" in t, "제목에 ‘내돈내산’": "내돈내산" in t, "제목에 역 이름": "역 " in t or t.endswith("역"),
        "제목에 숫자": any(c.isdigit() for c in t),
    }


def solve(a, b):
    """작은 연립방정식(가우스 소거). 넘파이 없이 돌게 한다."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        k = max(range(i, n), key=lambda r: abs(m[r][i]))
        if abs(m[k][i]) < 1e-12:
            return None
        m[i], m[k] = m[k], m[i]
        for r in range(n):
            if r != i and m[r][i]:
                q = m[r][i] / m[i][i]
                for c in range(i, n + 1):
                    m[r][c] -= q * m[i][c]
    return [m[i][n] / m[i][i] for i in range(n)]


def effect(rows, name):
    """같은 검색어·같은 날 안에서, 글 나이 칸과 블로그 크기를 맞춘 뒤 이 항목이 통합검색에 들 확률을 몇 %p 바꾸나.
    오차는 검색어·날짜 무리를 한 덩어리로 보고 구한다."""
    use = [r for r in rows if r["f"].get(name) is not None]
    vals = [float(r["f"][name]) for r in use]
    if len(use) < 500 or len(set(vals)) < 2:
        return None
    flag = set(vals) <= {0.0, 1.0}
    unit = 1.0 if flag else st.pstdev(vals)
    groups = defaultdict(list)
    for r, v in zip(use, vals):
        x = [v / unit] + [1.0 if r["bin"] == b else 0.0 for b in range(1, len(AGE_BINS))] + [r["vis"], r["vis"] ** 2]
        groups[r["g"]].append((x, r["y"]))
    k = 1 + len(AGE_BINS) - 1 + 2
    xx, xy, packs = [[0.0] * k for _ in range(k)], [0.0] * k, []
    for g in groups.values():
        n = len(g)
        if n < 2:
            continue
        mx = [sum(x[j] for x, _ in g) / n for j in range(k)]
        my = sum(y for _, y in g) / n
        d = [([x[j] - mx[j] for j in range(k)], y - my) for x, y in g]
        packs.append(d)
        for x, y in d:
            for i in range(k):
                if x[i]:
                    xy[i] += x[i] * y
                    for j in range(k):
                        xx[i][j] += x[i] * x[j]
    for i in range(k):
        xx[i][i] += 1e-6
    beta = solve(xx, xy)
    first = solve(xx, [1.0] + [0.0] * (k - 1))        # 역행렬의 첫 줄
    if not beta or not first:
        return None
    var = 0.0
    for d in packs:
        s = sum(sum(first[j] * x[j] for j in range(k)) * (y - sum(beta[j] * x[j] for j in range(k))) for x, y in d)
        var += s * s
    side = lambda y: st.mean(v for r, v in zip(use, vals) if r["y"] == y)
    return {"label": name, "effect": round(beta[0] * 100, 1), "se": round(math.sqrt(var) * 100, 1), "n": len(use),
            **({"in": round(side(1) * 100), "out": round(side(0) * 100)} if flag else {})}


EAT = {"음식", "디저트·빵", "음료"}
KIND = {"외관": "가게 밖", "풍경·거리": "가게 밖", "내부전경": "가게 안", "좌석·창가": "가게 안"}


def photos():
    """글 앞쪽 사진 네 장. 통합검색 1~3위 글과 내 글을 자리마다 견준다(2026-12-06에 읽은 1,180편)."""
    rows = anatomy.load_json(ROOT / "analysis/thumbs/results.json", []) or []
    groups = {"통합검색 1~3위": [r for r in rows if r["surface"] == "all" and (r.get("rank") or 99) <= 3],
              "내 글": [r for r in rows if r["surface"] == "mine"]}
    kind = lambda x: "먹을 것" if x in EAT else KIND.get(x, "그 밖")
    out = {}
    for name, g in groups.items():
        g = [r for r in g if (r.get("labels") or {}).get("종류")]
        strip = [r for r in g if r.get("stripLabels")]
        if not strip:
            continue
        seats = [[kind(r["labels"]["종류"]) for r in g]]
        for k in "234":
            seats.append([kind(r["stripLabels"][k]["종류"]) for r in strip if (r["stripLabels"].get(k) or {}).get("종류")])
        eat = [sum(kind(x) == "먹을 것" for x in [r["labels"]["종류"]] + [v.get("종류") for v in r["stripLabels"].values()]) for r in strip]
        pct = lambda f: round(sum(map(f, g)) / len(g) * 100)
        out[name] = {"n": len(g), "seats": [{k: round(c / len(s) * 100) for k, c in Counter(s).most_common()} for s in seats],
                     "noFood": round(sum(e == 0 for e in eat) / len(eat) * 100), "food": round(st.mean(eat), 2),
                     "text": pct(lambda r: r["labels"].get("글자") != "없음"), "collage": pct(lambda r: r["labels"].get("모음") == "여러장"),
                     "people": pct(lambda r: r["labels"].get("사람") != "없음"), "bright": pct(lambda r: r["labels"].get("밝기") == "밝음")}
    return out


ASKED = [("어디 갈까", r"추천|맛집|가볼|어디|갈 ?만"), ("메뉴", r"메뉴|대표|세트|코스"), ("가는 길·근처", r"위치|가는|교통|근처|주변|역"), ("가격", r"가격|얼마|비용|요금|금액"),
         ("주차", r"주차"), ("분위기·누구랑", r"분위기|데이트|아이|가족|모임|회식|혼자|소개팅|커플|친구|부모님"), ("영업시간", r"영업|시간|몇 시|휴무"), ("예약·웨이팅", r"예약|웨이팅|대기|줄 ")]


def questions(p):
    """AI가 뽑은 '이 글이 답하는 질문'. 답의 꼴이 깨져 통째로 남은 것(raw)에서도 건져 낸다."""
    a = p.get("analysis") or {}
    q = a.get("답하는질문") or a.get("답하는 질문")
    if q is None and a.get("raw"):
        m = re.search(r'답하는 ?질문"?\s*:\s*\[(.*?)\]', a["raw"], re.S)
        q = re.findall(r'"((?:[^"\\]|\\.)+)"', m.group(1)) if m else []
    return [str(x) for x in ([q] if isinstance(q, str) else q or [])]


def mates():
    """메이트가 쓴 먹고 마시는 글과 내 글. 무엇을 적었고 어떤 질문에 답하나."""
    rows = (anatomy.load_json(ROOT / "analysis/mate/posts.json", {}) or {}).get("posts") or []
    mine, theirs = [p for p in rows if p["mine"]], [(p, questions(p)) for p in rows if not p["mine"]]
    food = [(p, q) for p, q in theirs if re.search(r"맛집|카페|식당|디저트|베이커리|술집|메뉴", p["title"] + " " + " ".join(q))]
    if not mine or not food:
        return {}
    share = lambda g, k: round(sum(bool(p["shape"]["info"].get(k)) for p in g) / len(g) * 100)
    eat, asked = [p for p, _ in food], [q for _, q in food if q]
    mid = lambda g, k: st.median(p["shape"][k] for p in g)
    return {"read": len(theirs), "food": len(food), "mine": len(mine),
            "info": [[k, share(eat, k), share(mine, k)] for k in ("메뉴", "영업시간", "주소", "주차", "가격", "좌석", "웨이팅", "예약", "휴무", "화장실")],
            "asked": [[k, round(sum(any(re.search(rx, x) for x in q) for q in asked) / len(asked) * 100)] for k, rx in ASKED],
            "shape": {k: [mid(eat, k), mid(mine, k)] for k in ("chars", "photos", "titleLen")}}


def main():
    posts = {p["key"]: p for p in anatomy.load_jsonl(ROOT / "analysis/anatomy/posts.jsonl")}
    obs = anatomy.load_jsonl(ROOT / "analysis/anatomy/obs.jsonl")
    blog = lambda o: o["key"].split("/")[0]
    size = {}
    for k, p in posts.items():
        if p.get("visitors") is not None:
            size[k.split("/")[0]] = p["visitors"]

    def age(o):
        p = posts.get(o["key"]) or {}
        return (date.fromisoformat(o["d"]) - date.fromisoformat(p["posted"])).days if p.get("posted") else None

    ins = [o for o in obs if o["side"] == "in"]
    days = sorted({o["d"] for o in obs})
    ages = [a for a in map(age, ins) if a is not None and a >= 0]
    hist = Counter(min(a, 46) for a in ages)

    ranks = []
    for r in range(1, 8):
        a = sorted(x for x in (age(o) for o in ins if o["rank"] == r) if x is not None)
        v = [size[blog(o)] for o in ins if o["rank"] == r and blog(o) in size]
        ranks.append({"rank": r, "age": st.median(a), "from": a[len(a) // 4], "to": a[len(a) * 3 // 4],
                      "visitors": int(st.median(v)), "small": round(sum(x < SMALL for x in v) / len(v) * 100)})

    outs = [o for o in obs if o["side"] == "out"]
    tab_ages = [a for a in map(age, outs) if a is not None and a >= 0]
    tab_hist = Counter(min(a, 46) for a in tab_ages)
    tab = []
    for r in range(1, 9):
        v = [size[blog(o)] for o in outs if o["rank"] == r and blog(o) in size]
        tab.append({"rank": r, "visitors": int(st.median(v))})
    middle = lambda side, k: st.median(posts[o["key"]].get(k) or 0 for o in side if o["key"] in posts)
    styles = {k: [middle(ins, k), middle(outs, k)] for k in ("chars", "photos", "comments")}

    fresh = [o for o in obs if blog(o) in size and (age(o) is not None and age(o) <= 26)]
    sizes = []
    for lo, hi in SIZES:
        g = [o for o in fresh if lo <= size[blog(o)] < hi]
        sizes.append({"from": lo, "to": hi if hi < 10 ** 9 else None, "n": len(g),
                      "in": round(sum(o["side"] == "in" for o in g) / max(len(g), 1) * 100)})

    # 통합검색에 뜬 글 가운데 블로그 탭 위쪽에도 있는 글: 못 뜬 글 일곱 편의 자리 번호 사이가 빈 만큼이 뜬 글이다.
    boards = defaultdict(lambda: {"in": [], "out": []})
    for o in obs:
        boards[(o["kw"], o["d"])][o["side"]].append(o)
    both = [(max(o["rank"] for o in g["out"]) - 7, len(g["in"])) for g in boards.values() if len(g["out"]) == 7 and g["in"]]

    types = []
    for t in sorted({o["type"] for o in ins}):
        v = [size[blog(o)] for o in ins if o["type"] == t and o["rank"] <= 3 and blog(o) in size]
        a = [x for x in (age(o) for o in ins if o["type"] == t) if x is not None]
        types.append({"type": t, "queries": len({o["kw"] for o in ins if o["type"] == t}), "top3": int(st.median(v)),
                      "small": round(sum(x < SMALL for x in v) / len(v) * 100), "within26": round(sum(x <= 26 for x in a) / len(a) * 100)})

    rows = []
    for o in obs:
        p, a = posts.get(o["key"]), age(o)
        if not p or not p.get("text") or p.get("visitors") is None or a is None or a < 0:
            continue
        rows.append({"g": (o["kw"], o["d"]), "y": 1.0 if o["side"] == "in" else 0.0, "vis": math.log10(p["visitors"] + 10),
                     "bin": next(i for i, (x, y) in enumerate(AGE_BINS) if x <= a <= y), "f": writing(p, anatomy.feats(p, o))})
    effects = [e for e in (effect(rows, k) for k in rows[0]["f"]) if e]

    # 검색어마다 가장 요즘 잰 날의 1~3위 글. 눌러서 바로 읽어 보라고 제목과 주소만 담는다.
    last = {}
    for o in ins:
        last[o["kw"]] = max(last.get(o["kw"], ""), o["d"])
    seats = defaultdict(list)
    for o in ins:
        if o["rank"] <= 3 and o["d"] == last[o["kw"]] and o["key"] in posts:
            seats[(o["type"], o["kw"])].append([o["rank"], o["key"], html.unescape(posts[o["key"]]["title"])[:70], age(o), size.get(blog(o))])
    board = [{"q": q, "type": t, "d": last[q], "top": sorted(v)} for (t, q), v in sorted(seats.items())]

    OUT.mkdir(parents=True, exist_ok=True)
    out = {
        "generatedAt": anatomy.now_iso(), "from": days[0], "to": days[-1], "posts": len(posts), "queries": len(last), "seats": len(ins),
        "within": {str(d): round(sum(a <= d for a in ages) / len(ages) * 100) for d in (7, 14, 26)},
        "ageHist": [hist.get(d, 0) for d in range(47)], "ranks": ranks, "sizes": sizes,
        "tab": {"ageHist": [tab_hist.get(d, 0) for d in range(47)], "ranks": tab, "posts": len(tab_ages),
                "within": {str(d): round(sum(a <= d for a in tab_ages) / len(tab_ages) * 100) for d in (7, 15, 26)}},
        "styles": styles,
        "bothPct": round(sum(h for h, _ in both) / sum(n for _, n in both) * 100), "types": types,
        "effects": sorted(effects, key=lambda e: -e["effect"]), "compared": len(rows),
        "photos": photos(), "mate": mates(), "board": board,
    }
    (OUT / "serp.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"글 {len(posts):,}편 · 검색어 {len(last)}개 · 견준 줄 {len(rows):,}")
    for e in out["effects"]:
        print(f"  {e['effect']:+5.1f} ±{e['se']:.1f}  {e['label']}  {e.get('in', '')} {e.get('out', '')}")
    print({k: v for k, v in out.items() if k in ("within", "ranks", "sizes", "bothPct", "types")})


if __name__ == "__main__":
    main()
