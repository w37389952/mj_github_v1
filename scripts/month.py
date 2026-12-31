"""한 달 동안 갈 곳을 주마다 나눠 짠다 (2026-12-26, 매주 월요일에 돌고 25일이 지나면 다음 달 것을 새로 짠다, 무료).

MJ: "내년 1월 글 주제 정해서 어디 갈지 미리 정해 놓고 활동하고 싶은데. 주기적으로 날 정해서 볼 수 있나?"

  - 동네는 plan.py와 spots.py가 고른 것에서, 많이 찾고 작은 블로그도 위에 뜨는 순으로 필요한 만큼 자른다.
  - 한 검색어에는 내 글이 한 편만 뜬다. 지금 떠 있는 글이 내려갈 무렵(올린 날 + 26일)보다 이른 주에는 그 동네를 넣지 않는다.
  - 가까운 동네끼리 한 주에 묶는다. 외진 동네부터 짝을 지어야 끝에 멀리 떨어진 곳만 남지 않는다.

2027년 1월 것은 손으로 골랐다. 같은 달 계획이 이미 있으면 가게는 그대로 두고, 남은 주의 리뷰 수만 월요일마다 새로 센다.
spots.py 다음에 돌린다. 결과: analysis/plan/month.json (분석 탭과 글쓰기 탭이 읽는다)
"""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placeinfo  # noqa: E402
from spots import km, load, my_posts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
OUT = Path((os.environ.get("MONTH_OUT") or "").strip() or ROOT / "analysis" / "plan" / "month.json")
PER_WEEK = 4
LIVES = 26                                           # 통합검색에 떠 있는 날수
PLAIN = re.compile(r"아메리카노|에스프레소|콜드브루|^음료$|^(따뜻한|차가운|아이스|핫|ice|hot)?\s*(카페 ?라떼|라떼|드립 ?커피|필터 ?커피|카푸치노|플랫 ?화이트|바닐라 ?라떼)$|세트|선물|쿠폰|추가|단체|대관", re.I)
COPY = ("id", "name", "area", "q", "address", "when", "src", "fresh", "reviews", "blogs", "insta", "hours", "off", "station", "lat", "lon")
md = lambda d: f"{d.month}월 {d.day}일"


def josa(word, a, b):
    """받침이 있으면 a, 없으면 b."""
    last = ord(word[-1]) - 0xAC00 if word else -1
    return a if 0 <= last <= 11171 and last % 28 else b


def kind(s):
    c = s.get("category") or ""
    if s["q"].endswith("브런치") or "브런치" in c:
        return "브런치"
    if "베이커리" in c or "제과" in c:
        return "베이커리"
    return "디저트" if s["q"].endswith("디저트") else "카페"


def pitch(s):
    """확인한 것만 적는다: 메뉴 이름과 여닫는 시간."""
    out = []
    names = [re.sub(r"\s*[(（\[].*$", "", m["name"]).strip() for m in s.get("menus") or []]
    names = list(dict.fromkeys(n for n in names if 2 <= len(n) <= 16 and re.search("[가-힣]", n) and not PLAIN.search(n)))[:2]
    if names:
        out.append("메뉴에 " + ", ".join(f"‘{n}’" for n in names) + josa(names[-1], "이", "가") + " 있어요.")
    if m := re.match(r"(\d\d):\d\d~(\d\d):(\d\d)$", s.get("hours") or ""):
        a, b = int(m[1]), int(m[2])
        half = " 반" if m[3] == "30" else ""
        if b < 6 or b >= 24:
            out.append(f"새벽 {b % 24}시{half}까지 열어요." if b % 24 else "밤 12시까지 열어요.")
        elif b >= 22:
            out.append(f"밤 {b - 12}시{half}까지 열어요.")
        elif a <= 8:
            out.append(f"아침 {a}시{' 반' if s['hours'][3:5] == '30' else ''}에 문을 열어요.")
    return " ".join(out)


