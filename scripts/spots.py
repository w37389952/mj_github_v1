"""다음 글로 갈 곳 고르기 (2026-12-26, 매주 월요일, 무료).

MJ: "합정의 흑해·소요를 가야 한다고 하는데 왜 이 곳을 정한 건데? 이것도 나중에 분석 탭에서 추천해 주는 거야?"

고르는 차례
  1. 동네   plan.py가 잰 '동네 + 카페' 중에서, 통합검색 위쪽 자리의 절반 가까이를 작은 블로그가 차지한 곳.
  2. 가게   그 동네에 최근 새로 든 카페·빵집(신규 오픈 인허가, 지도 신상, 신상 블로그 글). 체인과 이미 쓴 곳은 뺀다.
  3. 확인   네이버에 등록된 가게 정보를 열어, 지금 영업하는 곳인지와 후기 수, 여는 시간, 메뉴를 적는다.
  4. 차례   새로 연 곳 가운데 네이버에 블로그 글이 적은 곳부터. 가게 이름으로 찾는 사람에게 내 글이 보일 자리가 넓다.

plan.py 다음에 돌린다. 결과: analysis/plan/spots.json (분석 탭과 글쓰기 탭이 읽는다)
"""

import json
import math
import os
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chains  # noqa: E402
import collect  # noqa: E402
import placeinfo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "plan" / "spots.json"
KST = timezone(timedelta(hours=9))
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
PER_AREA = int(_env("SPOTS_PER_AREA", "9"))          # 동네마다 열어 볼 가게 수
KEEP = int(_env("SPOTS_KEEP", "5"))                  # 동네마다 남길 가게 수
MINUTES = float(_env("SPOTS_MINUTES", "9"))
DAYS = 90
MANY = 150                                           # 블로그 글이 이보다 많으면 이미 늦은 곳
CAFE = re.compile(r"카페|커피|디저트|베이커리|제과|찻집|다방|떡|아이스크림|젤라|브런치|도넛|케이크|와플|티하우스|티룸|초콜릿|샌드위치|차$")
NOT_CAFE = re.compile(r"팝업|떡집|떡볶이|포장마차|키즈|만화|스터디|보드|멀티방|룸카페|무인|PC|피시|애견카페|고양이카페|라떼아트|학원|방탈출|홀덤|사주|타로")
BIG = re.compile(r"백화점|아울렛|마트|구내식당|호텔")
# 사람들이 부르는 이름과 좌표표의 이름이 다른 동네
NEAR = {"홍대": "홍대입구역", "건대": "건대입구역", "을지로": "을지로3가역", "서촌": "경복궁역", "북촌": "안국역", "해방촌": "용산동2가",
        "송리단길": "석촌역", "용리단길": "신용산역", "경리단길": "이태원동", "샤로수길": "서울대입구역", "성신여대": "성신여대입구역",
        "종로": "종각역", "성수동": "성수역", "성수": "성수역", "강남": "강남역", "용산": "신용산역", "대학로": "혜화역", "서래마을": "반포4동",
        "가로수길": "가로수길역", "압구정로데오": "압구정로데오역", "석촌호수": "잠실역", "숙대입구": "숙대입구역"}
FAR = defaultdict(lambda: .8, {"마곡": 1.3, "여의도": 1.2, "성수": 1.0, "연희동": .9, "송리단길": .95, "망원": .9})


def load(path, default):
    try:
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    except Exception:
        return default


one = lambda v: str((v[0] if isinstance(v, list) and v else v) or "").strip()
flat = lambda s: re.sub(r"[^0-9a-z가-힣]", "", str(s or "").lower())
bare = lambda s: re.sub(r"\s+", " ", re.sub(r"[(（][^)）]*[)）]?", " ", str(s or ""))).strip()


def km(a, b, c, d):
    return 111.2 * math.hypot(a - c, (b - d) * math.cos(math.radians(37.55)))


def centre(area, table):
    for name in (NEAR.get(area), area, area + "역", area + "동"):
        if name and name in table:
            return table[name]
    return None


def areas():
    """갈 만한 동네: [{area, q, monthly, small, known, blogAt, lat, lon}] 많이 찾는 순."""
    places = load("data/places.json", {})
    table = {**(places.get("areas") or {}), **(places.get("stations") or {})}
    out, used = [], set()
    for r in sorted((load("analysis/plan/latest.json", {}).get("queries") or []), key=lambda r: -r["monthly"]):
        if r["type"] not in ("동네 카페", "동네 브런치", "동네 디저트", "동네 베이커리") or not r.get("known") or r["known"] < 2:
            continue
        area = r["q"].rsplit(" ", 1)[0]
        at = centre(area, table)
        if r["small"] / r["known"] < .4 or r["monthly"] < 1500 or not at or area in used:
            continue
        if any(km(*at, o["lat"], o["lon"]) < .12 for o in out):      # '연남'과 '연남동'처럼 같은 자리
            continue
        used.add(area)
        out.append({"area": area, "q": r["q"], "monthly": r["monthly"], "small": r["small"], "known": r["known"],
                    "blogAt": r.get("blogAt"), "lat": at[0], "lon": at[1]})
    return out


