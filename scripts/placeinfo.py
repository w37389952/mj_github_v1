"""네이버에 등록된 가게 정보 읽기 (2026-12-26, 로그인 없이, 무료).

가게를 네이버에서 열면 화면 안에 그 가게의 기록이 함께 온다. 주소, 여는 시간, 메뉴, 후기 수,
'새로오픈' 표시, 그리고 가게가 직접 적어 둔 인스타 계정이 들어 있다.
계정 아이디를 이름으로 짐작할 필요가 없어서 weresanto, level.4coffee 같은 아이디도 그대로 나온다.

  by_name("합정 흑해", 주소, 이름)  검색으로 찾는다. 도로명 주소나 이름이 맞을 때만 돌려준다.
  by_id("2011031748")             가게 번호로 바로 연다. 자주 열면 막혀서 4초에 한 번만 연다.

천천히 부른다. 막히면(403·429) Blocked를 던지니, 부른 쪽은 거기서 멈추고 다음 날 이어서 한다.
"""

import gzip
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
INSTA = re.compile(r"instagram\.com/([A-Za-z0-9_.]{2,30})", re.I)
NOT_ACCOUNT = {"http", "https", "www.instagram.com", "p", "reel", "reels", "explore", "stories", "accounts", "tv", "popular", "naver_blog"}


class Blocked(Exception):
    pass


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9",
                                               "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Blocked(e.code) from e
        return ""
    except Exception:
        return ""


def _states(html):
    for m in re.finditer(r"__APOLLO_STATE__\s*=\s*", html):
        try:
            yield json.JSONDecoder().raw_decode(html, m.end())[0]
        except ValueError:
            continue


def account(url):
    """인스타 주소에서 아이디만. 글이나 릴스 주소면 빈 글자."""
    for m in INSTA.finditer(url or ""):         # 주소를 두 번 붙여 적은 곳도 있어 하나씩 본다
        name = m.group(1).strip(".")
        if name and name.lower() not in NOT_ACCOUNT:
            return name
    return ""


def _hours(detail):
    """[여는 때 한 줄, 쉬는 날]. 요일마다 다르면 가장 흔한 시간을 적는다."""
    rows = ((detail.get("newBusinessHours") or [{}])[0] or {}).get("businessHours") or []
    times, off = {}, []
    for r in rows:
        if not isinstance(r, dict):
            continue
        d, t = r.get("day") or "", r.get("businessHours") or {}
        if t.get("start"):
            times.setdefault(f'{t["start"]}~{t.get("end") or ""}', []).append(d)
        elif len(d) == 1 and "정기" in (r.get("description") or ""):
            off.append(d)
    usual = max(times, key=lambda k: len(times[k])) if times else ""
    return usual, "".join(sorted(set(off), key="월화수목금토일".index))


def _price(v):
    if isinstance(v, dict):
        v = v.get("displayText")
    v = str(v or "").strip()
    return f"{int(v):,}원" if v.isdigit() else v


def parse(html):
    """화면에 딸려 온 가게 기록 하나. 없으면 None."""
    for state in _states(html):
        base = next((v for k, v in state.items() if k.startswith("PlaceDetailBase:") and isinstance(v, dict)), None)
        if not base or not base.get("name"):
            continue
        detail = next((v for k, v in (state.get("ROOT_QUERY") or {}).items()
                       if k.startswith("placeDetail(") and isinstance(v, dict) and len(v) > 3), {})
        home = detail.get("homepages") or {}
        links = [x.get("url") for x in [home.get("repr")] + (home.get("etc") or []) if isinstance(x, dict) and x.get("url")]
        menus = [{"name": v["name"], "price": _price(v.get("price"))} for k, v in state.items()
                 if re.match(r"(PlaceMenuItem|Menu):", k) and isinstance(v, dict) and v.get("name")]
        usual, off = _hours(detail)
        whole = lambda v: int(re.sub(r"\D", "", str(v)) or 0) if v is not None else None
        return {
            "id": str(base.get("id") or ""), "name": base["name"], "category": base.get("category") or "",
            "address": base.get("roadAddress") or base.get("address") or "",
            "road": re.sub(r"\s+", " ", base.get("road") or "").strip(),
            "station": next((s.get("typeDesc") for s in detail.get("subwayStations") or [] if isinstance(s, dict)), ""),
            "has": base.get("conveniences") or [],
            "reviews": whole(base.get("visitorReviewsTotal")), "blogs": whole(base.get("cafeBlogReviewsTotal")),
            "fresh": bool(detail.get("newOpening")),
            "insta": next((account(u) for u in links if account(u)), ""),
            "links": links, "menus": menus[:20], "hours": usual, "off": off,
            "say": re.sub(r"\s+", " ", detail.get("description") or "").strip()[:400],
        }
    return None


