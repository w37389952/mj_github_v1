"""새 가게의 인스타 계정 찾기 (2026-12-26, 밤마다, 무료).

MJ: "***santo처럼 앞에 어떤 글자가 올지 예상하지 못하는 저런 계정을 찾아줄 수 있냐는 거지."

이름으로 아이디를 짐작하지 않는다. 네이버에 등록된 가게 정보에 가게가 직접 적어 둔 계정을 그대로 가져온다.
(2026-12-26에 새 가게 58곳을 열어 보니 46곳에 계정이 적혀 있었고, 그중 레이더가 알던 것은 4곳뿐이었다.)
네이버에 아직 등록하지 않은 가게는 이 방법으로 못 찾는다. 그런 곳은 인스타 탭의 검색(soft open 등)이 맡는다.

  1. 지도 신상(네이버): 가게 번호를 알아서 바로 연다. 막히면 2번처럼 찾는다.
  2. 카카오맵·신규 오픈·간판 교체: '동네 + 이름'으로 검색해, 도로명 주소와 이름이 다 맞을 때만 믿는다.
     (2026-12-27에 넓혔다. 지도 신상 앞쪽은 열에 여덟이 카카오맵에서만 온 곳이고, 간판 교체에는 계정이 하나도 없었다.)

새것부터 차례로 열고, 계정이 없던 곳은 나중에 다시 본다(문 열고 나서 계정을 적는 곳이 있다).
목록에 든 지 3주까지는 이레마다, 45일까지는 열흘마다, 그 뒤로는 한 달에 한 번 본다. 같은 가게가 여러 탭에 있으면 한 번만 찾아 같이 쓴다.
결과: data/insta-accounts.json {"found": {가게 id: 아이디}}   화면이 읽는다
      data/insta-looked.json   {"none": {가게 id: 본 날}}      계정이 없던 곳. 화면은 안 읽는다
"""

import json
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chains  # noqa: E402
import collect  # noqa: E402
import placeinfo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, LOOKED = ROOT / "data" / "insta-accounts.json", ROOT / "data" / "insta-looked.json"
MAX = int((os.environ.get("INSTA_MAX") or "").strip() or 900)
MINUTES = float((os.environ.get("INSTA_MINUTES") or "").strip() or 12)
REDO = bool((os.environ.get("INSTA_REDO") or "").strip())     # 이름으로 찾아 둔 계정을 처음부터 다시 대조한다
AGAIN = [(21, 7), (45, 10), (999, 30)]   # (목록에 든 지 며칠까지, 며칠 뒤에 다시 볼지)
KST = timezone(timedelta(hours=9))
DONG = re.compile(r"\(([가-힣]+[0-9]*[동가로])\b")


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def flat(s):
    return re.sub(r"[^0-9a-z가-힣]", "", str(s or "").lower())


def spot(name, address):
    """같은 가게인지 가리는 열쇠(이름, 도로 이름, 번호). 도로명 주소가 없으면 None."""
    road = placeinfo.ROAD.search(address or "")
    return (flat(re.sub(r"[(（].*", "", name or "")), *road.groups()) if road else None


def short(name):
    """검색에 넣을 이름. '(주)'와 괄호 속 영어 이름, 쉼표 뒤의 다른 상호는 뗀다."""
    s = re.sub(r"^\s*(?:[(（](?:주|유|재|사)[)）]|㈜|주식회사|유한회사)\s*", "", name or "")
    return re.split(r"[(（,]", s)[0].strip() or re.sub(r"[(（)）,]", " ", s).strip()


LINKED = {}                                  # 네이버 소개 링크로 이미 계정을 아는 곳


def shops():
    """[(날짜, id, 이름, 주소, 네이버 번호)] 새것부터. 이미 계정을 아는 곳은 뺀다."""
    out, both = [], defaultdict(list)
    plain = lambda s: re.sub(r"\s+", "", s or "").lower()
    for p in load(ROOT / "data" / "naver-new.json", {}).get("places") or []:
        out.append((p.get("firstSeen") or "", f'n{p["id"]}', p["name"], p.get("area") or "", str(p["id"])))
        both[plain(p["name"])].append((p["lat"], p["lng"]))
    for p in load(ROOT / "data" / "kakao-new.json", {}).get("places") or []:
        y, x = float(p["y"]), float(p["x"])
        if any(abs(y - a) < .0018 and abs(x - b) < .0023 for a, b in both[plain(p["name"])]):
            continue                         # 네이버에도 있으면 화면이 한 장으로 합친다(index.html mergeMapPlaces)
        dong = re.search(r"([가-힣]+[0-9]*[동가로])\s+\d", p.get("address") or "")
        out.append((p.get("firstSeen") or "", f'k{p["id"]}', p["name"],
                    (p.get("road") or p.get("address") or "") + (f" ({dong.group(1)})" if dong else ""), ""))
    for f, when in (("latest", "firstSeen"), ("changed", "modifiedDate")):
        for p in load(ROOT / "data" / f"{f}.json", {}).get("places") or []:
            info = p.get("naver") or {}
            if placeinfo.account(info.get("link")):
                LINKED[spot(p["name"], p.get("address"))] = placeinfo.account(info["link"])
                continue
            sign = info.get("naverName") or ""
            if placeinfo.close(p["name"], sign) is False:                # 같은 건물의 다른 가게일 수 있다. 원래 이름으로 찾는다
                sign = ""
            out.append(((p.get(when) or p.get("licenseDate") or "")[:10], str(p["id"]), sign or p["name"], p.get("address") or "", ""))
    out.sort(key=lambda r: r[0], reverse=True)
    known = chains.brands()                  # 체인점은 화면에 안 나오니 찾지 않는다
    return [r for r in out if not chains.is_chain(r[2], known) and not collect.is_excluded(r[2])]


