"""경고태세: 3시간마다 수집 상태를 보고, 문제가 있으면 수집을 다시 돌린다.

예전에는 밤 수집이 실패하거나 원본이 비어도 다음 날 밤까지 그대로 두었다.
이제는 아래 중 하나면 바로 다시 돌린다(watch.yml이 3시간마다 이 파일을 부른다).

  직전 수집이 실패했다                    → 30분 뒤부터 다시
  자료가 27시간 넘게 갱신되지 않았다       → 바로 다시
  최근 날짜에 빈칸·멈춤·못 받은 묶음이 있다 → 직전 수집 6시간 뒤 다시

하루에 손으로 돌린 것까지 합쳐 MAX_PER_DAY번을 넘기지 않는다. 원본이 몇 주씩 멈추면
몇 번을 다시 돌려도 안 채워지는데, 서울시 API를 계속 두드릴 이유는 없다.
아무 문제도 없으면 몇 초 만에 끝난다.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
MAX_PER_DAY = 4
BUSY = {"queued", "in_progress", "waiting", "requested", "pending"}
FAILED = {"failure", "timed_out", "startup_failure"}


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, check=True)
    return out.stdout


def parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def main():
    now = datetime.now(timezone.utc)
    runs = json.loads(gh("run", "list", "--workflow", "collect.yml", "--limit", "20",
                         "--json", "status,conclusion,createdAt,updatedAt,event"))
    if any(r["status"] in BUSY for r in runs):
        print("수집이 이미 돌고 있어요. 기다립니다.")
        return
    done = [r for r in runs if r["status"] == "completed"]
    last = done[0] if done else None
    today_kst = now.astimezone(KST).date()
    extra_today = sum(1 for r in runs if r["event"] == "workflow_dispatch"
                      and parse(r["createdAt"]).astimezone(KST).date() == today_kst)

    try:
        health = json.loads((ROOT / "data" / "health.json").read_text(encoding="utf-8"))
    except Exception:
        health = {}
    try:
        latest = json.loads((ROOT / "data" / "latest.json").read_text(encoding="utf-8"))
        generated = datetime.fromisoformat(latest["generatedAt"])
    except Exception:
        generated = None

    hours_since = (now - parse(last["updatedAt"])).total_seconds() / 3600 if last else 99
    reason = None
    if last and last["conclusion"] in FAILED and hours_since >= 0.5:
        reason = "직전 수집이 실패함"
    elif generated and (now - generated).total_seconds() > 27 * 3600:
        reason = "자료가 하루 넘게 갱신되지 않음"
    elif health.get("rerun") and hours_since >= 6:
        reason = "최근 날짜에 빈칸이 있음"

    if not reason:
        print(f"이상 없음 (건강 상태: {health.get('status', '모름')}).")
        return
    if extra_today >= MAX_PER_DAY:
        print(f"{reason}: 다시 돌려야 하지만 오늘 이미 {extra_today}번 돌렸어요. 다음 수집을 기다립니다.")
        return

    print(f"경고태세: {reason} → 수집을 다시 돌립니다.")
    gh("workflow", "run", "collect.yml")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "alert.py"), "rerun", reason], check=False)


if __name__ == "__main__":
    main()