def licence(s):
    """허가에는 업종이 '기타'나 '경양식'으로 적힌 카페도 있다(합정 소요). 지도에서 카페로 확인된 곳과
    이름과 자리가 같은 허가가 있으면 출처에 인허가를 더하고, 날짜를 허가 날짜로 앞당긴다."""
    if "인허가" in s["src"] or not s.get("lat"):
        return False
    if not licence.rows:
        for p in load("data/latest.json", {}).get("places") or []:
            if p.get("lat") and p.get("licenseDate"):
                licence.rows[short((p.get("naver") or {}).get("naverName") or p["name"])].append(p)
    for p in licence.rows.get(short(s["name"]), []):
        if km(p["lat"], p["lon"], s["lat"], s["lon"]) < .35:
            s["src"].insert(0, "인허가")
            s["when"] = min(filter(None, [s["when"], p["licenseDate"]]))
            return True
    return False


licence.rows = defaultdict(list)


def short(name):
    """지점 이름을 뗀 납작한 이름. 같은 가게인지 견줄 때 쓴다."""
    name = bare(name)
    return flat(re.sub(r"(본점|[가-힣A-Za-z0-9]{1,8}점)$", "", name)) or flat(name)


def pool(today):
    """최근 새로 든 카페·빵집. 이름이 같고 가까우면 한 곳으로 모은다."""
    since = (today - timedelta(days=DAYS)).isoformat()
    shops, known = {}, chains.brands()

    def put(name, src, when, lat, lon, address="", kind="", pid="", feature="", posts=0):
        name = bare(name)
        if not name or not lat or collect.is_excluded(name) or chains.is_chain(name, known) or NOT_CAFE.search(name + " " + kind) or BIG.search(name):
            return
        key = short(name)
        for s in shops.get(key, []):
            if km(lat, lon, s["lat"], s["lon"]) < .35:
                break
        else:
            s = {"name": name, "src": [], "lat": lat, "lon": lon, "address": "", "id": "", "when": "", "feature": "", "posts": 0}
            shops.setdefault(key, []).append(s)
        if src not in s["src"]:
            s["src"].append(src)
        s["address"] = s["address"] or address
        s["id"] = s["id"] or pid
        s["feature"] = s["feature"] or feature
        s["posts"] = max(s["posts"], posts)
        if when and (not s["when"] or when < s["when"]):
            s["when"] = when

    for p in load("data/latest.json", {}).get("places") or []:
        kind = f'{p.get("bizType") or ""} {(p.get("naver") or {}).get("category") or ""}'
        if (CAFE.search(kind) or p.get("category") == "제과점영업") and p.get("category") != "즉석판매제조가공업" and p.get("licenseDate", "") >= since:
            put((p.get("naver") or {}).get("naverName") or p["name"], "인허가", p["licenseDate"], p.get("lat"), p.get("lon"), p["address"], kind)
    for p in load("data/naver-new.json", {}).get("places") or []:
        if CAFE.search(p["category"]) and p["firstSeen"] >= since:
            put(p["name"], "지도", p["firstSeen"], p["lat"], p["lng"], "", p["category"], str(p["id"]))
    for p in load("data/kakao-new.json", {}).get("places") or []:
        if (CAFE.search(p["category"]) or "카페" in p["group"]) and p["firstSeen"] >= since:
            put(p["name"], "지도", p["firstSeen"], float(p["y"]), float(p["x"]), p["road"], p["category"])
    for group in shops.values():
        for s in group:
            licence(s)
    cards = defaultdict(list)
    for c in load("analysis/shops/cards.json", {}).get("shops") or []:
        cards[flat(re.sub(r"(본점|[가-힣A-Za-z0-9]{1,8}점)$", "", bare(one(c.get("name")))))].append(c)
    for key, group in shops.items():
        for c in cards.get(key, []):
            for s in group:
                s["posts"] = max(s["posts"], int(c.get("n") or 0))
                s["feature"] = s["feature"] or one(c.get("feature"))
                if "블로그" not in s["src"]:
                    s["src"].append("블로그")
    branches = Counter()
    for group in shops.values():
        for s in group:
            if re.search(r"\s\S+점$", s["name"]):
                branches[s["name"].split()[0]] += 1
    return [s for g in shops.values() for s in g if branches[s["name"].split()[0]] < 3]


def my_posts():
    """내가 쓴 글: 지금 순위를 재는 24편과 그 전에 쓴 글(past). 이미 쓴 가게와 아직 떠 있는 검색어를 여기서 안다."""
    out = {}
    for f in ("ranks", "ranks-by-query"):            # 앞의 것은 12월 25일에 멈춘 예전 파일
        d = load(f"data/{f}.json", {})
        out.update({**(d.get("posts") or {}), **(d.get("past") or {})})
    return list(out.values())


