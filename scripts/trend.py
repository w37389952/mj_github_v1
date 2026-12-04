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
BATCH = 40
MODEL = "HCX-005"
CLOVA_KEY = os.environ.get("CLOVA_STUDIO_KEY", "").strip()
CLOVA_URL = f"https://clovastudio.stream.ntruss.com/v3/chat-completions/{MODEL}"
SPENT = {"prompt": 0, "completion": 0, "calls": 0}

SYSTEM = """너는 서울 카페·맛집 블로그 글 목록에서 메뉴와 컨셉을 뽑는다.
글 제목과 요약에 실제로 나온 말만 쓴다. 가게 이름, 동네 이름, '맛집·카페·신상·오픈' 같은 흔한 말은 빼라.
JSON 하나만 내놓는다."""

ASK = """아래 글마다 번호를 붙였다. 전체에서 나온 메뉴(예: 소금빵, 말차라떼, 마라탕)와
컨셉(예: 반려견 동반, 루프탑, 통창뷰, LP바, 팝업)을 뽑아 이 꼴로만 답하라.
{"메뉴": {"말": 나온 글 수, ...}, "컨셉": {"말": 나온 글 수, ...}}

"""


def clova(text):
    if not CLOVA_KEY or date.today() > STOP_AFTER:
        return None
    if SPENT["prompt"] + SPENT["completion"] + len(text) // 2 + 800 > TOKEN_BUDGET:
        return None
    body = json.dumps({
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": ASK + text}],
        "maxTokens": 800, "temperature": 0.1,
    }).encode()
    req = urllib.request.Request(CLOVA_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {CLOVA_KEY}", "Content-Type": "application/json",
        "X-NCP-CLOVASTUDIO-REQUEST-ID": uuid.uuid4().hex,
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            got = json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        print(f"  HCX 오류 {exc.code}: {exc.read().decode('utf-8', 'replace')[:200]}", file=sys.stderr)
        if exc.code in (401, 403):
            raise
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
    menus, concepts = {}, {}
    for i in range(0, len(posts), BATCH):
        chunk = posts[i:i + BATCH]
        text = "\n".join(f"{n + 1}. {p.get('title', '')} — {p.get('description', '')[:120]}"
                         for n, p in enumerate(chunk))
        got = clova(text)
        if got is None:
            if SPENT["calls"]:
                print("토큰 상한이나 오류로 멈춥니다.")
            break
        for src, dst in ((got.get("메뉴") or {}, menus), (got.get("컨셉") or {}, concepts)):
            for word, n in src.items():
                try:
                    dst[word] = dst.get(word, 0) + int(n)
                except (TypeError, ValueError):
                    dst[word] = dst.get(word, 0) + 1

    def top(d):
        rows = []
        for word, n in sorted(d.items(), key=lambda kv: -kv[1])[:40]:
            t = themes.get(word) or {}
            rows.append({"word": word, "posts": n, "demand": t.get("demand"), "trend": t.get("trend")})
        return rows

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    summary = {"generatedAt": now, "posts": len(posts), "model": MODEL,
               "note": "posts는 신상 글 몇 편에 나왔는지, demand는 검색 관심도(성수동 카페=100), trend는 석 달 새 몇 배인지",
               "menus": top(menus), "concepts": top(concepts)}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log_path = OUT / "usage.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    won = SPENT["prompt"] * 1.25 / 1000 + SPENT["completion"] * 5 / 1000
    log.append({"at": now, "model": MODEL, "calls": SPENT["calls"], "promptTokens": SPENT["prompt"],
                "completionTokens": SPENT["completion"], "wonGuess": round(won, 1), "budget": TOKEN_BUDGET})
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"글 {len(posts)}편 · HCX {SPENT['calls']}회 · 약 {won:,.0f}원(어림)")


if __name__ == "__main__":
    main()
