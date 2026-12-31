"""서울 열린데이터광장에서 신규·변경된 음식점 인허가 건을 수집한다.

데이터 소스 (2026-08-07 실제 호출로 검증됨):
  LOCALDATA_072405 = 휴게음식점 (서울 전역 약 14.7만건)
  LOCALDATA_072404 = 일반음식점 (서울 전역 약 53.6만건)
  LOCALDATA_072218 = 제과점영업 (서울 전역 약 1.7만건, 2026-10-16부터)
  LOCALDATA_072219 = 즉석판매제조가공업 (서울 전역 약 15.7만건, 2026-10-16부터)
  식품 인허가는 영업 종류마다 목록이 26가지로 나뉜다. 나머지(식품소분업 등)는
  밤 수집에는 넣지 않고, find_shop.py로 가게 하나를 찾을 때만 뒤진다.

두 갈래로 나눠 담는다.
  신규 오픈 : 최근 WINDOW_DAYS 안에 새로 인허가가 난 곳
  간판 교체 : 인허가는 그 전이지만 최근 WINDOW_DAYS 안에 기록이 수정된 곳
              (기존 허가를 넘겨받아 상호만 바뀌는 경우가 여기 들어온다)

두 번째 출처 (2026-12-04부터)
  행안부 전국 인허가 API(scripts/national.py)에서 최근 90일 인허가를 따로 받아 합친다.
  서울시 일반음식점 목록이 11/6~11/23분을 통째로 빠뜨린 일이 있어서다. 한쪽에만 있는
  가게도 넣고, 열흘 넘게 늦게 처음 보인 가게에는 'recovered'(되찾음)를 붙인다.
  끝나면 health.py가 날짜 빈칸·멈춤·못 받은 페이지를 살펴 data/health.json에 남기고,
  문제가 있으면 alert.py가 알린다. 수집이 실패하면 retry.yml이 6시간 뒤 한 번만 다시 돌리고,
  그래도 안 되면 다음 날 밤 수집이 밀린 날까지 한 번에 채운다.

인증키 없이 돌려보려면 SEOUL_API_KEY=sample — 단, 요청당 5건까지만 응답한다.
"""

import json
import math
import os
import re
import sys
import time
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import naver  # noqa: E402  (같은 폴더의 공통 모듈)

# 좌표 변환은 있으면 좋은 것이지 수집의 조건이 아니다. 이 모듈이 잘못되어도
# 그날 수집이 통째로 죽으면 안 되므로 감싸서 읽는다.
try:
    import geo  # noqa: E402
except Exception as exc:                    # pragma: no cover
    geo = None
    print(f"좌표 변환 모듈을 읽지 못했습니다 — 좌표 없이 갑니다: {exc}",
          file=sys.stderr)

API_KEY = os.environ.get("SEOUL_API_KEY", "sample")
BASE = "http://openapi.seoul.go.kr:8088"
PAGE = 5 if API_KEY == "sample" else 1000

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# 최근 며칠치를 보여줄 것인지. 스캔량은 이 값과 무관하므로 늘려도 느려지지 않는다.
WINDOW_DAYS = int(os.environ.get("WINDOW_DAYS", "90"))

# 어느 자치구를 볼 것인지. 비우면 서울 전역.
DISTRICTS = [d.strip() for d in os.environ.get("DISTRICTS", "").split(",") if d.strip()]

SERVICES = {
    "휴게음식점": "LOCALDATA_072405",
    "일반음식점": "LOCALDATA_072404",
    # 빵집은 음식점이 아니라 '제과점영업'으로 따로 신고한다. 2026-10-11까지 이
    # 목록을 안 봐서 그렇게 신고한 베이커리는 레이더에 한 번도 안 떴다.
    # 휴게음식점 안의 '과자점'과는 다른 목록이다(서울 전체 약 1.7만 건).
    "제과점영업": "LOCALDATA_072218",
    # 그 자리에서 만들어 파는 가게. 원두 로스팅·차 블렌딩·수제청·디저트가 여기로
    # 신고한다. 송파 무수이(차 브랜드의 티룸)와 서대문 누도처럼 음식점 목록에 안
    # 떠서 놓친 곳을 잡으려고 2026-10-16에 더했다. 반찬가게·떡집도 섞이므로
    # 화면에서 '구분'으로 걸러 볼 수 있게 이름을 그대로 둔다(서울 전체 약 15.7만 건).
    "즉석판매제조가공업": "LOCALDATA_072219",
}

# 기본값은 '전 업종 수집'이다. 업태를 좁히고 싶으면 환경변수로 지정한다.
#   예) UPTAE="커피숍,다방,까페"  → 카페류만
# 실제 업태값 목록은 docs/data-source-findings.md 참고 (전량 스캔으로 확인함).
UPTAE_FILTER = {u.strip() for u in os.environ.get("UPTAE", "").split(",") if u.strip()}