def recount(old, now):
    """아직 안 지난 주의 가게만 리뷰 수를 다시 센다. 못 읽은 가게는 전에 센 수를 둔다."""
    left = [s for w in old.get("weeks") or [] if w["to"] >= now.date().isoformat() for s in w["spots"]]
    done = 0
    for s in left:
        try:
            info = placeinfo.by_id(s["id"])
        except Exception:
            info = None
        if info and info["reviews"] is not None:
            s["reviews"], s["blogs"] = info["reviews"], info["blogs"] or 0
            done += 1
    if done:
        old["countedAt"] = now.isoformat(timespec="seconds")
        OUT.write_text(json.dumps(old, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"리뷰 수 다시 셈 {done}/{len(left)}")


def main():
    now = datetime.now(KST)
    today = date.fromisoformat((os.environ.get("MONTH_TODAY") or "").strip() or now.date().isoformat())
    plan, spots, old = (load(f"analysis/plan/{f}.json", {}) for f in ("latest", "spots", "month"))
    month = (os.environ.get("MONTH") or "").strip() or plan.get("month")
    if not month or not spots.get("spots") or old.get("month") == month:
        print("이미 짜 둔 달이거나 자료가 없어 그대로 둔다", month)
        if old.get("month") == month:
            recount(old, now)
        return
    first = date.fromisoformat(month + "-01")
    after = (first + timedelta(days=32)).replace(day=1)
    start = first - timedelta(days=first.weekday())
    mondays = [start + timedelta(days=7 * i) for i in range(6)]
    mondays = [d for d in mondays if d + timedelta(days=6) < after and d + timedelta(days=6) >= today]
    keep = [w for w in old.get("weeks") or [] if w["to"] >= today.isoformat() and w["from"] < start.isoformat()]

    # 이 검색어에 떠 있는(또는 곧 쓸) 내 글이 내려가는 날
    until = {}
    for p in my_posts():
        for q in p.get("keywords") or []:
            until[q] = max(until.get(q, date.min), date.fromisoformat(p["date"]) + timedelta(days=LIVES))
    for w in keep:
        for s in w["spots"]:
            until[s["q"]] = max(until.get(s["q"], date.min), date.fromisoformat(w["from"]) + timedelta(days=LIVES))

    used = {s["id"] for w in old.get("weeks") or [] for s in w["spots"]}
    areas = []
    for a in spots["areas"]:
        # '망원 카페'와 '망원동 카페'처럼 같은 동네를 부르는 두 꼴은 한 자리로 본다
        name, tail = a["area"], a["q"][len(a["area"]):]
        same = [name + tail, name + "동" + tail] + ([name[:-1] + tail] if name.endswith("동") else [])
        mine = [s for s in spots["spots"] if s["area"] == name and s["id"] not in used and s.get("lat")]
        mine.sort(key=lambda s: bool(re.search(r"\S점$", s["name"])))      # 지점보다 한 곳뿐인 가게를 먼저
        if mine:
            areas.append({**a, "spot": mine[0], "at": (mine[0]["lat"], mine[0]["lon"]),
                          "until": max(until.get(q, date.min) for q in same), "score": a["monthly"] * a["small"] / max(1, a["known"])})
    areas = [a for a in areas if a["until"] <= mondays[-1] + timedelta(days=6)]
    areas.sort(key=lambda a: -a["score"])
    left = areas[:PER_WEEK * len(mondays)]
    if len(left) < PER_WEEK * 2:
        print("고를 동네가 모자라 그대로 둔다", len(left))
        return

    weeks = []
    for i, d in enumerate(mondays):
        end = d + timedelta(days=6)
        ok = [a for a in left if a["until"] <= end]
        if not ok:
            continue
        lonely = lambda a: sum(sorted(km(*a["at"], *b["at"]) for b in left if b is not a)[:3])
        seed = max(ok, key=lonely)
        # 뒤로 미룰 수 없게 남은 주보다 많이 밀리지 않도록, 가까운 순으로 한 주치를 채운다
        got = sorted(ok, key=lambda a: km(*seed["at"], *a["at"]))[:PER_WEEK]
        left = [a for a in left if a not in got]
        got.sort(key=lambda a: -a["monthly"])
        wide = max(km(*a["at"], *b["at"]) for a in got for b in got)
        renew = sorted((a for a in got if d <= a["until"] <= end), key=lambda a: a["until"])
        why = (f"{renew[0]['area']}에 쓴 글이 {md(renew[0]['until'])}쯤 검색 화면에서 빠져요. 이때 새 글을 올리면 그 검색어로 오는 방문자가 끊기지 않아요." if renew
               else f"서로 {max(1, round(wide))}km 안에 있어 하루에 두 곳씩 다니기 좋아요." if wide <= 6 else "가까운 동네끼리 묶었어요.")
        weeks.append({"from": d.isoformat(), "to": end.isoformat(), "name": ", ".join(a["area"] for a in got), "why": why, "spots": [
            {**{k: a["spot"].get(k) for k in COPY}, "type": kind(a["spot"]), "monthly": a["monthly"], "small": a["small"], "known": a["known"],
             "blogAt": a["blogAt"], "pitch": pitch(a["spot"]), "why": "", "menus": (a["spot"].get("menus") or [])[:6]} for a in got]})
    OUT.write_text(json.dumps({"month": month, "generatedAt": now.isoformat(timespec="seconds"), "weeks": keep + weeks}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for w in weeks:
        print(w["from"], w["name"], "|", w["why"])
        for s in w["spots"]:
            print("   ", s["name"], "|", s["q"], s["monthly"], f"{s['small']}/{s['known']}", "|", s["type"], "|", s["pitch"])


if __name__ == "__main__":
    main()
