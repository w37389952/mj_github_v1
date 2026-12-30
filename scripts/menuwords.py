"""메뉴 이름만 친 검색은 주문하려는 것일까, 가게를 찾는 것일까 (2026-12-26, 매주 월요일, 무료).

MJ: "맛집을 붙인 수만 보이는 게 나을까? 과메기를 찾는 사람들은 따로 주문하고 싶어서 치는 거야 그럼?"

메뉴마다 두 가지 수를 나란히 둔다.
  eat   '과메기 맛집'처럼 먹으러 갈 곳을 찾은 수(한 달)
  word  '과메기'라고만 친 수(한 달)
그리고 메뉴 이름만 쳤을 때 네이버가 무엇을 먼저 보여 주는지 본다. 네이버는 사람들이 많이 누르는 칸을 위에 둔다.
  buy   쇼핑(가격비교, 플러스 스토어)이 먼저: 사려는 사람이 많다
  go    플레이스(가게 목록)가 먼저: 가려는 사람이 많다
  read  둘 다 없거나 한참 아래: 글이나 뉴스를 보려는 사람이 많다

plan.py 다음에 돌린다. 결과: analysis/plan/menu.json
"""

import json
import os
import random
import re
import sys
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placeinfo  # noqa: E402
import searchad  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "plan" / "menu.json"
KST = timezone(timedelta(hours=9))
N = int((os.environ.get("MENU_N") or "").strip() or 60)

SHOP = re.compile(r'data-slog-container="sh[ps]_|id="shp_gui_root"')
PLACE = re.compile(r'data-laim-exp-id="nmb_|data-nlog-area="nmb_')
BLOG = re.compile(r'data-block-id="review/prs_jsxon_review_ur')


def load(path, default):
    try:
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    except Exception:
        return default


def first_box(html):
    body = html[html.find('id="main_pack"'):]
    at = lambda rx: (m.start() if (m := rx.search(body)) else None)
    shop, place, blog = at(SHOP), at(PLACE), at(BLOG)
    if shop is None and place is None:
        return "read"
    if place is None or (shop is not None and shop < place):
        return "buy" if blog is None or shop < blog else "read"
    return "go"


def main():
    plan = load("analysis/plan/latest.json", {})
    hot = {x["menu"]: x for x in load("analysis/hotmenu/summary.json", {}).get("items") or []}
    rows = []
    for r in plan.get("queries") or []:
        if r["type"] == "메뉴" and r["q"].endswith(" 맛집"):
            rows.append({"menu": r["q"][:-3], "eat": r["monthly"], "next": r.get("next"), "small": r.get("small"), "known": r.get("known")})
    rows.sort(key=lambda r: -r["eat"])
    word = {k: ((v.get("ad") or {}).get("monthly")) for k, v in hot.items()}
    names = [r["menu"] for r in rows]
    if searchad.enabled():
        for i in range(0, len(names), 5):
            for k, v in searchad.stats(names[i:i + 5], pause=0.15).items():
                word[k] = v["monthly"]
    for r in rows:
        r["word"] = word.get(r["menu"])
    rows = [r for r in rows if r["word"]][:N]

    last = load("analysis/plan/menu.json", {})
    old = {r["menu"]: r.get("first") for r in last.get("menus") or []}
    # 지난 조사 값을 같이 남겨 화면이 무엇이 달라졌는지 보여 준다. 같은 날 다시 돌리면 그 전 조사를 그대로 둔다.
    today = datetime.now(KST).date().isoformat()
    was = last.get("was") if (last.get("generatedAt") or "")[:10] == today else (
        {"at": last["generatedAt"], "eat": {r["menu"]: r["eat"] for r in last["menus"]}} if last.get("menus") else None)
    blocked = False
    for r in rows:
        r["first"] = old.get(r["menu"])
        if blocked:
            continue
        try:
            html = placeinfo.fetch("https://search.naver.com/search.naver?query=" + urllib.parse.quote(r["menu"]))
        except placeinfo.Blocked as e:
            print("네이버가 막아 멈춤", e)
            blocked = True
            continue
        if html:
            r["first"] = first_box(html)
        time.sleep(random.uniform(.9, 1.5))
    print("메뉴", len(rows), {k: sum(r["first"] == k for r in rows) for k in ("buy", "go", "read", None)})
    OUT.write_text(json.dumps({"generatedAt": datetime.now(KST).isoformat(timespec="seconds"), "was": was, "menus": rows},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