def main():
    today = datetime.now(KST).date()
    old = load(OUT, {})
    found, none = dict(old.get("found") or {}), dict(load(LOOKED, old).get("none") or {})
    rows = shops()
    alive = {r[1] for r in rows}
    found = {k: v for k, v in found.items() if k in alive}
    none = {k: v for k, v in none.items() if k in alive}
    redo = {k for k in found if not k.startswith("n")} if REDO else set()
    known = {**LINKED, **{spot(r[2], r[3]): found[r[1]] for r in rows if r[1] in found and r[1] not in redo}}
    known.pop(None, None)
    same = {r[1]: known[spot(r[2], r[3])] for r in rows if (r[1] not in found or r[1] in redo) and spot(r[2], r[3]) in known}
    redo -= set(same)
    found.update(same)                       # 다른 탭에서 이미 찾은 같은 가게
    none = {k: v for k, v in none.items() if k not in same}
    day = lambda n: (today - timedelta(days=n)).isoformat()
    due = lambda r: r[1] in redo or r[0] and r[1] not in found and none.get(r[1], "") < day(next((n for age, n in AGAIN if r[0] >= day(age)), 30))
    twins = defaultdict(list)                # 여러 탭에 있는 같은 가게는 한 번만 묻고 함께 적는다
    for r in rows:
        if due(r):
            twins[spot(r[2], r[3]) or r[1]].append(r)
    group = {g[0][1]: [r[1] for r in g] for g in twins.values()}
    todo = sorted((g[0] for g in twins.values()), key=lambda r: redo.isdisjoint(group[r[1]]))[:MAX]

    stop = []
    until = time.time() + MINUTES * 60

    def look(row):
        _, key, name, address, pid = row
        if stop or time.time() > until:
            return None
        try:
            info = placeinfo.by_id(pid) if pid else None
            if not info:                     # 번호로 못 열면 '동네 + 이름'으로 찾는다
                dong = DONG.search(address) or re.search(r"([가-힣]+[0-9]*[동가로])$", address) or re.search(r"([가-힣]+[0-9]*[동가])\s+\d", address)
                info = placeinfo.by_name(f'{dong.group(1) if dong else ""} {short(name)}'.strip(), address, name) if short(name) else None
                if pid and info and info.get("id") != pid:      # 이름만 같은 다른 가게
                    info = None
        except placeinfo.Blocked as e:
            stop.append(e)
            return None
        time.sleep(1.1)
        return key, (info or {}).get("insta") or ""

    def save():
        OUT.write_text(json.dumps({"generatedAt": datetime.now(KST).isoformat(timespec="seconds"),
                                   "note": "네이버에 등록된 가게 정보에 적힌 인스타 계정. scripts/find_insta.py",
                                   "found": found}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        LOOKED.write_text(json.dumps({"none": none}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")

    n = hit = 0
    with ThreadPoolExecutor(2) as pool:
        for got in pool.map(look, todo):
            if not got:
                continue
            n += 1
            hit += bool(got[1])
            for key in group[got[0]]:
                if got[1]:
                    found[key] = got[1]
                    none.pop(key, None)
                else:
                    found.pop(key, None)
                    none[key] = today.isoformat()
                redo.discard(key)
            if n % 200 == 0:
                print(f"  {n}곳, 계정 {hit}개", flush=True)
                save()
    if n or same:
        save()
    left = sum(1 for r in rows if due(r))
    print(f"{len(rows)}곳 중 {n}곳을 열어 계정 {hit}개를 찾음 · 다른 탭에서 옮김 {len(same)}개 · 모두 {len(found)}개 · 아직 안 본 곳 {left}곳"
          + (f" · 네이버가 막아 멈춤({stop[0]})" if stop else ""))

if __name__ == "__main__":
    main()