# 목록에서 빼고 싶은 체인. EXCLUDE 환경변수로 통째로 갈아끼울 수 있다.
DEFAULT_EXCLUDE = [
    "씨유", "CU ", "CU(", "지에스25", "지에스(GS)25", "GS25", "지에스리테일", "지에스더프레시",
    "지에스더프레스", "세븐일레븐", "이마트24", "미니스톱",
    "스타벅스", "투썸플레이스", "이디야", "메가엠지씨", "메가커피", "컴포즈커피",
    "빽다방", "더벤티", "커피빈", "탐앤탐스", "할리스", "파스쿠찌", "엔제리너스",
    "파리바게뜨", "뚜레쥬르", "던킨", "배스킨라빈스",
    "롯데리아", "맥도날드", "버거킹", "KFC", "맘스터치", "써브웨이",
    # 2026-12-14 사용자 요청("탐앤탐스, 텐퍼센트, 공차 등등 브랜드 체인점은 모든 탭에서 빼 줘")으로 늘렸다.
    # 화면(index.html CHAIN_BRANDS)도 같은 이름을 빼고, 지점이 3곳 넘게 잡힌 브랜드도 따로 거른다.
    "메가엠지씨", "메가MGC", "텐퍼센트", "공차", "매머드", "바나프레소", "우지커피", "커피베이", "더리터",
    "백억커피", "카페인24", "요거프레소", "하삼동커피", "감성커피", "커피에반하다", "폴바셋", "쥬씨",
    "팔공티", "설빙", "디저트39", "요거트아이스크림의정석", "요아정", "요거트월드", "픽미픽미",
    "크리스피크림", "이삭토스트", "서브웨이", "에그드랍", "노브랜드버거", "프랭크버거", "파파존스",
    "도미노피자", "피자헛", "피자스쿨", "반올림피자", "오구피자", "BBQ", "비비큐", "bhc", "BHC",
    "비에이치씨", "교촌", "굽네", "처갓집", "노랑통닭", "60계", "자담치킨", "푸라닭", "보드람치킨",
    "호식이두마리", "네네치킨", "멕시카나", "본죽", "김가네김밥", "김밥천국", "한솥도시락", "본도시락",
    "샐러디", "엽기떡볶이", "동대문엽기떡볶이", "신전떡볶이", "국대떡볶이", "청년다방", "두끼떡볶이",
    "홍콩반점", "역전할머니맥주", "투다리", "원할머니", "땅스부대찌개", "박가부대", "일품양평해장국",
    "신의주찹쌀순대", "탕화쿵푸", "라화쿵부", "명랑핫도그", "앤티앤스", "테라로사", "팀홀튼", "백미당",
    "두찜", "등촌샤브칼국수", "육회바른연어", "빨라쪼", "카공족", "와플대학", "족발야시장",
    "파리바게트", "훌랄라", "땅땅치킨", "또래오래", "맥시칸치킨", "맥시칸 치킨", "누구나홀딱반한닭", "신룽푸",
]
# 워크플로는 저장소 변수(vars.EXCLUDE)가 없어도 EXCLUDE를 빈 문자열로 넘긴다.
# 전에는 빈 문자열도 '설정함'으로 봐서 목록이 통째로 비었고, 씨유·GS25가 그대로
# 레이더에 떴다(2026-11-27, 90일 목록에 186곳). 비어 있으면 기본 목록을 쓴다.
_exclude_env = (os.environ.get("EXCLUDE") or "").strip()
EXCLUDE = [
    e.strip()
    for e in (_exclude_env.split(",") if _exclude_env else DEFAULT_EXCLUDE)
    if e.strip()
]

# 업태가 편의점이면 이름과 상관없이 뺀다. 체인 이름을 'CU세종대후문점'처럼
# 붙여 쓰거나 '(주)OO 편의점'처럼 적어 이름으로는 다 못 걸러낸다.
EXCLUDE_UPTAE = {"편의점"}

TRDSTATE_OPEN = "01"  # 영업/정상 (03 = 폐업)

# 한 페이지가 끝내 실패해도 이만큼까지는 넘어간다. 700번 가까운 요청 중
# 한두 번의 일시적 실패로 30분짜리 작업을 통째로 버리지 않기 위한 여유다.
MAX_SKIPPED_PAGES = int(os.environ.get("MAX_SKIPPED_PAGES", "5"))


def fetch_once(service, start, end):
    url = f"{BASE}/{API_KEY}/json/{service}/{start}/{end}/"
    with urllib.request.urlopen(url, timeout=60) as resp:
        body = resp.read().decode("utf-8")
    if body.lstrip().startswith("<"):
        raise RuntimeError(f"API가 오류를 반환했습니다: {body[:300]}")
    payload = json.loads(body)[service]
    code = payload["RESULT"]["CODE"]
    if code != "INFO-000":
        raise RuntimeError(f"{code}: {payload['RESULT']['MESSAGE']}")
    return payload["list_total_count"], payload.get("row", [])


def fetch(service, start, end, attempts=6):
    """전량 스캔은 요청이 700회에 가까워 한 번쯤은 실패한다.

    지수 백오프로 재시도하되, 마지막에도 실패하면 예외를 그대로 올린다.
    호출하는 쪽에서 건너뛸지 중단할지 결정한다.
    """
    delay = 3
    for attempt in range(1, attempts + 1):
        try:
            return fetch_once(service, start, end)
        except Exception as exc:
            if attempt == attempts:
                raise
            print(
                f"    재시도 {attempt}/{attempts - 1} ({start}~{end}): {exc}",
                file=sys.stderr,
            )
            time.sleep(delay)
            delay = min(delay * 2, 60)


# 한꺼번에 받는 페이지 수. 2026-12-23·24에 서울시 서버가 느려지자 80만 건을 한 줄로
# 받던 수집이 200분 제한에 이틀 연속 잘렸다. 네 줄로 나눠 받으면 느린 날도 견딘다.
PARALLEL = max(1, int(os.environ.get("PARALLEL_PAGES", "4")))


def note_time(label, started):
    """걸린 시간을 실행 화면의 알림으로 남긴다. 잘린 날 어디서 느렸는지 보려고 쓴다."""
    print(f"::notice title=걸린 시간::{label} {(time.monotonic() - started) / 60:.1f}분", flush=True)


def fetch_pages(service, ranges):
    """여러 페이지를 PARALLEL개씩 나란히 받아 (시작, 끝, 행 목록, 오류)를 순서대로 준다."""
    pool = ThreadPoolExecutor(max_workers=PARALLEL)
    waiting = deque()
    ranges = iter(ranges)
    try:
        while True:
            # 받아 둔 것이 메모리에 쌓이지 않게 PARALLEL개까지만 앞서 부른다.
            while len(waiting) < PARALLEL:
                span = next(ranges, None)
                if span is None:
                    break
                waiting.append((span, pool.submit(fetch, service, *span)))
            if not waiting:
                return
            (start, end), job = waiting.popleft()
            try:
                _, rows = job.result()
            except Exception as exc:
                yield start, end, [], exc
            else:
                yield start, end, rows, None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


