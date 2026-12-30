"""요즘 뜨는 메뉴·컨셉 리포트 (2026-12, 네이버 클라우드 크레딧).

밤마다 모으는 남의 신상 글(data/blog.json, 제목+요약 1,800편 안팎)을 하이퍼클로바X에
40편씩 읽혀 메뉴·컨셉 말을 뽑는다. 센 값을 검색 관심도(data/keywords.json)와 견줘
'글이 많이 나오는 말'과 '사람들이 찾는 말'을 같이 본다. 글감 고르기용이다.

돈: 글만 읽으므로 한 회차 수백 원이다. TOKEN_BUDGET에 닿으면 멈추고, 12/28이 지나면 안 부른다.
저장소가 공개라 남의 글은 저장하지 않는다. 뽑은 말과 센 값만 남긴다.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "trend"
STOP_AFTER = date(2026, 12, 28)
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
TOKEN_BUDGET = int(_env("TREND_TOKEN_BUDGET", "400000"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import clova  # noqa: E402
TOKEN_BUDGET = min(TOKEN_BUDGET, clova.cap_tokens())    # 전체 상한(clova.py)을 넘지 않게
BATCH = 30
MODEL = "HCX-005"
CLOVA_KEY = os.environ.get("CLOVA_STUDIO_KEY", "").strip()
CLOVA_URL = f"https://clovastudio.stream.ntruss.com/v3/chat-completions/{MODEL}"
SPENT = {"prompt": 0, "completion": 0, "calls": 0, "budgetStop": False, "failed": 0}

SYSTEM = """너는 서울 카페·맛집 블로그 글 목록에서 메뉴와 컨셉을 뽑는다.
글 제목과 요약에 실제로 나온 말만 쓴다. 가게 이름, 동네 이름, '맛집·카페·신상·오픈' 같은 흔한 말은 빼라.
음식·음료·카페·식당·술집과 관계없는 글(미용, 숙박, 상담, 병원 등)은 건너뛴다.
JSON 하나만 내놓는다."""

ASK = """아래 글마다 번호를 붙였다. 전체에서 나온 메뉴(예: 소금빵, 말차라떼, 마라탕)와
컨셉(예: 반려견 동반, 루프탑, 통창뷰, LP바, 팝업)을 뽑아, 말마다 그 말이 나온 글 번호를 모두 적어
이 꼴로만 답하라.
{"메뉴": {"말": [글 번호, ...], ...}, "컨셉": {"말": [글 번호, ...], ...}}