_lock, _next, id_blocked = threading.Lock(), [0.0], []


def by_id(place_id, gap=4.0):
    """가게 쪽은 1분에 마흔 번 남짓이면 막는다(2026-12-26). 그래서 여러 갈래로 불러도 4초에 한 번만 열고,
    한 번 막히면 그 회차에는 더 두드리지 않는다. 검색(by_name)은 따로라서 계속 쓸 수 있다."""
    if id_blocked:
        return None
    with _lock:
        wait = _next[0] - time.time()
        _next[0] = max(time.time(), _next[0]) + gap
    if wait > 0:
        time.sleep(wait)
    try:
        return parse(fetch(f"https://pcmap.place.naver.com/place/{place_id}/home"))
    except Blocked as e:
        id_blocked.append(e)
        return None


ROAD = re.compile(r"([가-힣0-9]+(?:로|길))\s?(\d+(?:-\d+)?)")


def same_spot(a, b):
    """도로 이름과 번호가 같은가. 둘 중 하나라도 도로명 주소가 없으면 None(모름)."""
    x, y = ROAD.search(a or ""), ROAD.search(b or "")
    return None if not (x and y) else (x.group(1), x.group(2)) == (y.group(1), y.group(2))


def _listed(html):
    """검색이 여러 곳을 보여 줄 때 그 목록: [(번호, 이름, 도로명 주소)]"""
    for state in _states(html):
        for k, v in state.items():
            if k.startswith("PlaceListBusinessesItem:") and isinstance(v, dict) and v.get("id"):
                yield str(v["id"]), v.get("normalizedName") or "", v.get("fullAddress") or v.get("roadAddress") or ""


def _flat(s):
    return re.sub(r"[^0-9a-z가-힣]", "", str(s or "").lower())


GENERIC = {"카페", "커피", "식당", "주점", "포차", "호프", "베이커리", "이자카야", "스시", "초밥", "치킨", "피자", "김밥", "분식", "국수", "반찬", "서울", "더", "the"}


def _alike(a, b):
    x, y = _flat(a), _flat(b)
    if not x or not y or bool(re.search("[가-힣]", x)) != bool(re.search("[가-힣]", y)):
        return None                          # 한글과 영어는 글자로 견줄 수 없다
    if x == y or min(len(x), len(y)) >= 3 and (x in y or y in x):
        return True
    words = lambda s: [w for w in map(_flat, s.split()) if w and w not in GENERIC and not (w.endswith("점") and len(s.split()) > 1)]
    u, v = words(a), words(b)
    one, two = "".join(u), "".join(v)
    return bool(one and two) and (one == two or len(one) >= 2 and one in v or len(two) >= 2 and two in u)


def alike(a, b):
    """같은 가게의 이름으로 볼 수 있는가. 지점 이름과 '카페' 같은 말은 빼고 견준다. 글자가 달라 못 견주면 None.
    한 건물에 이름이 비슷한 다른 가게가 있다: 광화문 D타워의 빵집 폴에 폴 바셋의 계정이 달려 있었다(2026-12-27)."""
    def forms(s):                            # '몬(MOHN)'은 몬으로도 MOHN으로도 본다
        s = str(s or "").lower().replace("까페", "카페").replace("cafe", "카페 ").replace("coffee", "커피")
        return [f for f in [re.sub(r"[(（].*?(?:[)）]|$)", " ", s), *re.findall(r"[(（](.*?)(?:[)）]|$)", s)] if _flat(f)]
    got = [_alike(x, y) for x in forms(a) for y in forms(b)]
    return True if True in got else False if False in got else None


