"""참고할 블로그 — 통합검색 1~3위에 자주 든 블로그와 카페·맛집 메이트가 무엇을 쓰나 (2026-12-26, 매주, 무료).

MJ: "나랑 같은 결인 블로그를 방문자가 큰 순으로 보고 싶어. 그 블로그와 1위 글로 바로 갔으면 좋겠고,
     많은 블로그를 볼 수 있는 건 좋아. 1~3위에 자주 나온 블로그와 카페·맛집 메이트는 필요해."

공개 RSS의 최근 글 50편 제목으로 카페·빵·맛집·술집 몫과 지역을 어림하고, 방문자 수를 읽는다.
1~3위에 든 글은 밤 작업이 쌓은 자리 기록(analysis/anatomy)에서 가져온다. 크레딧을 쓰지 않는다.
결과: analysis/report/blogs.json
"""

import html
import json
import re
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402
import collect_keywords as ck  # noqa: E402
import hotmenu  # noqa: E402
import mates as badges  # noqa: E402
import plan  # noqa: E402
import travel  # noqa: E402
from collect_blog import MY_BLOGS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "report" / "blogs.json"
PICKS = ["morningapple6", "ekdzhd7777", "yase90", "junglks"]        # MJ가 고른 메이트 가운데 참고할 만하다고 한 곳(2026-12-26)
SMALL = 1000
MIN_TOP = 3                                                        # 1~3위에 든 검색어가 이만큼은 돼야 '자주'다

OFF = re.compile(r"레시피|만들기|만드는 ?법|끓이는|키즈카페|방탈출|만화카페|스터디카페|룸카페|보드게임카페|네이버 ?카페|호텔|펜션|숙소|리조트|에어비앤비|캠핑|글램핑|항공|공항"
                 r"|비행기|여권|유심|이심|편의점|다이소|올리브영|쿠팡|이마트|코스트코|마트|팝업|전시|공연|뮤지컬|콘서트|영화|드라마|서평|주식|부동산|청약|세금|보험|병원|치과|피부과|한의원"
                 r"|헬스|필라테스|요가|육아|임신|출산|유치원|초등|강아지|고양이|화장품|향수|쿠션|패션|코디|운동화|가방|노트북|아이폰|갤럭시|체험단 모집|일상|주간일기|블챌|가볼만한|여행 코스|축제")
KINDS = [
    ("카페", re.compile(r"카페|커피|로스터|로스팅|에스프레소|찻집|티룸|티하우스|다방|아인슈페너|라떼|핸드드립|cafe|coffee|roast", re.I)),
    ("빵·디저트", re.compile(r"베이커리|빵|디저트|케이크|케익|도넛|도너츠|쿠키|휘낭시에|마들렌|타르트|크루아상|크로와상|베이글|스콘|푸딩|젤라또|아이스크림|빙수|크레페|떡(?!볶이|국)|와플|파이|마카롱|초콜릿|약과|바게트|브레드|bakery", re.I)),
    ("술집", re.compile(r"술집|와인|이자카야|포차|맥주|호프|칵테일|위스키|펍|막걸리|주점|사케|하이볼|LP바|재즈바|오뎅바|[가-힣]+ 바 |bar\b|pub\b", re.I)),
    ("맛집", re.compile(r"맛집|식당|고기|국밥|국수|칼국수|파스타|피자|버거|돈까스|돈카츠|초밥|스시|횟집|회 |라멘|우동|소바|쌀국수|마라|짜장|짬뽕|중식|일식|한식|양식|백반|정식|갈비|삼겹|곱창|족발|보쌈|치킨|닭|해장"
                     r"|찌개|전골|샤브|훠궈|양꼬치|뷔페|브런치|레스토랑|오마카세|떡볶이|떡국|분식|김밥|덮밥|냉면|만두|장어|곰탕|설렁탕|쭈꾸미|낙지|조개|대게|스테이크|타코|밥집|노포")),
]
AREAS = {a for a in set(ck.AREAS) | set(plan.SHORT_AREAS) if a not in ("시청", "이수", "신사", "상수")}
SEOUL = re.compile("서울|" + "|".join(sorted(map(re.escape, AREAS), key=len, reverse=True)))
ELSE = re.compile(r"부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주|수원|성남|분당|판교|용인|고양|일산|안양|부천|평택|화성|동탄|김포|파주|의정부|구리|하남|남양주|천안|청주|전주"
                  r"|춘천|강릉|속초|양양|포항|경주|창원|김해|진주|여수|순천|목포|군산|송도|구월동|부평|서면|해운대|광안리|전포|동성로|일본|도쿄|오사카|후쿠오카|교토|대만|베트남|다낭|방콕|발리")


def kind(title):
    if OFF.search(title) and not re.search(r"맛집|카페 (추천|신상)|신상 ?카페|베이커리", title):
        return "그 밖"
    return next((name for name, rule in KINDS if rule.search(title)), "그 밖")


def shares(titles):
    n = len(titles) or 1
    c = Counter(map(kind, titles))
    return {k: round(c[k] / n * 100) for k in ("카페", "빵·디저트", "맛집", "술집", "그 밖")}


def per_week(recent):
    """요즘 글 50편의 날짜로 어림한, 한 주에 올리는 글 수."""
    days = sorted(date.fromisoformat(p["d"]) for p in recent if p.get("d"))
    return round((len(days) - 1) / max((days[-1] - days[0]).days, 1) * 7, 1) if len(days) >= 10 else None


