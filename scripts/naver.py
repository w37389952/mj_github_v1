"""네이버 검색 API(NAVER API HUB)를 부르는 공통 부분.

2026-09-04 실제 호출로 확인한 사양이다.
  주소   https://naverapihub.apigw.ntruss.com/search/v1/{blog|local}
  헤더   X-NCP-APIGW-API-KEY-ID / X-NCP-APIGW-API-KEY
  예전 방식(openapi.naver.com + X-Naver-Client-*)은 401로 막힌다.
"""

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import placeinfo  # 같은 폴더. 가게 이름 견주기

BASE = "https://naverapihub.apigw.ntruss.com/search/v1"
KEY_ID = os.environ.get("NAVER_API_KEY_ID", "")
KEY = os.environ.get("NAVER_API_KEY", "")

HEADERS = {
    "X-NCP-APIGW-API-KEY-ID": KEY_ID,
    "X-NCP-APIGW-API-KEY": KEY,
}

# 제목과 설명에는 검색어가 <b>태그로 감싸여 온다.
TAG = re.compile(r"<[^>]+>")
ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'"}


def enabled():
    return bool(KEY_ID and KEY)


def clean_text(text):
    text = TAG.sub("", text or "")
    for entity, ch in ENTITIES.items():
        text = text.replace(entity, ch)
    return text.strip()


def search(kind, query, display=10, sort=None, attempts=3):
    """kind는 'blog' 또는 'local'. 실패하면 재시도하고, 끝내 안 되면 빈 목록."""
    params = {"query": query, "display": display, "format": "json"}
    if sort:
        params["sort"] = sort
    url = f"{BASE}/{kind}?" + urllib.parse.urlencode(params)

    delay = 2
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8")).get("items", [])
        except urllib.error.HTTPError as exc:
            # 잘못된 검색어나 결과 없음은 재시도해도 달라지지 않는다.
            if exc.code in (400, 404):
                return []
            if attempt == attempts - 1:
                return []
        except Exception:
            if attempt == attempts - 1:
                return []
        time.sleep(delay)
        delay *= 2
    return []


def total_count(kind, query, attempts=3):
    """그 검색어에 걸리는 문서가 몇 건인지만 본다.

    경쟁도를 재는 데 쓴다. 문서가 많을수록 상위에 오르기 어렵다.
    실패하면 None을 준다. 0과 구별해야 해서 0을 쓰지 않는다.
    """
    params = {"query": query, "display": 1, "format": "json"}
    url = f"{BASE}/{kind}?" + urllib.parse.urlencode(params)

    delay = 2
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8")).get("total")
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 404):
                return None
            if attempt == attempts - 1:
                return None
        except Exception:
            if attempt == attempts - 1:
                return None
        time.sleep(delay)
        delay *= 2
    return None


TREND_URL = "https://naverapihub.apigw.ntruss.com/search-trend/v1/search"