def _core(s):
    """이름의 알맹이. 괄호, 지점 이름, '혼술바'나 '커피' 같은 말은 떼고, 한글이 있으면 한글만 남긴다."""
    s = re.sub(r"[(（].*?(?:[)）]|$)", " ", str(s or "").lower())
    words = [w for w in map(_flat, s.split()) if w and w not in GENERIC and not (w.endswith("점") and len(s.split()) > 1)]
    s = "".join(words).replace("혼술바", "")
    s = re.sub("[^가-힣]", "", s) or s
    return re.sub("(커피|카페)$", "", s) if len(s) > 3 else s


def _step(a, b):
    """한 글자만 다르거나 빠졌는가(퍼앤펍과 퍼엔펍, 루칵투스와 르칵투스)."""
    if len(a) > len(b):
        a, b = b, a
    i = next((i for i, c in enumerate(a) if c != b[i]), len(a))
    return a[i + 1:] == b[i + 1:] if len(a) == len(b) else len(b) - len(a) == 1 and a[i:] == b[i + 1:]


FOOD = re.compile("떡볶이|밥|국수|면관|면옥|탕|치킨|통닭|피자|버거|포차|호프|펍|주점|식당|키친|빵|제과|초밥|족발|보쌈|곱창|갈비|고기|구이|반찬|분식")
NOT_FOOD = re.compile("건설|약국|의원|병원|부동산|학원|미용|네일|세탁|법무|세무|모텔|호텔")


def close(a, b):
    """도로명 주소까지 같은 두 이름이 한 가게인가. 이때는 말의 순서나 한두 글자 차이를 봐준다.
    '고도혼술바'와 '혼술바 고도', '푸가커피'와 '푸가'를 다른 가게로 보고 맞는 계정 열한 개를 지운 적이 있다(2026-12-27)."""
    got = alike(a, b)
    if got is not False:
        return got
    x, y = sorted((_core(a), _core(b)), key=len)
    if not x or bool(re.search("[가-힣]", x)) != bool(re.search("[가-힣]", y)):
        return False
    if bool(NOT_FOOD.search(x)) != bool(NOT_FOOD.search(y)):
        return False                         # 보림과 보림한약국
    letters = iter(y)
    return bool(x == y or y.startswith(x) and (len(x) >= 3 or len(x) == 2 and FOOD.search(y[2:]))      # 감탄과 감탄떡볶이
                or len(x) >= 4 and all(c in letters for c in x)          # 엉터리(김치달인)큰손보쌈
                or len(x) >= 3 and _step(x, y) and (len(x) >= 4 or x[0] == y[0]))


def by_name(query, address="", name=""):
    """주소를 알면 도로명 주소가 같고 이름도 닮은 곳만, 모르면 이름이 똑같은 곳이 하나일 때만 믿는다."""
    html = fetch("https://search.naver.com/search.naver?query=" + urllib.parse.quote(query))
    got = parse(html)
    if got:
        at = same_spot(got["address"], address) if address else None
        gu = re.search(r"[가-힣]+구\b", address)
        if at is None and gu and gu[0] not in got["address"]:
            return None                      # 도로명을 못 견주면 구라도 같아야 한다. 다른 동네의 같은 이름일 수 있다
        ok = (close if at else alike)(name, got["name"]) if name else True
        return got if at is not False and (ok or at and ok is None) else None
    rows = list(_listed(html))
    if address:
        hit = [r for r in rows if same_spot(r[2], address)]
        if name:
            hit = [r for r in hit if alike(name, r[1])] or [r for r in hit if close(name, r[1])] or [r for r in hit if alike(name, r[1]) is None]
            hit = [r for r in hit if _flat(r[1]) == _flat(name)] or hit
    else:
        hit = [r for r in rows if _flat(r[1]) == _flat(name)] if name else []
    return by_id(hit[0][0]) if len(hit) == 1 else None