# 끝까지 못 받은 페이지. 건강 점검(health.py)이 읽어 경고를 띄우고 다시 돌린다.
UNRESOLVED_PAGES = []

# 건너뛴 페이지를 다시 받기 전에 기다릴 초. 잠깐 끊긴 것은 대개 1~2분이면 풀린다.
RETRY_WAITS = (20, 90)


def fetch_all(service):
    """전체 행을 페이지 단위로 흘려보낸다.

    일반음식점은 53만 행이라 한꺼번에 메모리에 올리지 않는다.

    예전에는 실패한 페이지를 건너뛰고 끝냈다. 그 1,000건 안에 새 가게가 있었다면
    그날은 조용히 빠졌다. 이제는 끝에 가서 건너뛴 페이지를 두 번 더 받아 보고,
    그래도 못 받은 것은 UNRESOLVED_PAGES에 남긴다. 남은 것이 있으면 건강 점검이
    경고를 띄우고, 다음 밤 수집 때 다시 받는다.
    """
    total, rows = fetch(service, 1, PAGE)
    print(f"  {service}: 전체 {total:,}건", file=sys.stderr)
    yield from rows
    if API_KEY == "sample":
        print("  (샘플키 — 5건만 수집합니다)", file=sys.stderr)
        return

    skipped = []
    ranges = ((s, min(s + PAGE - 1, total)) for s in range(PAGE + 1, total + 1, PAGE))
    for start, end, page, exc in fetch_pages(service, ranges):
        if exc is not None:
            skipped.append((start, end))
            print(f"    !! {start}~{end} 건너뜀 ({len(skipped)}/{MAX_SKIPPED_PAGES}): {exc}",
                  file=sys.stderr)
            if len(skipped) > MAX_SKIPPED_PAGES:
                raise RuntimeError(
                    f"건너뛴 페이지가 {MAX_SKIPPED_PAGES}개를 넘었습니다. "
                    "일시적 장애가 아닐 수 있으니 중단합니다."
                ) from exc
            continue
        if not page:
            break
        yield from page
        if (end + 1) % 50000 < PAGE:
            print(f"    ... {end + 1:,}/{total:,}", file=sys.stderr)

    for wait in RETRY_WAITS:
        if not skipped:
            break
        print(f"  {service}: 건너뛴 {len(skipped)}개 페이지를 {wait}초 뒤 다시 받습니다.",
              file=sys.stderr)
        time.sleep(wait)
        left = []
        for s, e in skipped:
            try:
                _, page = fetch(service, s, e)
            except Exception as exc:
                left.append((s, e))
                print(f"    !! {s}~{e} 또 실패: {exc}", file=sys.stderr)
                continue
            yield from page
        skipped = left

    for s, e in skipped:
        UNRESOLVED_PAGES.append({"service": service, "start": s, "end": e})
    if skipped:
        print(f"  {service}: 끝내 못 받은 페이지 {len(skipped)}개 — 경고로 남깁니다.",
              file=sys.stderr)


def clean(value):
    return (value or "").strip()


def parse_date(value):
    value = clean(value)
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(value[:10], fmt).date()
        except ValueError:
            continue
    return None


def district_of(row):
    """도로명주소 우선, 없으면 지번주소에서 자치구를 뽑는다."""
    for field in ("RDNWHLADDR", "SITEWHLADDR"):
        parts = clean(row.get(field)).split()
        for part in parts:
            if part.endswith("구"):
                return part
    return ""


def has_area(place):
    """신고 면적이 0보다 큰 수로 적혀 있나. 원본은 빈칸이나 '.00'으로 비운다."""
    try:
        return float(str(place.get("area") or "").strip() or 0) > 0
    except ValueError:
        return False


def is_excluded(name):
    """체인 지점인지 판단한다.

    단순 포함 검사는 쓰지 않는다. '씨유'를 넣었다고 '메이 씨유' 같은
    개인 가게까지 걸러지면 안 되기 때문이다. 체인 지점은 거의 예외 없이
    브랜드명으로 시작하므로 앞부분만 본다. 뒤에 붙는 형태는 '…점'으로
    끝나는 경우만 함께 처리한다.
    """
    # 'CU세종대후문점'처럼 띄어 쓰지 않은 것도 잡는다. 'Cucumbird'는 대소문자가 달라 안 걸린다.
    if name.startswith("CU") and (len(name) == 2 or not name[2].isascii()):
        return True
    for keyword in EXCLUDE:
        if name.startswith(keyword):
            return True
        if name.endswith("점") and keyword in name:
            return True
    return False


def normalize(row, category):
    place = {
        "id": clean(row.get("MGTNO")),
        "name": clean(row.get("BPLCNM")),
        "address": clean(row.get("RDNWHLADDR")) or clean(row.get("SITEWHLADDR")),
        "district": district_of(row),
        "licenseDate": clean(row.get("APVPERMYMD"))[:10],
        "modifiedDate": clean(row.get("LASTMODTS"))[:10],
        "category": category,
        "bizType": clean(row.get("UPTAENM")),
        "phone": clean(row.get("SITETEL")),
        "area": clean(row.get("SITEAREA")),
    }
    # 원본이 주는 중부원점 좌표를 위경도로 옮겨 둔다. 가장 가까운 역과
    # 인접 동네를 이름이 아니라 거리로 고르기 위해서다.
    spot = geo.to_wgs84(row.get("X"), row.get("Y")) if geo else None
    if spot:
        place["lat"], place["lon"] = spot
    return place


