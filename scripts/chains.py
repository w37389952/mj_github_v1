"""지점이 여러 곳인 브랜드 이름 모으기 (2026-12-27, 밤마다, 무료).

MJ: "탐앤탐스, 텐퍼센트, 공차 등등 브랜드 체인점은 모든 탭에서 빼 줘", "지도탭뿐 아니라 모든 공용으로"

화면은 탭마다 따로 세어서, 지도 신상에서 걸러진 시먼당의 지점이 신규 오픈에는 그대로 남아 있었다.
그래서 신규 오픈, 간판 교체, 지도 자료를 한데 모아 센다. 한 번 브랜드로 확인된 이름은 계속 기억한다
(90일이 지나 목록에서 빠져도 다음 지점이 다시 새지 않게).

  - 브랜드 이름 = 상호에서 마지막 'OO점'을 뗀 것. 자리가 다른 지점이 세 곳 이상이면 브랜드로 본다.
    '왓어브레드 갤럭시 로봇파크점'처럼 가운데 말이 낀 지점도 센다. 이때는 '왓어브레드 성수점' 꼴이 두 곳은 있어야 한다.
  - 지점이 둘뿐인 곳은 작은 가게의 2호점일 때가 많아 남긴다.

결과: data/chains.json {"brands": {납작한 이름: {"name": 보이는 이름, "n": 지점 수, "since": 처음 확인한 날}}}
화면(index.html isChainBranch), 동네별 새 가게(spots.py), 인스타 계정 찾기(find_insta.py)가 읽는다.
"""

import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "chains.json"
KST = timezone(timedelta(hours=9))
MIN = 3
# 브랜드가 아닌 첫말. '카페 성수점', '혼술바 홍대점'이 한 브랜드로 묶이면 안 된다(index.html CHAIN_NOT_BRAND와 같게).
NOT_BRAND = {"혼술바", "이자카야", "카페", "커피", "서울", "더", "the", "주식회사", "유한회사", "농업회사법인", "사단법인", "재단법인",
             "무인카페", "북카페", "디저트카페", "브런치카페", "키즈카페", "스터디카페", "베이커리", "베이커리카페", "빵집", "와인바", "술집",
             "식당", "구내식당", "푸드코트", "팝업", "팝업스토어"}


def flat(s):
    return re.sub(r"[^0-9a-z가-힣]", "", str(s or "").lower())


def words_of(name):
    """괄호 안은 뗀다. 다만 '땅땅치킨(봉천점)'처럼 지점 이름이 들어 있으면 이어 붙인다."""
    s = re.sub(r"[(（\[]([^)）\]]*점)\s*[)）\]]", r" \1 ", str(name or ""))
    return re.sub(r"\s*[(（\[].*?[)）\]]", " ", s).split()


def split(name):
    """'프레퍼스 다이어트 푸드 문래점(본사)' → (['프레퍼스', '다이어트', '푸드'], '문래점'). 지점 이름이 없으면 None."""
    words = words_of(name)
    while len(words) > 2 and not re.search("[가-힣]", words[-1]):      # '노모어피자 영등포역점 NO MORE PIZZA'
        words.pop()
    if len(words) < 2 or not re.search(r"[가-힣A-Za-z0-9]점$", words[-1]):
        return None
    return words[:-1], words[-1]


def spot(branch):
    """'까치산역점'과 '까치산점', '건대점'과 '건대직영점'은 한 자리로 센다."""
    return re.sub(r"(역|직영|본|\d+호)*점$", "", flat(branch)) or flat(branch)


def brands():
    try:
        return set(json.loads(OUT.read_text(encoding="utf-8"))["brands"])
    except Exception:
        return set()


def is_chain(name, known):
    """known(brands()가 준 이름들)에 든 브랜드의 지점인가. index.html isChainBranch와 같은 셈이다.
    '점'으로 안 끝나면('파이널나인 압구정', '아담만두') 브랜드 이름이 네 글자 이상일 때만 믿는다."""
    words = words_of(name)
    whole = flat("".join(words))
    branch, head = whole.endswith("점"), ""
    for w in words[:-1] if branch else words:
        head += flat(w)
        if head in known and (branch or len(head) >= 4):
            return True
    # 붙여 쓴 '이지화이트브레드이수점'
    return branch and len(words) == 1 and any(len(b) >= 4 and whole.startswith(b) and len(whole) > len(b) + 1 for b in known)


def main():
    old = {}
    try:
        old = json.loads(OUT.read_text(encoding="utf-8"))["brands"]
    except Exception:
        pass
    places, loose, show = defaultdict(set), defaultdict(set), {}
    for f in ("latest", "changed", "naver-new", "kakao-new"):
        try:
            rows = json.loads((ROOT / "data" / f"{f}.json").read_text(encoding="utf-8")).get("places") or []
        except Exception:
            rows = []
        for p in rows:
            got = split(p.get("name"))
            if not got:
                continue
            for i in range(1, len(got[0]) + 1):
                key = flat("".join(got[0][:i]))
                if len(key) >= 2 and key not in NOT_BRAND:
                    (places if i == len(got[0]) else loose)[key].add(spot(got[1]))
                    show[key] = " ".join(got[0][:i])
    for k, v in loose.items():
        if len(k) >= 3 and len(places.get(k, ())) >= 2:
            places[k] |= v
    today = datetime.now(KST).date().isoformat()
    now = {k: {"name": show[k], "n": len(v), "since": today} for k, v in places.items() if len(v) >= MIN}
    out = dict(old)
    for k, v in now.items():
        out[k] = {**v, "n": max(v["n"], (old.get(k) or {}).get("n", 0)), "since": (old.get(k) or {}).get("since", today)}
    OUT.write_text(json.dumps({"generatedAt": datetime.now(KST).isoformat(timespec="seconds"),
                               "note": "여러 탭을 합쳐 지점이 세 곳 이상인 브랜드. scripts/chains.py",
                               "brands": dict(sorted(out.items(), key=lambda x: (-x[1]["n"], x[0])))},
                              ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    fresh = [v["name"] for k, v in now.items() if k not in old]
    print(f"브랜드 {len(out)}개 · 새로 확인 {len(fresh)}개" + (": " + ", ".join(fresh[:12]) if old and fresh else ""))


if __name__ == "__main__":
    main()
