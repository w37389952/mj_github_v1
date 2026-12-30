"""하이퍼클로바X 부르기 + 크레딧 장부 (2026-12-06, 밤 작업들이 같이 쓴다).

크레딧은 하이퍼클로바X가 글·사진을 읽을 때만 준다. 긁기(통합검색·블로그 글 열기)는 공짜다.

돈 지키기
  - 장부: analysis/*/usage.json을 모두 더한 값이 '지금까지 쓴 돈'이다(어림, 콘솔 단가로 계산).
  - 전체 상한 TOTAL_CAP_WON(기본 18만 3천 원). 장부 + 이번 회차가 이 선에 닿으면 더 부르지 않는다.
    12/30에 콘솔 잔액은 약 2만 7천 원(쓴 돈 17만 3천 원), 장부는 16만 8천 원이었다. 장부가 실제보다 5천 원 적다.
    그래서 장부로 18만 3천 원이면 실제로는 18만 8천 원쯤이고, 1만 1천 원 넘게 남는다.
  - 2026-12-30(한국 날짜)이 지나면 부르지 않는다. 마지막 회차는 12/30 밤이다. 크레딧은 12/31에 끝나는데
    깎이는 것이 하루 늦게 잡혀서, 31일에 부르면 진짜 요금이 될 수 있다. 이 날짜를 뒤로 미루지 말 것.

속도 제한
  - 네이버는 1분에 받는 양을 넘으면 429(42901)로 거절한다. 하루 총량을 막는 게 아니다.
  - 거절당하면 모든 일꾼이 같이 쉬었다가(cooldown) 같은 요청을 다시 보낸다. 응답 머리의
    retry-after·x-ratelimit-* 값이 있으면 그만큼 쉬고, 없으면 10·20·40·80·120초.
  - 처음 받은 x-ratelimit-* 값은 usage.json에 남겨 실제 한도를 알 수 있게 한다.
"""

import base64
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
STOP_AFTER = date(2026, 12, 30)
CREDIT_WON = 200000
CAP_WON = float((os.environ.get("TOTAL_CAP_WON") or "").strip() or 183000)
KEY = os.environ.get("CLOVA_STUDIO_KEY", "").strip()
URL = "https://clovastudio.stream.ntruss.com/v3/chat-completions/{model}"
# 1천 토큰당 원(입력, 출력). HCX-005는 콘솔 청구로 맞춰 봤다(12/4). HCX-007은 같은 값으로 어림한다.
PRICES = {"HCX-005": (1.25, 5.0), "HCX-007": (1.25, 5.0), "HCX-DASH-002": (0.625, 2.5)}

_cool_lock = threading.Lock()
_cool_until = 0.0


def today_kst():
    return datetime.now(KST).date()


def nights_left():
    """오늘 밤을 포함해 12/30까지 남은 밤 수(0이면 더 쓰지 않는다)."""
    return max(0, (STOP_AFTER - today_kst()).days + 1)


def won(model, prompt, completion):
    pin, pout = PRICES.get(model, PRICES["HCX-005"])
    return (prompt * pin + completion * pout) / 1000


def spent_total(root=ROOT):
    """analysis/*/usage.json을 모두 더한 어림 금액. wonGuess가 없는 옛 기록은 토큰으로 계산한다."""
    total = 0.0
    for path in sorted((root / "analysis").glob("*/usage.json")):
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for e in log if isinstance(log, list) else []:
            if e.get("wonGuess") is not None:
                total += float(e["wonGuess"])
            else:
                total += won(e.get("model") or "HCX-005", int(e.get("promptTokens") or 0),
                             int(e.get("completionTokens") or 0))
    return total


def cap_left(root=ROOT):
    return CAP_WON - spent_total(root)


def cap_tokens(root=ROOT):
    """전체 상한까지 남은 돈을 토큰 수로(모두 출력 단가로 쳐서 넉넉히 적게). 예전 스크립트의 토큰 상한을 이 값으로 누른다."""
    return max(0, int(cap_left(root) / PRICES["HCX-005"][1] * 1000))


def append_usage(path, entry):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        log = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        log = []
    log.append(entry)
    path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


class Meter:
    """한 회차가 쓴 양. 여러 일꾼이 같이 쓰므로 잠금 안에서만 고친다."""

    def __init__(self, name, budget_won, model="HCX-005"):
        self.name, self.budget, self.model = name, float(budget_won), model
        self.prompt = self.completion = self.calls = self.errors = self.rate_limited = 0
        self.spent = 0.0
        self.stopped = None          # budget · date · nokey · auth
        self.last_error = None
        self.limits = {}
        self.lock = threading.Lock()
        self.t0 = time.time()

    def allow(self, guess_won):
        with self.lock:
            if self.stopped:
                return False
            if not KEY:
                self.stopped = "nokey"
            elif today_kst() > STOP_AFTER:
                self.stopped = "date"
            elif self.spent + guess_won > self.budget:
                self.stopped = "budget"
            return not self.stopped

    def add(self, model, p, c):
        with self.lock:
            self.prompt += p
            self.completion += c
            self.calls += 1
            self.spent += won(model, p, c)

    def entry(self, **extra):
        e = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": self.model,
             "calls": self.calls, "promptTokens": self.prompt, "completionTokens": self.completion,
             "wonGuess": round(self.spent, 1), "budgetWon": round(self.budget), "errors": self.errors,
             "rateLimited": self.rate_limited, "stopped": self.stopped,
             "minutes": round((time.time() - self.t0) / 60)}
        if self.last_error:
            e["lastError"] = self.last_error
        if self.limits:
            e["limits"] = self.limits
        e.update(extra)
        return e