def audit():
    """UPTAENM(업태구분명)에 실제로 어떤 값이 오는지 세어본다."""
    from collections import Counter

    for category, service in SERVICES.items():
        counter = Counter()
        newest = None
        for row in fetch_all(service):
            if clean(row.get("TRDSTATEGBN")) == TRDSTATE_OPEN:
                counter[clean(row.get("UPTAENM"))] += 1
            approved = parse_date(row.get("APVPERMYMD"))
            if approved and (newest is None or approved > newest):
                newest = approved

        print(f"\n[{category}] {service}")

        # 이 데이터가 아직 갱신되고 있는지 확인한다. 최신 인허가일자가
        # 몇 달 전에서 멈춰 있다면 소스가 죽은 것이므로 파이프라인을 갈아타야 한다.
        if newest:
            age = (date.today() - newest).days
            flag = "정상" if age <= 14 else "⚠️ 갱신이 멈춘 것으로 보임"
            print(f"  최신 인허가일자: {newest} ({age}일 전) — {flag}")

        print("  영업중 업태별 건수:")
        for name, count in counter.most_common():
            mark = "←" if (not UPTAE_FILTER or name in UPTAE_FILTER) else " "
            print(f"  {mark} {name or '(빈값)'}: {count:,}")


def load_seen(path):
    """관리번호 → 지난 회차의 기록.

    예전에는 처음 등장한 날짜만 문자열로 담았다. 그 형식도 읽어준다.
    """
    if not path.exists():
        return {}
    stored = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(stored, dict):
        return {}
    return {
        key: (value if isinstance(value, dict) else {"first": value})
        for key, value in stored.items()
    }


# 무엇이 바뀌었는지 알려주는 필드는 원본에 없다. UPDATEGBN이 신규/수정만
# 구분할 뿐이다. 그래서 지난 회차 값과 직접 견주어 알아낸다.
#
# 전화번호는 행정상의 정정인 경우가 대부분이라 보지 않는다.
# 가게가 바뀌었는지를 말해 주는 것은 상호와 주소다.
TRACKED = {
    "name": "상호",
    "address": "주소",
    "bizType": "업종",
    "area": "면적",
}


# 목록(최근 90일)에서 빠진 곳도 마지막 값을 이만큼 기억한다. 2022년에 허가받은 '디켄트'가 7월과 12월에
# 바뀌었는데, 90일이 지나 10월에 기억에서 지워 버려 12월에 무엇이 바뀌었는지 말해 주지 못했다(2026-12-26).
OLD_DAYS = 400


def plain(field, value):
    """띄어쓰기·쉼표·소수점 끝자리만 다른 것은 바뀐 것으로 치지 않는다(서울시·전국 자료가 서로 다르게 적는다)."""
    if value is None:
        return None
    if field == "area":
        try:
            return round(float(str(value).replace(",", "")), 1)
        except ValueError:
            return str(value).strip()
    return re.sub(r"[\s,.·()\-]", "", str(value)).lower()


def changes_of(item, was, prior, today):
    """이번에 바뀐 것 + 전에 알아낸 것(90일 안). 같은 칸은 가장 최근 것만.

    전에는 바뀐 날 하룻밤만 보여 주고 지웠다. 다음 날이면 견줄 값이 이미 새 값이라 바뀐 것이 없어 보였기 때문이다.
    그래서 3,902곳 가운데 '바뀐 내용을 아는 곳'이 늘 한두 곳뿐이었다(2026-12-26).
    """
    new = []
    for field, label in TRACKED.items():
        old, now = plain(field, (was or {}).get(field)), plain(field, item.get(field))
        if old is not None and now is not None and old != now:
            new.append({"field": field, "label": label, "before": was[field], "on": today})
    cutoff = (date.fromisoformat(today) - timedelta(days=WINDOW_DAYS)).isoformat()
    moved = {c["field"] for c in new}
    kept = [c for c in prior or [] if c["field"] not in moved and c.get("on", today) >= cutoff
            and plain(c["field"], c["before"]) != plain(c["field"], item.get(c["field"]))]
    return new, new + kept


def remember(old, seen_before, now_ids, today):
    """목록에서 빠진 곳의 마지막 값을 옮겨 적는다. 다시 나타난 곳은 뺀다."""
    out = dict(old)
    for key, v in seen_before.items():
        if v.get("name"):
            out[key] = {**{f: v.get(f) for f in TRACKED},
                        "day": max(v.get("modifiedDate") or "", v.get("first") or ""),
                        **({"changes": v["changes"]} if v.get("changes") else {})}
    cutoff = (date.fromisoformat(today) - timedelta(days=OLD_DAYS)).isoformat()
    return {k: v for k, v in sorted(out.items()) if k not in now_ids and (v.get("day") or "") >= cutoff}