def note_week(rows):
    """큰 블로그와 작은 블로그가 한 주에 몇 편 쓰나. report.py가 만든 big.json에 채운다."""
    path = OUT.with_name("big.json")
    big = anatomy.load_json(path, None)
    known = [r for r in rows if r["visitors"] is not None and r.get("perWeek") is not None]
    sides = [[r["perWeek"] for r in known if (r["visitors"] >= SMALL) == yes] for yes in (True, False)]
    if big and all(sides):
        big["week"] = {"n": list(map(len, sides)), "posts": [round(st.median(s)) for s in sides]}
        path.write_text(json.dumps(big, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main():
    posts = {p["key"]: p for p in anatomy.load_jsonl(ROOT / "analysis/anatomy/posts.jsonl")}
    obs = [o for o in anatomy.load_jsonl(ROOT / "analysis/anatomy/obs.jsonl") if o["side"] == "in" and o["rank"] <= 3]
    volume = {r["q"]: r["monthly"] for r in (anatomy.load_json(ROOT / "analysis/plan/latest.json", {}) or {}).get("queries") or []}
    demand = (anatomy.load_json(ROOT / "data/keywords.json", {}) or {}).get("demand") or {}
    want = lambda q: volume.get(q) or (demand.get(q) or 0) * 91          # 관심도 1은 한 달 약 91번

    seats, best = defaultdict(set), defaultdict(dict)
    for o in obs:
        b = o["key"].split("/")[0]
        seats[b].add(o["kw"])
        if o["key"] in posts:
            old = best[b].get(o["key"])
            if not old or (o["rank"], -want(o["kw"])) < (old[0], -want(old[1])):
                best[b][o["key"]] = (o["rank"], o["kw"])
    mates = [line.split()[0] for line in (ROOT / "analysis/mate/found.txt").read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    mine = set(MY_BLOGS)
    # 메이트는 1~3위에 든 글이 적어, 12월 6일 조사에서 이름 뺀 넓은 말로 뜬 글을 더한다.
    for p in (anatomy.load_json(ROOT / "analysis/topics/posts.json", {}) or {}).get("posts") or []:
        r = (p.get("seenBroad") or {}).get("review")
        if r and r <= 3 and p.get("넓은검색어") and p["blog"] in mates + PICKS:
            key = f"{p['blog']}/{p['logNo']}"
            best[p["blog"]].setdefault(key, (r, p["넓은검색어"]))
            posts.setdefault(key, {"title": p["title"], "posted": p["date"]})
            seats[p["blog"]].add(p["넓은검색어"])

    # 메이트는 달마다 바뀐다. 이달 배지가 달린 곳(mates.py)만 메이트로 적고, 1~3위에 두 번 넘게 든 푸드 메이트는 목록에 더한다.
    now = {r["blog"]: r for r in (anatomy.load_json(OUT.with_name("mates.json"), {}) or {}).get("rows") or []}
    names = sorted((set(mates) | set(PICKS) | {b for b, v in seats.items() if len(v) >= MIN_TOP} | {b for b, r in now.items() if r["topic"] == "푸드" and r["tops"] >= 2}) - mine)
    rows, pools = [], defaultdict(list)
    for b in names + sorted(mine):
        card = travel.blog_card(b)
        time.sleep(0.15)
        v = hotmenu.visitors(b)
        time.sleep(0.15)
        titles = [html.unescape(p["t"]) for p in card.get("recent") or []]
        if len(titles) < 10:
            continue
        s = shares(titles)
        groups = [g for g, ok in (("메이트", b in now or bool(badges.badge(b))), ("내가 고른 메이트", b in PICKS), ("1~3위", len(seats[b]) >= MIN_TOP)) if ok]
        for g in groups if b not in mine else ["내 글"]:
            pools[g] += titles
        if b in mine:
            continue
        near = s["카페"] + s["빵·디저트"]
        seoul = round(sum(bool(SEOUL.search(t)) and not ELSE.search(t) for t in titles) / len(titles) * 100)
        food = near + s["맛집"] + s["술집"]
        top, shown = [], set()
        for r, q, k in sorted(((r, q, k) for k, (r, q) in best[b].items()), key=lambda x: (x[0], -want(x[1]))):
            if q not in shown and len(top) < 4:                    # 같은 검색어로 뜬 글이 둘이면 하나만
                shown.add(q)
                top.append((r, q, k))
        rows.append({
            "blog": b, "name": html.unescape(card.get("name") or b), "visitors": v, "groups": groups, "tops": len(seats[b]),
            "cafe": near, "food": food, "seoul": seoul, "share": s, "perWeek": per_week(card.get("recent") or []),
            # 1: 카페·빵이 넷 중 하나를 넘고 서울 위주 / 2: 먹고 마시는 글이 절반을 넘는다 / 3: 이것저것
            "near": 1 if near >= 25 and food >= 45 and seoul >= 40 else 2 if food >= 50 else 3,
            "posts": [{"q": q, "r": r, "key": k, "t": html.unescape(posts[k]["title"])[:70], "d": posts[k].get("posted")} for r, q, k in top],
        })
    rows.sort(key=lambda r: (r["near"], -r["tops"], -(r["visitors"] or 0)))
    mostly = lambda g, lim: sum(1 for r in rows if g in r["groups"] and r["cafe"] >= lim)
    out = {"generatedAt": anatomy.now_iso(), "blogs": rows,
           "topics": {g: {**shares(t), "n": len(t), "blogs": sum(1 for r in rows if g in r["groups"]) or 1} for g, t in pools.items()},
           "halfCafe": {"메이트": mostly("메이트", 50), "1~3위": mostly("1~3위", 50)}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    note_week(rows)
    print(f"블로그 {len(rows)}곳 · 방문자를 아는 곳 {sum(r['visitors'] is not None for r in rows)} · 같은 결 {sum(r['near'] == 1 for r in rows)}")
    print(json.dumps(out["topics"], ensure_ascii=False), out["halfCafe"])


if __name__ == "__main__":
    main()