def _parse_wait(headers):
    """429 응답 머리에서 쉴 초를 읽는다. 못 읽으면 None."""
    for k in ("retry-after", "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens", "x-ratelimit-reset"):
        v = (headers.get(k) or "").strip()
        if not v:
            continue
        try:
            n = float(v)
            if n > 1e9:                      # 절대 시각(초)
                n = n - time.time()
            elif n > 1e6:                    # 절대 시각(밀리초)일 수도
                n = n / 1000 - time.time()
            if 0 < n <= 600:
                return n
        except ValueError:
            pass
        m = re.fullmatch(r"(?:(\d+)m)?(?:([\d.]+)s)?(?:(\d+)ms)?", v)
        if m and any(m.groups()):
            n = int(m.group(1) or 0) * 60 + float(m.group(2) or 0) + int(m.group(3) or 0) / 1000
            if 0 < n <= 600:
                return n
    return None


def _cooldown(seconds):
    global _cool_until
    with _cool_lock:
        _cool_until = max(_cool_until, time.time() + seconds)


def _wait_cool():
    while True:
        with _cool_lock:
            wait = _cool_until - time.time()
        if wait <= 0:
            return
        time.sleep(min(wait, 30) + random.uniform(0, 1.5))


def image_part(jpeg):
    """사진 한 장. 12/5 시험에서 되는 방식(dataUri에 'data:image/jpeg;base64,' 붙여서)."""
    return {"type": "image_url", "dataUri": {"data": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}}


def chat(meter, system, user, model="HCX-005", max_tokens=800, temperature=0.1, guess_won=6.0,
         image=None, thinking=None):
    """한 번 부른다. 돌려주는 값: (답 글자 또는 None, 상태). 상태: ok · skip · error.

    image: JPEG 바이트(사진 한 장). thinking: HCX-007 생각 깊이(low·medium·high).
    """
    if not meter.allow(guess_won):
        return None, "skip"
    if image is not None:
        messages = [{"role": "system", "content": [{"type": "text", "text": system}]},
                    {"role": "user", "content": [image_part(image), {"type": "text", "text": user}]}]
    else:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    payload = {"messages": messages, "temperature": temperature, "topP": 0.8}
    if model == "HCX-007" and thinking:
        payload["thinking"] = {"effort": thinking}
        payload["maxCompletionTokens"] = max_tokens
    else:
        payload["maxTokens"] = max_tokens
    body = json.dumps(payload).encode()
    backoff = [10, 20, 40, 80, 120, 120]
    for attempt in range(len(backoff) + 1):
        _wait_cool()
        req = urllib.request.Request(URL.format(model=model), data=body, method="POST", headers={
            "Authorization": f"Bearer {KEY}", "Content-Type": "application/json",
            "X-NCP-CLOVASTUDIO-REQUEST-ID": uuid.uuid4().hex})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                got = json.loads(r.read().decode())
                if not meter.limits:
                    lim = {k: v for k, v in r.headers.items() if k.lower().startswith("x-ratelimit")}
                    if lim:
                        with meter.lock:
                            meter.limits = lim
            break
        except urllib.error.HTTPError as exc:
            msg = exc.read().decode("utf-8", "replace")[:300]
            with meter.lock:
                meter.errors += 1
                meter.last_error = f"{exc.code} {msg}"
            if exc.code == 429 and attempt < len(backoff):
                with meter.lock:
                    meter.rate_limited += 1
                hdr = {k.lower(): v for k, v in (exc.headers or {}).items()}
                _cooldown(_parse_wait(hdr) or backoff[attempt])
                continue
            print(f"  HCX 오류 {exc.code}: {msg[:200]}", file=sys.stderr)
            if exc.code in (401, 403):
                with meter.lock:
                    meter.stopped = "auth"
            return None, "error"
        except Exception as exc:
            with meter.lock:
                meter.errors += 1
                meter.last_error = f"연결 {exc}"[:300]
            if attempt < 2:
                time.sleep(5)
                continue
            return None, "error"
    else:
        return None, "error"
    result = got.get("result") or {}
    usage = result.get("usage") or {}
    meter.add(model, int(usage.get("promptTokens") or 0), int(usage.get("completionTokens") or 0))
    content = (result.get("message") or {}).get("content") or ""
    if isinstance(content, list):
        content = "".join(x.get("text", "") for x in content if isinstance(x, dict))
    return content, "ok"


def parse_json(content):
    """답에서 JSON 한 덩이를 꺼낸다. 앞뒤 말·```json 울타리가 있어도 받아 준다."""
    if not content:
        return None
    m = re.search(r"\{.*\}", content, re.S)
    if not m:
        return None
    try:
        got = json.loads(m.group(0))
        return got if isinstance(got, dict) else None
    except json.JSONDecodeError:
        return None