def stamp_history(items, seen, today, mark_recovered=False, recover_by="licenseDate", known=None, old=None):
    """처음 등장한 날짜, 마지막으로 달라진 날짜, 바뀐 항목을 표시한다.

    상호가 바뀌었다는 것은 대개 그 자리에 다른 가게가 들어왔다는 뜻이라
    가장 눈여겨볼 신호다.

    NEW 표시는 firstSeen이 아니라 updatedSeen으로 판단한다. 목록은 원본이
    바뀐 날짜순으로 늘어놓는데, 이미 목록에 있던 건이 다시 수정되면 위로
    올라오면서도 firstSeen은 예전 그대로다. 그러면 위쪽에 NEW 아닌 것이
    섞여 순서와 어긋나 보인다.
    """
    # 처음 보는 건이라도 원본 날짜가 열흘보다 오래됐으면 '오늘 새로 생김'이 아니다.
    # 원본은 신고 이틀 뒤에 실리고 늦어도 이레 안에 들어온다(2026-10-10 측정).
    # 그보다 오래된 건이 처음 보인다면 우리가 새 목록을 보기 시작한 것이다 —
    # 2026-10-11에 제과점영업을 더했을 때 지난 90일치 빵집이 한꺼번에 NEW가
    # 되지 않도록, 그런 건은 원본 날짜를 처음 본 날로 쓴다.
    stale = (date.fromisoformat(today) - timedelta(days=10)).isoformat()
    for item in items:
        before = seen.get(item["id"])
        fallback = item["modifiedDate"] or item["licenseDate"]
        # 날짜가 비어 있으면 견줄 수 없으니 예전처럼 오늘로 본다.
        fresh = bool(seen) and (not fallback or fallback >= stale)
        item["firstSeen"] = (before or {}).get("first") or (today if fresh else fallback)

        # 열흘 넘게 지난 신고가 이제야 처음 보이면 그동안 놓쳤던 곳이다. 원본이 비었다가
        # 채워졌거나, 서울시 목록엔 없고 전국 목록에만 있던 곳이다. firstSeen을 신고일로
        # 두면 NEW에도 '끼어듦'에도 안 잡혀 아무도 모르고 지나간다(2026-11 일반음식점
        # 600곳이 그랬다). 그래서 '되찾음' 표시를 따로 달아 화면에서 모아 보게 한다.
        if (before or {}).get("recovered"):
            item["recovered"] = before["recovered"]
        # 간판 교체 목록은 recover_by="modifiedDate"로 본다. 인허가 90일이 지나 신규 목록에서
        # 넘어온 곳(known)은 이미 보던 가게라 되찾은 게 아니다.
        elif (mark_recovered and before is None and seen
              and not (known and item["id"] in known)
              and item.get(recover_by) and item[recover_by] < stale):
            item["recovered"] = {"on": today,
                                 "why": "national" if item.get("src") == "n" else "late"}

        # 이 목록에서 처음 보는 곳이면 신규 오픈 목록(known)이나 오래전 기억(old)에서 옛 값을 찾는다.
        long_ago = (old or {}).get(item["id"]) or {}
        was = before if (before or {}).get("name") else (known or {}).get(item["id"]) or long_ago
        changes, told = changes_of(item, was, (before or {}).get("changes") or long_ago.get("changes"), today)
        if told:
            item["changes"] = told

        prev_mod = (before or {}).get("modifiedDate")
        if before is None:
            item["updatedSeen"] = item["firstSeen"]
        elif prev_mod is None:
            # 이 값을 남기기 전부터 목록에 있던 건. 견줄 대상이 없으므로
            # 원본 수정일을 그대로 쓴다. 목록을 그 날짜순으로 늘어놓으므로
            # 이렇게 해야 첫 회차부터 순서와 어긋나지 않는다.
            # 여기서 today를 넣으면 다음 방문 때 전부 NEW가 되어버린다.
            item["updatedSeen"] = item.get("modifiedDate") or item["firstSeen"]
        elif changes or prev_mod != item.get("modifiedDate"):
            item["updatedSeen"] = today
        else:
            item["updatedSeen"] = before.get("updated") or item["firstSeen"]


def attach_naver_links(items, seen, budget):
    """네이버 지역 검색에서 그 가게의 공식 링크를 찾아 붙인다.

    인스타 아이디를 철자로 추측하던 것을 대신한다. 네이버 플레이스에 등록된
    가게는 대개 인스타 주소를 link로 달아 두기 때문이다.

    한 번에 다 부르면 오래 걸리므로 아직 안 찾아본 건만 budget만큼 본다.
    한 번 찾은 결과는 seen에 남겨 다음 회차에 다시 부르지 않는다.
    """
    if not naver.enabled():
        return 0

    looked = 0
    for item in items:
        cached = (seen.get(item["id"]) or {}).get("naver")
        if cached is not None:
            # 빈 dict는 '찾아봤지만 없었다'는 뜻이다. 다시 부르지 않는다.
            if cached:
                item["naver"] = cached
            continue
        if looked >= budget:
            continue
        looked += 1
        found = naver.find_place(item["name"], item["address"])
        item["naver"] = found or {}
        time.sleep(0.05)
    return looked


