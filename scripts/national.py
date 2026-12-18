"""행정안전부 전국 인허가 API(공공데이터포털)에서 서울 가게를 받아 온다.

왜 두 번째 출처가 필요한가 (2026-12-04)
  서울 열린데이터광장의 일반음식점 목록(LOCALDATA_072404)이 11/7~11/25 실행 내내
  인허가일 11/5에서 멈췄다. 11/26에 다시 실렸지만 11/24 이후분만 들어왔고,
  11/6~11/23 인허가 약 600곳은 끝내 채워지지 않았다. 출처가 하나뿐이라 그쪽이
  멈추면 우리도 같이 멈췄고, 3주 동안 아무도 몰랐다.
  행안부 API는 같은 인허가를 전국 단위로 따로 모아 연다. 서울시 목록과 합쳐서
  한쪽이 빠져도 다른 쪽으로 메운다.

서울시 목록과 다른 점
  - 인허가일 범위로 바로 조회할 수 있다(cond[LCPMT_YMD::GTE]). 53만 건을 다
    훑지 않아도 최근 90일만 받는다. 그래서 매일 90일 치를 통째로 다시 받는다.
  - 자치구는 개방자치단체코드(서초구 3210000)로 고른다.
  - 한 번에 100건까지만 준다.
  - 원본은 '2일 전 기준'으로 매일 갱신된다(서울시 목록과 같은 지연).

인증키는 공공데이터포털의 '일반 인증키'다. 깃허브 Secrets의 DATA_GO_KR_KEY로
넣는다. 인코딩된 키(%가 섞인 것)를 넣어도 풀어서 쓴다. 키는 절대 출력하지 않는다.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://apis.data.go.kr/1741000"
PAGE = 100   # 이 API가 한 번에 주는 최대 건수

# 서울시 목록의 영업 종류 이름 → 행안부 API 이름
SERVICES = {
    "휴게음식점": "rest_cafes",
    "일반음식점": "general_restaurants",
    "제과점영업": "bakeries",
    "즉석판매제조가공업": "instant_food_processors",
}

# 서울 자치구의 개방자치단체코드. 6110000은 서울시청이 직접 내준 허가다.
SEOUL_CODES = {
    "3000000": "종로구", "3010000": "중구", "3020000": "용산구", "3030000": "성동구",
    "3040000": "광진구", "3050000": "동대문구", "3060000": "중랑구", "3070000": "성북구",
    "3080000": "강북구", "3090000": "도봉구", "3100000": "노원구", "3110000": "은평구",
    "3120000": "서대문구", "3130000": "마포구", "3140000": "양천구", "3150000": "강서구",
    "3160000": "구로구", "3170000": "금천구", "3180000": "영등포구", "3190000": "동작구",
    "3200000": "관악구", "3210000": "서초구", "3220000": "강남구", "3230000": "송파구",
    "3240000": "강동구", "6110000": "",
}


def _key():
    raw = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    # 포털은 '인코딩'과 '디코딩' 두 가지 키를 보여 준다. 어느 쪽을 넣어도 되게 푼다.
    return urllib.parse.unquote(raw) if "%" in raw else raw


def enabled():
    return bool(_key())


class SourceError(RuntimeError):
    """키 문제·한도 초과처럼 다시 불러도 안 풀리는 오류."""


def _hide_key(text):
    key = _key()
    if key:
        text = text.replace(key, "***").replace(urllib.parse.quote(key, safe=""), "***")
    return text


def _fetch_once(service, params):
    query = urllib.parse.urlencode({"serviceKey": _key(), **params})
    url = f"{BASE}/{service}/info?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "seoul-radar/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        if exc.code in (401, 403):
            raise SourceError(f"HTTP {exc.code}: {_hide_key(detail)}") from None
        raise RuntimeError(f"HTTP {exc.code}: {_hide_key(detail)}") from None

    text = body.lstrip()
    if not text.startswith("{"):
        # 키가 틀리거나 활용신청이 안 된 API면 XML로 오류를 돌려준다.
        snippet = _hide_key(text[:300])
        if any(w in text for w in ("SERVICE_KEY", "NOT_REGISTERED", "LIMITED_NUMBER",
                                   "SERVICE_ACCESS_DENIED", "Unauthorized")):
            raise SourceError(snippet)
        raise RuntimeError(f"JSON이 아닌 응답: {snippet}")

    payload = json.loads(text).get("response") or {}
    header = payload.get("header") or {}
    code = str(header.get("resultCode", "00"))
    if code not in ("00", "0", "000"):
        msg = f"{code}: {header.get('resultMsg', '')}"
        if code in ("20", "22", "30", "31", "32", "33"):  # 접근 거부·한도 초과·키 오류
            raise SourceError(msg)
        raise RuntimeError(msg)

    body = payload.get("body") or {}
    items = body.get("items")
    rows = []
    if isinstance(items, dict):
        rows = items.get("item") or []
    elif isinstance(items, list):
        rows = items
    if isinstance(rows, dict):
        rows = [rows]
    return int(body.get("totalCount") or 0), rows


def _fetch(service, params, attempts=5):
    delay = 3
    for attempt in range(1, attempts + 1):
        try:
            return _fetch_once(service, params)
        except SourceError:
            raise
        except Exception as exc:
            if attempt == attempts:
                raise
            print(f"    전국 API 재시도 {attempt}/{attempts - 1}: {_hide_key(str(exc))[:200]}",
                  file=sys.stderr)
            time.sleep(delay)
            delay = min(delay * 2, 60)


# 한 자치구·한 영업 종류에서 '최근에 고친 곳'이 이보다 많으면 원본이 통째로 다시
# 실린 것(날짜만 일괄로 바뀜)으로 보고 그 자치구는 건너뛴다. 평소엔 수십~수백 곳이다.
UPDATED_MAX = 4000


def _note_update_time(st, value):
    """전국 원본이 하루 중 몇 시에 갱신되는지 남긴다 (2026-12-18).

    MJ: "우리 또 다른 데이터도 수집하기로 했잖아. 그건 언제 새 원본이 들어와?"
    서울시 목록은 22:17~22:48에 갱신된다고 재 두었지만 전국 API는 아직 안 쟀다.
    DAT_UPDT_PNT('자료를 고친 때')의 시각을 세어 health.json(national.services)에 남긴다.
    """
    text = str(value or "").replace("-", "").replace(":", "").replace(" ", "").replace(".", "")
    if len(text) < 10 or not text[:10].isdigit():
        return
    st["latestUpdate"] = max(st.get("latestUpdate", ""), text[:14])
    hours = st.setdefault("updateHours", {})
    hours[text[8:10]] = hours.get(text[8:10], 0) + 1


def count_since(category, day):
    """서울 자치구 전체에서 인허가일이 day 이후인 건수만 센다(한 자치구에 한 번, 1건만 받는다).
    원본이 늦은 날 '들어왔나'만 가볍게 보려고 쓴다(late_check.py)."""
    total = 0
    for code in SEOUL_CODES:
        t, _ = _fetch(SERVICES[category], {
            "pageNo": 1, "numOfRows": 1, "returnType": "json",
            "cond[LCPMT_YMD::GTE]": day.strftime("%Y%m%d"),
            "cond[OPN_ATMY_GRP_CD::EQ]": code,
        })
        total += t
        time.sleep(0.1)
    return total


def fetch_since(category, since, stats, cond="LCPMT_YMD", value=None, limit=None):
    """since(포함) 뒤로 인허가가 난 서울 가게를 영업 상태와 상관없이 모두 준다.

    cond="DAT_UPDT_PNT"면 인허가일 대신 '자료를 고친 때'로 고른다(간판 교체용).
    stats에는 호출 수·건수·오류를 쌓는다. 키 오류는 SourceError로 올린다.
    한 자치구가 끝까지 실패해도 나머지는 계속 받고, 실패한 자치구를 stats에 남긴다.
    """
    service = SERVICES[category]
    st = stats.setdefault(category, {"calls": 0, "rows": 0, "failedCodes": []})
    for code in SEOUL_CODES:
        page = 1
        while True:
            params = {
                "pageNo": page,
                "numOfRows": PAGE,
                "returnType": "json",
                f"cond[{cond}::GTE]": value or since.strftime("%Y%m%d"),
                "cond[OPN_ATMY_GRP_CD::EQ]": code,
            }
            try:
                total, rows = _fetch(service, params)
            except SourceError:
                raise
            except Exception as exc:
                st["failedCodes"].append({"code": code, "page": page,
                                          "error": _hide_key(str(exc))[:200]})
                break
            st["calls"] += 1
            if limit and page == 1 and total > limit:
                st.setdefault("tooMany", []).append({"code": code, "total": total})
                break
            st["rows"] += len(rows)
            for row in rows:
                row["_code"] = code
                _note_update_time(st, row.get("DAT_UPDT_PNT"))
                yield row
            if not rows or page * PAGE >= total:
                break
            page += 1
            time.sleep(0.1)


def fetch_updated_since(category, since, stats):
    """since(포함) 뒤로 자료가 고쳐진 서울 가게(간판 교체 후보)를 준다.

    왜 (2026-12-11): 서울시 목록이 11/6~11/23에 비었을 때 '바뀐 가게'도 같이 비었다.
    12/4에 전국 자료로 메운 건 새 인허가뿐이라, 예전 인허가 자리에 이름만 바꿔
    새로 연 가게(턴다운서비스 연희, 인허가 3/3 · 11월 상호 변경)는 끝내 못 봤다.
    """
    return fetch_since(category, since, stats, cond="DAT_UPDT_PNT",
                       value=since.strftime("%Y%m%d") + "000000", limit=UPDATED_MAX)


def _ymd(value):
    value = (value or "").strip().replace("-", "")
    if len(value) >= 8 and value[:8].isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:8]}"
    return ""


def is_open(row):
    code = str(row.get("SALS_STTS_CD") or "").strip()
    name = str(row.get("SALS_STTS_NM") or "").strip()
    return code == "01" or name.startswith("영업")


def normalize(row, category, district_of_address, geo=None):
    """서울시 목록의 normalize()와 같은 꼴로 바꾼다."""
    clean = lambda v: str(v or "").strip()
    address = clean(row.get("ROAD_NM_ADDR")) or clean(row.get("LOTNO_ADDR"))
    place = {
        "id": clean(row.get("MNG_NO")),
        "name": clean(row.get("BPLC_NM")),
        "address": address,
        # 주소에서 뽑은 구 이름을 먼저 쓴다. 코드표가 틀려도 주소는 틀리지 않는다.
        "district": district_of_address(address) or SEOUL_CODES.get(row.get("_code", ""), ""),
        "licenseDate": _ymd(row.get("LCPMT_YMD")),
        "modifiedDate": _ymd(row.get("LAST_MDFCN_PNT") or row.get("DAT_UPDT_PNT")),
        "category": category,
        "bizType": clean(row.get("BZSTAT_SE_NM")) or clean(row.get("SNTTN_BZSTAT_NM")),
        "phone": clean(row.get("TELNO")),
        "area": clean(row.get("LCTN_AREA")),
    }
    spot = geo.to_wgs84(row.get("CRD_INFO_X"), row.get("CRD_INFO_Y")) if geo else None
    if spot:
        place["lat"], place["lon"] = spot
    return place
