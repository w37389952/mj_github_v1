"""네이버 검색광고 키워드 도구 — 실제 월간 검색 수 (2026-12-14, 무료).

MJ: "데이터랩·검색광고 키워드를 써서 더 유의미한 결과를 내보자. 블랙키위는 안 써도 되겠구나."

검색어트렌드(데이터랩)는 기준 검색어 대비 '상대값'만 준다. 키워드 도구는 지난 30일
실제 검색 수를 PC·모바일로 나눠 주고, 광고 경쟁 정도와 연관 검색어도 준다.
광고비를 쓰지 않아도 API는 무료로 열린다(개인 광고주 계정이면 된다).

인증: GitHub Secrets 세 개. 키는 저장소나 대화에 적지 않는다.
  NAVER_AD_CUSTOMER_ID     광고 계정 번호(CUSTOMER_ID)
  NAVER_AD_ACCESS_LICENSE  엑세스 라이선스
  NAVER_AD_SECRET_KEY      비밀키
서명: base64(HMAC-SHA256(비밀키, "{밀리초}.GET./keywordstool"))
"""

import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.searchad.naver.com"
PATH = "/keywordstool"

CUSTOMER = os.environ.get("NAVER_AD_CUSTOMER_ID", "").strip()
LICENSE = os.environ.get("NAVER_AD_ACCESS_LICENSE", "").strip()
SECRET = os.environ.get("NAVER_AD_SECRET_KEY", "").strip()

# 마지막으로 실패한 까닭. 결과 파일에 남겨 Actions 로그를 안 열어도 보이게 한다.
last_error = ""


def enabled():
    return bool(CUSTOMER and LICENSE and SECRET)


def key(word):
    """키워드 도구는 띄어쓰기를 받지 않고, 돌려줄 때도 붙여서 준다."""
    return re.sub(r"\s+", "", word or "").upper()


def count(value):
    """'< 10'처럼 오는 값은 5로 친다(10 아래라는 뜻)."""
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value or "").replace(",", "").strip()
    if text.startswith("<"):
        return 5
    try:
        return int(float(text))
    except ValueError:
        return 0


def _headers():
    ts = str(int(time.time() * 1000))
    sign = hmac.new(SECRET.encode(), f"{ts}.GET.{PATH}".encode(), hashlib.sha256).digest()
    return {
        "X-Timestamp": ts,
        "X-API-KEY": LICENSE,
        "X-Customer": CUSTOMER,
        "X-Signature": base64.b64encode(sign).decode(),
        "Content-Type": "application/json; charset=UTF-8",
    }


def keyword_tool(hints, attempts=4):
    """힌트 검색어(다섯 개까지)와 그 연관 검색어의 지난 30일 수치를 받는다."""
    global last_error
    hints = [re.sub(r"\s+", "", h) for h in hints if h and h.strip()][:5]
    if not hints or not enabled():
        return []
    url = f"{BASE}{PATH}?" + urllib.parse.urlencode({"hintKeywords": ",".join(hints), "showDetail": "1"})
    delay = 2
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=_headers())
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8")).get("keywordList") or []
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:200]
            last_error = f"HTTP {exc.code}: {body}"
            if exc.code in (400, 401, 403):     # 키·서명이 틀렸거나 받지 않는 검색어
                return []
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt < attempts - 1:
            time.sleep(delay)
            delay *= 2
    return []


def row_of(item):
    pc, mo = count(item.get("monthlyPcQcCnt")), count(item.get("monthlyMobileQcCnt"))
    total = pc + mo
    return {
        "keyword": item.get("relKeyword"),
        "monthly": total,
        "pc": pc,
        "mobile": mo,
        "mobileShare": round(mo / total, 3) if total else None,
        "comp": item.get("compIdx"),            # 낮음·중간·높음 (광고 경쟁)
    }


def stats(words, pause=0.4):
    """검색어마다 지난 30일 수치. 다섯 개씩 묶어 부른다. 못 받은 것은 빠진다."""
    out = {}
    words = list(dict.fromkeys(w for w in words if w))
    for i in range(0, len(words), 5):
        batch = words[i:i + 5]
        want = {key(w): w for w in batch}
        for item in keyword_tool(batch):
            w = want.get(key(item.get("relKeyword")))
            if w and w not in out:
                out[w] = row_of(item)
        time.sleep(pause)
    return out


def family(word, areas=(), limit=4):
    """그 말을 품은 검색어를 모두 더한다 (2026-12-16).

    MJ: "ㅇㅇ동 (키워드)처럼 꼭 키워드만 검색하지 않는다고 해도 옆에 붙는 키워드들 있잖아. 그런 것도 다 포함된 건가?"
    키워드 도구의 한 달 검색 수는 그 말 그대로 친 것만 센다. '연남동머랭롤'·'머랭롤맛집'은 따로 센다.
    그래서 연관 검색어 가운데 그 말을 품은 것을 모두 더해 '붙여 찾은 것까지'를 만든다.
    도구가 돌려주는 연관 검색어 안에서만 더하므로 아주 드문 조합은 빠질 수 있다(실제보다 조금 적게 나온다).
    """
    me = key(word)
    if not me:
        return None
    rows = [row_of(i) for i in keyword_tool([word])]
    if not rows:
        return None
    seen, mine = set(), []
    for r in rows:
        k = key(r["keyword"])
        if me in k and k not in seen:
            seen.add(k)
            mine.append(r)
    own = next((r["monthly"] for r in mine if key(r["keyword"]) == me), 0)
    others = sorted((r for r in mine if key(r["keyword"]) != me), key=lambda r: -r["monthly"])
    area_keys = set()
    for a in list(areas) + ["서울"]:
        a = key(a)
        area_keys.add(a)
        if a.endswith("동") and len(a) >= 3:
            area_keys.add(a[:-1])                 # 연남동 → 연남
    def is_local(k):
        head = k[:k.find(me)]
        return bool(head) and (head in area_keys or re.fullmatch(r"[가-힣]{1,4}(동|역|길)", head) is not None)
    local = [r for r in others if is_local(key(r["keyword"]))]
    pick = lambda rs: [{"keyword": r["keyword"], "monthly": r["monthly"]} for r in rs[:limit]]
    return {
        "monthly": own + sum(r["monthly"] for r in others),
        "variants": len(others),
        "local": sum(r["monthly"] for r in local),
        "localTop": pick(local),
        "related": pick(others),
    }


def related(word, limit=4, must_contain=True):
    """연관 검색어 중 검색이 많은 것. 기본은 그 말을 품은 것만(‘소금빵’→‘성수소금빵’)."""
    me = key(word)
    rows = [row_of(i) for i in keyword_tool([word])]
    rows = [r for r in rows if key(r["keyword"]) != me and (not must_contain or me in key(r["keyword"]))]
    rows.sort(key=lambda r: -r["monthly"])
    return rows[:limit]