"""


def clova(text):
    if not CLOVA_KEY or date.today() > STOP_AFTER:
        return None
    if SPENT["prompt"] + SPENT["completion"] + len(text) // 2 + 1500 > TOKEN_BUDGET:
        SPENT["budgetStop"] = True
        return None
    body = json.dumps({
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": ASK + text}],
        "maxTokens": 1500, "temperature": 0.1,
    }).encode()
    # 12/6 새벽 사진 분석·주제 지도와 같이 돌다 429(1분 한도 넘음)로 세 묶음을 잃었다. 쉬었다 다시 보낸다.
    for attempt in range(5):
        req = urllib.request.Request(CLOVA_URL, data=body, method="POST", headers={
            "Authorization": f"Bearer {CLOVA_KEY}", "Content-Type": "application/json",
            "X-NCP-CLOVASTUDIO-REQUEST-ID": uuid.uuid4().hex,
        })
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                got = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as exc:
            print(f"  HCX 오류 {exc.code}: {exc.read().decode('utf-8', 'replace')[:200]}", file=sys.stderr)
            if exc.code in (401, 403):
                raise
            if exc.code == 429 and attempt < 4:
                time.sleep(15 * (attempt + 1))
                continue
            return None
    else:
        return None
    result = got.get("result") or {}
    usage = result.get("usage") or {}
    SPENT["prompt"] += int(usage.get("promptTokens") or 0)
    SPENT["completion"] += int(usage.get("completionTokens") or 0)
    SPENT["calls"] += 1
    m = re.search(r"\{.*\}", (result.get("message") or {}).get("content") or "", re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    posts = json.loads((ROOT / "data" / "blog.json").read_text(encoding="utf-8")).get("posts", [])
    kw = json.loads((ROOT / "data" / "keywords.json").read_text(encoding="utf-8"))
    themes = {t["word"]: t for t in kw.get("themes", [])}
    # 12/5 첫 회차는 '나온 글 수'를 물었더니 모델이 글 번호(38, 37 …)를 수처럼 적어 순위가 엉터리였고,
    # 답 하나를 못 읽자 그 자리에서 멈춰 1,826편 중 480편만 봤다. 이제 글 번호 목록을 받아 직접 세고,
    # 못 읽은 묶음은 건너뛴다(세 번 연달아 못 읽으면 멈춘다).
    menus, concepts, forms = {}, {}, {}
    batches, streak = 0, 0
    for i in range(0, len(posts), BATCH):
        chunk = posts[i:i + BATCH]
        text = "\n".join(f"{n + 1}. {p.get('title', '')} — {p.get('description', '')[:120]}"
                         for n, p in enumerate(chunk))
        got = clova(text)
        if got is None:
            if SPENT["budgetStop"] or not CLOVA_KEY or date.today() > STOP_AFTER:
                print("토큰 상한이나 기한으로 멈춥니다.")
                break
            SPENT["failed"] += 1
            streak += 1
            if streak >= 3:
                print("세 묶음 연달아 못 읽어 멈춥니다.")
                break
            continue
        streak = 0
        batches += 1
        for src, dst in ((got.get("메뉴") or {}, menus), (got.get("컨셉") or {}, concepts)):
            if not isinstance(src, dict):
                continue
            for word, nums in src.items():
                word = str(word).strip()
                if not word:
                    continue
                key = re.sub(r"\s+", "", word)        # '머랭롤 케이크'와 '머랭롤케이크'는 같은 말
                forms.setdefault(key, word)
                if isinstance(nums, list):
                    # 묶음마다 번호가 1부터라 전체 번호(i + n)로 바꿔 같은 글을 한 번만 센다
                    ids = {i + int(str(n).strip()) for n in nums
                           if str(n).strip().isdigit() and 1 <= int(str(n).strip()) <= len(chunk)}
                else:
                    ids = {f"{i}:{word}"}             # 번호 없이 수만 적었으면 한 편으로만 센다
                dst.setdefault(key, set()).update(ids)
    menus = {forms[k]: len(v) for k, v in menus.items() if v}
    concepts = {forms[k]: len(v) for k, v in concepts.items() if v}

    def top(d):
        rows = []
        for word, n in sorted(d.items(), key=lambda kv: -kv[1])[:40]:
            t = themes.get(word) or {}
            rows.append({"word": word, "posts": n, "demand": t.get("demand"), "trend": t.get("trend")})
        return rows

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    summary = {"generatedAt": now, "posts": len(posts), "postsRead": min(len(posts), batches * BATCH),
               "model": MODEL,
               "note": "posts는 신상 글 몇 편에 나왔는지, demand는 검색 관심도(성수동 카페=100), trend는 석 달 새 몇 배인지",
               "menus": top(menus), "concepts": top(concepts)}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log_path = OUT / "usage.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    won = SPENT["prompt"] * 1.25 / 1000 + SPENT["completion"] * 5 / 1000
    log.append({"at": now, "model": MODEL, "calls": SPENT["calls"], "promptTokens": SPENT["prompt"],
                "completionTokens": SPENT["completion"], "wonGuess": round(won, 1), "budget": TOKEN_BUDGET,
                "batches": batches, "failedBatches": SPENT["failed"]})
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"글 {len(posts)}편 · HCX {SPENT['calls']}회 · 약 {won:,.0f}원(어림)")


if __name__ == "__main__":
    main()