def search_trend(keywords, start, end, time_unit="month", attempts=3,
                 gender=None, ages=None, device=None, dates=False):
    """검색어별 관심도를 받는다. 한 번에 다섯 개까지.

    2026-09-05 실제 호출로 확인한 사양이다. POST에 JSON 본문을 싣는다.
    검색 API와 주소 체계가 다르다(search-trend, datalab 아님).

    돌려주는 값은 절대 검색량이 아니라 **이번 요청 안에서의 상대값**이다.
    같이 보낸 것들 중 가장 큰 것이 100이 된다. 그래서 여러 번 나눠 부르면
    서로 견줄 수 없다. 부르는 쪽에서 기준 검색어를 매번 끼워 넣어야 한다.

    gender("f"·"m")·ages(["3","4"] = 19~29세, 데이터랩 연령 코드)·device("pc"·"mo")로
    그 사람들만의 흐름을 볼 수 있다(2026-12-14). 값은 그 안에서 다시 상대값이라
    '여성 비중'은 알 수 없고, '20대 여성 사이에서 오르는 중인가'만 알 수 있다.

    dates=True면 값만 늘어놓지 않고 {날짜: 값}으로 준다(2026-12-30, 날마다 볼 때 빠진 날을 알려고).
    """
    req = {
        "startDate": start,
        "endDate": end,
        "timeUnit": time_unit,
        "keywordGroups": [
            {"groupName": k, "keywords": [k]} for k in keywords[:5]
        ],
    }
    if gender:
        req["gender"] = gender
    if ages:
        req["ages"] = list(ages)
    if device:
        req["device"] = device
    body = json.dumps(req).encode("utf-8")
    headers = dict(HEADERS)
    headers["Content-Type"] = "application/json"

    delay = 2
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(
                TREND_URL, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(request, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            out = {}
            for result in payload.get("results") or []:
                points = result.get("data") or []
                if not points:
                    continue
                # 흐름을 통째로 준다. 마지막 값만 보면 '오르는 중'을 놓친다.
                out[result.get("title")] = ({p.get("period"): p.get("ratio") or 0 for p in points} if dates
                                            else [p.get("ratio") for p in points])
            return out
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 404) or attempt == attempts - 1:
                # 2026-12-24: 말없이 {}만 주어서 12/21에 왜 비었는지 알 길이 없었다. 까닭을 남긴다.
                print(f"검색어트렌드 실패: HTTP {exc.code} ({keywords[1:2]} 묶음)", flush=True)
                return {}
        except Exception as exc:
            if attempt == attempts - 1:
                print(f"검색어트렌드 실패: {type(exc).__name__} ({keywords[1:2]} 묶음)", flush=True)
                return {}
        time.sleep(delay)
        delay *= 2
    return {}


def road_key(address):
    """주소를 견주기 좋게 다듬는다. 층·호수와 괄호 안은 떼어낸다.

    '서울특별시 마포구 동교로38길 33-10 2층' → '마포구동교로38길33-10'
    """
    text = (address or "").split(",")[0]
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"\s*(지하\s*)?\d+\s*층.*$", " ", text)
    text = re.sub(r"^\s*서울(특별시)?\s*", "", text)
    return re.sub(r"\s+", "", text)


def find_place(name, address):
    """가게 하나를 지역 검색에서 찾아 공식 링크를 얻는다.

    지역 검색은 한 번에 다섯 건까지만 준다. 그래서 이름으로 좁혀 찾고,
    도로명주소가 맞는 것만 받아들인다. 이름이 비슷한 다른 가게를 잘못
    집어오지 않기 위해서다.
    """
    want = road_key(address)
    if not want:
        return None

    near = other = None                      # 표기만 조금 다른 곳, 주소는 같은데 이름이 다른 곳. 더 닮은 곳이 없을 때만 차례로 쓴다
    for query in (f"{name} {address.split()[1] if len(address.split()) > 1 else ''}".strip(), name):
        for item in search("local", query, display=5):
            got = road_key(item.get("roadAddress") or item.get("address"))
            if got and got == want:
                out = {
                    "link": item.get("link") or "",
                    "category": item.get("category") or "",
                    "naverName": clean_text(item.get("title")),
                }
                # 지역 검색은 위경도도 준다(1천만 배한 정수). 이것이 참값이라
                # 원본 X·Y를 옮긴 값이 맞는지 견주는 데 쓴다.
                spot = map_point(item)
                if spot:
                    out["lat"], out["lon"] = spot
                if placeinfo.alike(name, out["naverName"]):
                    return out
                if placeinfo.close(name, out["naverName"]) is not False:
                    near = near or out
                else:
                    other = other or out
        if near:
            return near
        time.sleep(0.1)
    return other


def map_point(item):
    """지역 검색 결과의 mapx·mapy를 위경도로. 못 읽으면 None."""
    try:
        x = float(item.get("mapx"))
        y = float(item.get("mapy"))
    except (TypeError, ValueError):
        return None
    if not x or not y:
        return None
    # 요즘 지역 검색은 1천만 배한 WGS84를 준다. 옛 형식(카텍)은 훨씬 큰 값이다.
    if x > 1e6:
        x, y = x / 1e7, y / 1e7
    if not (124 < x < 132 and 33 < y < 39):
        return None
    return round(y, 6), round(x, 6)       # (위도, 경도)


def geocode(query, attempts=3):
    """이름 하나를 지역 검색으로 찾아 위경도를 얻는다. 역 좌표에 쓴다."""
    for item in search("local", query, display=5, attempts=attempts):
        spot = map_point(item)
        if spot:
            return spot, clean_text(item.get("title"))
    return None, ""