def check_coords(items):
    """옮긴 좌표가 맞는지 네이버가 준 위경도와 견준다.

    원본 X·Y가 어느 측지계인지는 문서만 봐서는 확실치 않다. GRS80으로 풀면
    맞고, 옛 베셀이면 300~400m가 한쪽으로 쏠려 어긋난다. 그러면 가장 가까운
    역이 뒤바뀔 수 있다. 그래서 두 좌표가 다 있는 건으로 실제 어긋남을 잰다.
    """
    if not geo:
        return
    pairs = [
        (p, (p["naver"]["lat"], p["naver"]["lon"]))
        for p in items
        if p.get("lat") and (p.get("naver") or {}).get("lat")
    ]
    if not pairs:
        print("  좌표 확인: 견줄 짝이 없습니다(네이버 조회분이 아직 없음).")
        return
    offs = sorted(geo.metres_between((p["lat"], p["lon"]), spot) for p, spot in pairs)
    mid = offs[len(offs) // 2]
    print(f"  좌표 확인: {len(offs)}건과 견줌 — 가운데값 {mid:,.0f}m "
          f"(가장 작은 {offs[0]:,.0f}m · 가장 큰 {offs[-1]:,.0f}m) · 측지계 {geo.DATUM}")

    # 크기만으로는 다음에 무엇을 고쳐야 할지 알 수 없다. 남북·동서로 갈라
    # 평균을 내면, 남은 쏠림이 있을 때 그만큼 그대로 빼면 된다.
    north = sum((spot[0] - p["lat"]) * 110574 for p, spot in pairs) / len(pairs)
    east = sum((spot[1] - p["lon"]) * 111320
               * math.cos(math.radians(p["lat"])) for p, spot in pairs) / len(pairs)
    # 네이버 값에서 우리 값을 뺀 것이다. 곧 '우리 값을 이만큼 밀어야 맞는다'는 뜻이라,
    # 그대로 RESIDUAL에 더하면 된다. 부호를 거꾸로 적어 두면 반대로 밀게 된다.
    print(f"  쏠린 방향: 북으로 {north:+,.0f}m · 동으로 {east:+,.0f}m "
          f"(네이버 값에서 우리 값을 뺀 것 — 우리 값을 이만큼 밀면 맞습니다)")

    now = (geo.RESIDUAL_NORTH_M, geo.RESIDUAL_EAST_M)
    if mid > 150:
        print(f"  ⚠ 아직 {mid:,.0f}m 쏠려 있습니다. scripts/geo.py의 RESIDUAL을 "
              f"북 {now[0] + north:,.0f} · 동 {now[1] + east:,.0f}으로 바꾸세요 "
              f"(지금은 북 {now[0]:,.0f} · 동 {now[1]:,.0f}).", file=sys.stderr)
    elif mid > 60:
        print(f"  얼추 맞습니다. 더 줄이려면 RESIDUAL을 "
              f"북 {now[0] + north:,.0f} · 동 {now[1] + east:,.0f}으로 바꾸세요.")
    else:
        print(f"  좌표를 그대로 써도 됩니다(가게 앞뒤 정도 차이).")


def _same_shop_key(item):
    """관리번호가 서로 다르게 적혀도 같은 가게인지 가리는 열쇠."""
    name = "".join(ch for ch in item.get("name", "") if ch.isalnum()).lower()
    return (name, item.get("licenseDate", ""), item.get("district", ""))


def merge_national(opened, cutoff, counts):
    """전국 API에서 최근 인허가를 받아 서울시 목록과 합친다.

    서울시 목록에 이미 있으면 '양쪽에 있음(sn)'으로 표시만 하고, 없으면 새로 넣는다
    (전국에만 있음: n). 키가 없거나 API가 막히면 서울시 목록만으로 간다 — 이때는
    건강 점검이 경고로 알린다. 돌려주는 값은 health.json에 남길 출처 상태다.
    """
    try:
        import national
    except Exception as exc:                # pragma: no cover
        return {"enabled": False, "error": f"모듈을 읽지 못함: {exc}"}
    if not national.enabled():
        print("전국 API 인증키(DATA_GO_KR_KEY)가 없어 서울시 목록만 씁니다.", file=sys.stderr)
        return {"enabled": False}

    by_id = {p["id"]: p for p in opened if p.get("id")}
    by_key = {_same_shop_key(p): p for p in opened}
    stats = {"enabled": True, "services": {}, "matchedById": 0, "matchedByName": 0,
             "added": 0, "errors": []}

    for category in SERVICES:
        if category not in national.SERVICES:
            continue
        print(f"전국 API 수집 중: {category}", file=sys.stderr)
        try:
            for row in national.fetch_since(category, cutoff, stats["services"]):
                if not national.is_open(row):
                    continue
                item = national.normalize(row, category, _district_of_address, geo)
                if not item["licenseDate"] or item["licenseDate"] < cutoff.isoformat():
                    continue
                if UPTAE_FILTER and item["bizType"] not in UPTAE_FILTER:
                    continue
                if DISTRICTS and item["district"] not in DISTRICTS:
                    continue
                if is_excluded(item["name"]) or item["bizType"] in EXCLUDE_UPTAE:
                    continue
                tally_national(counts, item)
                mine = by_id.get(item["id"]) if item["id"] else None
                if mine is not None:
                    stats["matchedById"] += 1
                else:
                    mine = by_key.get(_same_shop_key(item))
                    if mine is not None:
                        stats["matchedByName"] += 1
                if mine is not None:
                    if mine.get("src") == "s":
                        mine["src"] = "sn"
                    continue
                item["src"] = "n"
                opened.append(item)
                if item["id"]:
                    by_id[item["id"]] = item
                by_key[_same_shop_key(item)] = item
                stats["added"] += 1
        except national.SourceError as exc:
            # 키가 틀렸거나 활용신청이 안 된 API다. 나머지 영업 종류도 같은 키라
            # 대개 같이 막히지만, API마다 신청을 따로 하므로 계속 시도해 본다.
            stats["errors"].append({"category": category, "error": str(exc)[:300]})
            print(f"  전국 API {category}: {exc}", file=sys.stderr)
        except Exception as exc:
            stats["errors"].append({"category": category, "error": str(exc)[:300]})
            print(f"  전국 API {category} 실패: {exc}", file=sys.stderr)

    print(f"전국 API: 관리번호로 맞춘 곳 {stats['matchedById']:,} · 이름으로 맞춘 곳 "
          f"{stats['matchedByName']:,} · 서울시 목록에 없어 더한 곳 {stats['added']:,}",
          file=sys.stderr)
    return stats


def merge_national_changed(changed, cutoff, stats):
    """전국 API에서 최근에 고쳐진 예전 인허가(간판 교체 후보)를 받아 '바뀐 가게'와 합친다.

    서울시 목록이 비었던 날에 이름만 바꿔 새로 연 가게를 메우려는 것이다(2026-12-11).
    stats는 merge_national이 돌려준 것에 이어 쌓는다.
    """
    try:
        import national
    except Exception:                       # pragma: no cover
        return
    if not (stats or {}).get("enabled"):
        return
    st = stats.setdefault("changed", {"services": {}, "matched": 0, "added": 0, "errors": []})
    by_id = {p["id"]: p for p in changed if p.get("id")}
    by_key = {_same_shop_key(p): p for p in changed}
    for category in SERVICES:
        if category not in national.SERVICES:
            continue
        print(f"전국 API 바뀐 가게 수집 중: {category}", file=sys.stderr)
        try:
            for row in national.fetch_updated_since(category, cutoff, st["services"]):
                if not national.is_open(row):
                    continue
                item = national.normalize(row, category, _district_of_address, geo)
                # 최근 인허가는 '신규 오픈'에서 이미 다룬다. 고친 날이 기간 밖이면 고친 게 아니다.
                if not item["licenseDate"] or item["licenseDate"] >= cutoff.isoformat():
                    continue
                if not item["modifiedDate"] or item["modifiedDate"] < cutoff.isoformat():
                    continue
                if UPTAE_FILTER and item["bizType"] not in UPTAE_FILTER:
                    continue
                if DISTRICTS and item["district"] not in DISTRICTS:
                    continue
                if is_excluded(item["name"]) or item["bizType"] in EXCLUDE_UPTAE:
                    continue
                mine = (by_id.get(item["id"]) if item["id"] else None) or by_key.get(_same_shop_key(item))
                if mine is not None:
                    st["matched"] += 1
                    if mine.get("src", "s") == "s":
                        mine["src"] = "sn"
                    continue
                item["src"] = "n"
                changed.append(item)
                if item["id"]:
                    by_id[item["id"]] = item
                by_key[_same_shop_key(item)] = item
                st["added"] += 1
        except Exception as exc:
            st["errors"].append({"category": category, "error": str(exc)[:300]})
            print(f"  전국 API 바뀐 가게 {category} 실패: {exc}", file=sys.stderr)
    print(f"전국 API 바뀐 가게: 서울시 목록과 맞춘 곳 {st['matched']:,} · 더한 곳 {st['added']:,}",
          file=sys.stderr)


def tally_national(counts, item):
    by_day = counts["national"].setdefault(item["category"], {})
    by_day[item["licenseDate"]] = by_day.get(item["licenseDate"], 0) + 1


def _district_of_address(address):
    for part in (address or "").split():
        if part.endswith("구") and len(part) >= 2:
            return part
    return ""


def dedupe(items):
    """관리번호가 같은 건은 한 번만 남긴다."""
    seen_ids = set()
    out = []
    for item in items:
        if item["id"] in seen_ids:
            continue
        seen_ids.add(item["id"])
        out.append(item)
    return out


def snapshot(items):
    """다음 회차에 견주어 볼 수 있도록 이번 값을 남긴다."""
    return {
        p["id"]: {
            "first": p["firstSeen"],
            "updated": p["updatedSeen"],
            "modifiedDate": p.get("modifiedDate"),
            # 찾아본 결과를 남긴다. 빈 dict는 '없었다'는 뜻이라 다시 안 부른다.
            **({"naver": p["naver"]} if "naver" in p else {}),
            **({"recovered": p["recovered"]} if p.get("recovered") else {}),
            **({"changes": p["changes"]} if p.get("changes") else {}),
            **{f: p.get(f) for f in TRACKED},
        }
        for p in items
    }


def write_lines(path, payload):
    """한 곳에 한 줄. 날마다 바뀌는 줄만 저장소에 더해지게 한다."""
    body = ",\n".join(f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in payload.items())
    path.write_text("{\n" + body + "\n}\n", encoding="utf-8")


def write_json(path, payload):
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main():
    if os.environ.get("AUDIT") == "1":
        audit()
        return

    today = date.today()
    cutoff = today - timedelta(days=WINDOW_DAYS)
    opened, changed = [], []
    excluded = 0
    # 버린 까닭별로 센다. 거름망이 잘못 걸러도 숫자로 드러나게 하려는 것이다.
    dropped = {"영업 아님": 0, "인허가일 없음": 0, "인허가일 깨짐": 0, "다른 지역": 0}
    # 출처별·영업 종류별·인허가일별 개수. 건강 점검이 날짜 빈칸을 찾는 데 쓴다.
    counts = {"seoul": {}, "national": {}}

    def tally(source, item):
        by_day = counts[source].setdefault(item["category"], {})
        by_day[item["licenseDate"]] = by_day.get(item["licenseDate"], 0) + 1

    for category, service in SERVICES.items():
        print(f"수집 중: {category}", file=sys.stderr)
        began = time.monotonic()
        for row in fetch_all(service):
            if clean(row.get("TRDSTATEGBN")) != TRDSTATE_OPEN:
                dropped["영업 아님"] += 1
                continue
            if UPTAE_FILTER and clean(row.get("UPTAENM")) not in UPTAE_FILTER:
                continue

            approved = parse_date(row.get("APVPERMYMD"))
            if approved is None:
                dropped["인허가일 깨짐" if clean(row.get("APVPERMYMD")) else "인허가일 없음"] += 1
                continue
            modified = parse_date(row.get("LASTMODTS"))

            if approved >= cutoff:
                bucket = opened
            elif modified is not None and modified >= cutoff:
                bucket = changed
            else:
                continue

            item = normalize(row, category)
            if DISTRICTS and item["district"] not in DISTRICTS:
                dropped["다른 지역"] += 1
                continue
            if is_excluded(item["name"]) or item["bizType"] in EXCLUDE_UPTAE:
                excluded += 1
                continue
            item["src"] = "s"
            if bucket is opened:
                tally("seoul", item)
            bucket.append(item)
        note_time(f"서울시 {category}", began)

    # 원본이 같은 관리번호를 두 번 주는 경우가 있다(푸드트럭에서 특히 잦다).
    # 관리번호가 고유키이므로 그것으로 한 번만 남긴다.
    opened = dedupe(opened)
    changed = dedupe(changed)

    began = time.monotonic()
    national_stats = merge_national(opened, cutoff, counts)
    try:
        merge_national_changed(changed, cutoff, national_stats)
    except Exception as exc:                # pragma: no cover
        print(f"전국 바뀐 가게를 합치다 넘어졌습니다(수집은 계속합니다): {exc}", file=sys.stderr)
    note_time("전국 자료", began)

    # 신고 면적이 아예 없는(빈칸·0) 곳은 신규 목록에 올리지 않는다(MJ, 2026-12-11).
    # 백화점·마트 행사 매장, '한시적영업', 광장 행사 부스가 대부분이라 새로 문 연 가게가 아니다.
    # 날짜별 개수(counts)는 이미 셌으므로 원본 빈칸 점검에는 영향이 없다.
    # 나중에 면적이 채워지면 그날 새로 들어온 곳으로 보인다.
    before = len(opened)
    opened = [p for p in opened if has_area(p)]
    dropped["면적 없음"] = before - len(opened)

    opened.sort(key=lambda p: (p["licenseDate"], p["name"]), reverse=True)
    changed.sort(key=lambda p: (p["modifiedDate"], p["name"]), reverse=True)

    DATA_DIR.mkdir(exist_ok=True)
    seen_opened = load_seen(DATA_DIR / "seen.json")
    seen_changed = load_seen(DATA_DIR / "seen-changed.json")
    old = load_seen(DATA_DIR / "seen-old.json")
    # '들어온 날'은 한국 날짜로 찍는다. 러너는 세계 표준시라, 아침 9시 전에 모은 것이 전날로 찍혀
    # 전날 낮에 모은 것과 가려지지 않았다(2026-12-31 아침의 아티초크 라보). kstFrom은 이렇게 찍기 시작한 날이다.
    seen_day = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    try:
        kst_from = json.loads((DATA_DIR / "latest.json").read_text(encoding="utf-8")).get("kstFrom") or seen_day
    except (OSError, ValueError):
        kst_from = seen_day
    stamp_history(opened, seen_opened, seen_day, mark_recovered=True, old=old)
    stamp_history(changed, seen_changed, seen_day, mark_recovered=True,
                  recover_by="modifiedDate", known=seen_opened, old=old)

    # 네이버 지역 검색으로 공식 링크를 채운다. 목록이 최신순이라 앞쪽부터
    # 채워지고, 나머지는 다음 회차에 이어서 본다.
    budget = int(os.environ.get("NAVER_LOOKUP_BUDGET", "300"))
    began = time.monotonic()
    looked = attach_naver_links(opened, seen_opened, budget)
    looked += attach_naver_links(changed, seen_changed, max(0, budget - looked))
    note_time("네이버 링크", began)
    if naver.enabled():
        found = sum(1 for p in opened + changed if p.get("naver"))
        print(f"네이버 지역 조회 {looked}건 / 링크 확보 누적 {found}곳", file=sys.stderr)

    # 좌표는 곁다리다. 여기서 넘어져 그날 자료를 통째로 못 쓰게 하지 않는다.
    try:
        with_xy = sum(1 for p in opened + changed if p.get("lat"))
        print(f"좌표를 옮긴 곳 {with_xy}곳 / 전체 {len(opened) + len(changed)}곳")
        check_coords(opened + changed)
    except Exception as exc:                # pragma: no cover
        print(f"좌표 확인 중 넘어졌습니다(수집은 계속합니다): {exc}", file=sys.stderr)

    meta = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "period": {"from": cutoff.isoformat(), "to": today.isoformat()},
        "source": "sample" if API_KEY == "sample" else "seoul-opendata",
        "kstFrom": kst_from,
    }

    # '간판 교체' 목록은 탭을 눌렀을 때만 받아가도록 파일을 나눈다.
    # 탭에 붙일 뱃지 숫자는 날짜별 집계만 있으면 목록 없이도 셀 수 있다.
    # 화면의 NEW 판정과 같은 기준(마지막으로 달라진 날)을 써야 숫자가 맞는다.
    first_seen_counts = {}
    for item in changed:
        day = item["updatedSeen"]
        first_seen_counts[day] = first_seen_counts.get(day, 0) + 1

    write_json(DATA_DIR / "latest.json", {
        **meta,
        "places": opened,
        "changedCount": len(changed),
        "changedFirstSeen": first_seen_counts,
    })
    write_json(DATA_DIR / "changed.json", {**meta, "places": changed})

    write_json(DATA_DIR / "seen.json", snapshot(opened))
    write_json(DATA_DIR / "seen-changed.json", snapshot(changed))
    # 90일이 지나 빠진 곳도 다시 바뀌면 간판 교체에 또 나온다. 그때 견줄 옛 값을 남겨 둔다.
    write_lines(DATA_DIR / "seen-old.json",
                remember(old, {**seen_opened, **seen_changed}, {p["id"] for p in opened + changed}, today.isoformat()))

    print(f"\n최근 {WINDOW_DAYS}일")
    print(f"  신규 오픈: {len(opened):,}곳")
    print(f"  간판 교체: {len(changed):,}곳")
    print(f"  체인 제외: {excluded:,}곳")
    print(f"  버린 까닭: {dropped}")
    recovered_now = sum(1 for p in opened if (p.get("recovered") or {}).get("on") == seen_day)
    if recovered_now:
        print(f"  오늘 되찾은 곳(열흘 넘게 늦게 처음 보인 곳): {recovered_now:,}곳")

    # 날짜 빈칸·멈춤·못 받은 페이지를 살펴 data/health.json에 남긴다.
    # 여기서 넘어져도 그날 자료는 지킨다.
    try:
        import health
        report = health.check(
            today=today, cutoff=cutoff, opened=opened, counts=counts,
            unresolved_pages=UNRESOLVED_PAGES, national=national_stats,
            dropped=dropped, excluded=excluded,
        )
        report["late"] = health.late(opened, counts)   # 그날 실렸어야 할 평일이 두 출처 모두 비었나
        write_json(DATA_DIR / "health.json", report)
        health.print_report(report)
        if report["late"]:
            print(f"원본 늦음: {report['late']['message']}")
    except Exception as exc:                # pragma: no cover
        print(f"건강 점검 중 넘어졌습니다(수집 결과는 그대로 둡니다): {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
