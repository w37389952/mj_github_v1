"""새 가게의 인스타 계정 찾기 (2026-12-26, 밤마다, 무료).

MJ: "***santo처럼 앞에 어떤 글자가 올지 예상하지 못하는 저런 계정을 찾아줄 수 있냐는 거지."

이름으로 아이디를 짐작하지 않는다. 네이버에 등록된 가게 정보에 가게가 직접 적어 둔 계정을 그대로 가져온다.
(2026-12-26에 새 가게 58곳을 열어 보니 46곳에 계정이 적혀 있었고, 그중 레이더가 알던 것은 4곳뿐이었다.)
네이버에 아직 등록하지 않은 가게는 이 방법으로 못 찾는다. 그런 곳은 인스타 탭의 검색(soft open 등)이 맡는다.

  1. 지도 신상(네이버): 가게 번호를 알아서 바로 연다. 막히면 2번처럼 찾는다.
  2. 인허가·간판 교체: '동네 + 이름'으로 검색해, 도로명 주소가 같을 때만 믿는다.

새것부터 차례로 열고, 계정이 없던 곳은 열흘 뒤에 다시 본다(문 열고 나서 계정을 적는 곳이 있다).
결과: data/insta-accounts.json {"found": {가게 id: 아이디}, "none": {가게 id: 본 날}}
"""

import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placeinfo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "insta-accounts.json"
MAX = int((os.environ.get("INSTA_MAX") or "").strip() or 160)
MINUTES = float((os.environ.get("INSTA_MINUTES") or "").strip() or 6)
AGAIN = 10                               # 못 찾은 곳을 다시 볼 때까지(일)
KST = timezone(timedelta(hours=9))
DONG = re.compile(r"\(([가-힣]+[0-9]*[동가로])\b")


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def flat(s):
    return re.sub(r"[^0-9a-z가-힣]", "", str(s or "").lower())


def shops():
    """[(날짜, id, 이름, 주소, 네이버 번호)] 새것부터. 이미 계정을 아는 곳은 뺀다."""
    out = []
    for p in load(ROOT / "data" / "naver-new.json", {}).get("places") or []:
        out.append((p.get("firstSeen") or "", f'n{p["id"]}', p["name"], p.get("area") or "", str(p["id"])))
    for f in ("latest", "changed"):
        for p in load(ROOT / "data" / f"{f}.json", {}).get("places") or []:
            info = p.get("naver") or {}
            if placeinfo.account(info.get("link")):
                continue
            # 네이버에서 이름이 확인된 곳을 먼저 본다. 아직 지도에 없는 곳은 열어 봐도 거의 안 나온다.
            seen = (p.get("firstSeen") or p.get("licenseDate") or "")[:10]
            out.append((seen if info.get("naverName") else "", str(p["id"]), info.get("naverName") or p["name"], p.get("address") or "", ""))
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def main():
    today = datetime.now(KST).date()
    old = load(OUT, {})
    found, none = dict(old.get("found") or {}), dict(old.get("none") or {})
    rows = shops()
    alive = {r[1] for r in rows}
    found = {k: v for k, v in found.items() if k in alive}
    none = {k: v for k, v in none.items() if k in alive}
    wait = (today - timedelta(days=AGAIN)).isoformat()
    todo = [r for r in rows if r[1] not in found and none.get(r[1], "") < wait and r[0]][:MAX]

    stop = []
    until = time.time() + MINUTES * 60

    def look(row):
        _, key, name, address, pid = row
        if stop or time.time() > until:
            return None
        try:
            info = placeinfo.by_id(pid) if pid else None
            if not info:                     # 번호로 못 열면 '동네 + 이름'으로 찾는다
                dong = DONG.search(address) or re.search(r"([가-힣]+[0-9]*[동가로])$", address)
                plain = re.sub(r"[(（].*", "", name).strip()
                info = placeinfo.by_name(f'{dong.group(1) if dong else ""} {plain}'.strip(), address, plain)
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
                                   "found": found, "none": none}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")

    n = hit = 0
    with ThreadPoolExecutor(2) as pool:
        for got in pool.map(look, todo):
            if not got:
                continue
            n += 1
            key, account = got
            if account:
                hit += 1
                found[key] = account
                none.pop(key, None)
            else:
                none[key] = today.isoformat()
            if n % 200 == 0:
                print(f"  {n}곳, 계정 {hit}개", flush=True)
                save()
    if n:
        save()
    left = sum(1 for r in rows if r[0] and r[1] not in found and none.get(r[1], "") < wait)
    print(f"{len(rows)}곳 중 {n}곳을 열어 계정 {hit}개를 찾음 · 모두 {len(found)}개 · 아직 안 본 곳 {left}곳"
          + (f" · 네이버가 막아 멈춤({stop[0]})" if stop else ""))

if __name__ == "__main__":
    main()