def main():
    now = datetime.now(KST)
    today = now.date()
    mine = [flat(p.get("title")) for p in my_posts()]
    towns = {re.sub(r"(동|역)$", "", n) for n in load("data/places.json", {}).get("areas") or {}} | set(NEAR) | {"서울"}

    def written(name):
        """이미 쓴 가게인가. 'ddd 용산'처럼 뒤에 붙은 동네는 떼고 본다."""
        words = name.split()
        while len(words) > 1 and re.sub(r"(점|동|역)$", "", words[-1]) in towns:
            words.pop()
        core = flat("".join(words))
        return len(core) >= 2 and any(core in t for t in mine)

    places = areas()
    near = defaultdict(list)
    for s in pool(today):
        if written(s["name"]):
            continue
        best = min(((km(s["lat"], s["lon"], a["lat"], a["lon"]) / FAR[a["area"]], a) for a in places), key=lambda x: x[0], default=None)
        if best and best[0] <= 1:
            s["km"] = round(best[0] * FAR[best[1]["area"]], 2)
            near[best[1]["area"]].append(s)
    todo = []
    for a in places:
        group = near[a["area"]]
        # 이름이 여러 곳에서 겹쳐 잡힌 새 가게부터. 첫날(10/18)에 한꺼번에 들어온 지도 자료는 뒤로 민다.
        group.sort(key=lambda s: (-(len(s["src"]) + (1 if s["id"] else 0) + (1 if 1 <= s["posts"] <= 8 else 0) - (1 if s["when"] <= "2026-10-18" else 0)), s["km"]))
        todo += [(a, s) for s in group[:PER_AREA]]
    print(f"동네 {len(places)}곳 · 새 카페·빵집 {sum(map(len, near.values()))}곳 · 열어 볼 곳 {len(todo)}곳", flush=True)

    stop, until = [], time.time() + MINUTES * 60
    memo_path = os.environ.get("SPOTS_MEMO", "")      # 시험하다 막혔을 때 이어서 하려고 본 것을 적어 두는 파일
    memo = json.loads(Path(memo_path).read_text(encoding="utf-8")) if memo_path and Path(memo_path).exists() else {}

    def look(job):
        a, s = job
        k = f'{a["area"]}|{s["name"]}|{s["address"]}'
        if k in memo:
            return a, s, memo[k]
        if stop or time.time() > until:
            return None
        try:
            info = placeinfo.by_name(f'{a["area"]} {s["name"]}', s["address"], s["name"])
            if not info and s["id"]:
                info = placeinfo.by_id(s["id"])
        except placeinfo.Blocked as e:
            stop.append(e)
            return None
        memo[k] = info
        time.sleep(1.2)
        return a, s, info

    checked, kept, seen = 0, defaultdict(list), set()
    with ThreadPoolExecutor(2) as ex:
        for got in ex.map(look, todo):
            if not got:
                continue
            checked += 1
            a, s, info = got
            if not info or info["id"] in seen or written(info["name"]) or not CAFE.search(info["category"]) or NOT_CAFE.search(info["category"]) or (info["blogs"] or 0) > MANY:
                continue
            if not info["fresh"] and "인허가" not in s["src"] and s["when"] <= "2026-10-18":
                continue                              # 전부터 있던 가게가 지도 첫날에 딸려 온 것
            seen.add(info["id"])
            kept[a["area"]].append({
                "id": info["id"], "name": info["name"], "area": a["area"], "q": a["q"], "address": info["address"], "category": info["category"],
                "when": s["when"], "src": s["src"], "fresh": info["fresh"], "reviews": info["reviews"], "blogs": info["blogs"],
                "insta": info["insta"], "hours": info["hours"], "off": info["off"], "station": info["station"], "road": info["road"][:120],
                "has": [h for h in info["has"] if h in ("예약", "단체 이용 가능", "반려동물 동반", "주차", "콘센트")],
                "menus": info["menus"][:8], "feature": s["feature"][:60], "say": info["say"][:200], "km": s["km"],
                "lat": round(s["lat"], 6), "lon": round(s["lon"], 6)})
    if memo_path:
        Path(memo_path).write_text(json.dumps(memo, ensure_ascii=False), encoding="utf-8")
    spots = []
    for a in places:
        # 다녀온 사람이 있고 메뉴가 올라온 곳 → 지점이 아닌 곳 → 네이버가 '새로오픈'이라고 적은 곳 → 블로그 글이 적은 곳
        rows = sorted(kept[a["area"]], key=lambda r: (not ((r["reviews"] or 0) >= 5 and r["menus"]), bool(re.search(r"\S점$", r["name"])),
                                                      not r["fresh"], r["blogs"] or 0, -(r["reviews"] or 0)))
        spots += rows[:KEEP]
    print(f"{checked}곳을 열어 {sum(map(len, kept.values()))}곳이 맞음 · {len(spots)}곳을 남김" + (f" · 네이버가 막아 멈춤({stop[0]})" if stop else ""), flush=True)
    if len(spots) < 10:
        print("너무 적어 지난 결과를 그대로 둔다")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generatedAt": now.isoformat(timespec="seconds"), "checked": checked,
                               "areas": [{k: a[k] for k in ("area", "q", "monthly", "small", "known", "blogAt")} for a in places],
                               "spots": spots}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
