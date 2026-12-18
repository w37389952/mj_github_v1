"""어젯밤 수집이 실패했으면 딱 한 번 다시 돌린다 (retry.yml이 매일 05:30에 부른다).

사용자와 정한 규칙 (2026-12-04)
  - 실패하면 6시간 뒤 한 번만 다시. 그래도 안 되면 다음 날 밤 수집을 기다린다.
  - 몇 시간마다 들여다보지 않는다. 밀린 날은 다음에 한 번 성공할 때 한꺼번에 채워진다
    (수집은 매번 최근 90일을 통째로 받는다). 밀린 날 수만큼 여러 번 돌리지 않는다.
  - 이틀 넘게 계속 실패하는 것은 alert.py가 '장기 문제'로 따로 알린다.
"""

import json
import subprocess
from datetime import datetime, timedelta, timezone

BUSY = {"queued", "in_progress", "waiting", "requested", "pending"}
FAILED = {"failure", "timed_out", "startup_failure"}


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def _skipped(r):
    if r["status"] != "completed" or r["conclusion"] != "success":
        return False
    c = datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00"))
    u = datetime.fromisoformat(r["updatedAt"].replace("Z", "+00:00"))
    return u - c < timedelta(minutes=10)


def main():
    runs = json.loads(gh("run", "list", "--workflow", "collect.yml", "--limit", "15",
                         "--json", "status,conclusion,createdAt,updatedAt,event"))
    # 2026-12-18: 예비 예약 시각이 '이미 최신'으로 보고 1~2분 만에 끝낸 실행은 수집이 아니다. 뺀다.
    runs = [r for r in runs if not _skipped(r)]
    if not runs:
        print("수집 기록이 없어요.")
        return
    if any(r["status"] in BUSY for r in runs):
        print("수집이 돌고 있어요. 그대로 둡니다.")
        return
    last = runs[0]
    age = datetime.now(timezone.utc) - datetime.fromisoformat(last["createdAt"].replace("Z", "+00:00"))
    if age > timedelta(hours=30):
        # 밤 수집이 아예 안 돌았다(깃허브 예약이 빠지는 날이 드물게 있다). 한 번 돌린다.
        print("하루 넘게 수집이 안 돌았어요. 한 번 돌립니다.")
        gh("workflow", "run", "collect.yml")
        return
    if last["conclusion"] not in FAILED:
        print(f"어젯밤 수집은 '{last['conclusion']}'로 끝났어요. 할 일 없음.")
        return
    if last["event"] == "workflow_dispatch" or age > timedelta(hours=12):
        # 이미 한 번 다시 돌렸거나 오래된 실패다. 오늘 밤 수집을 기다린다.
        print("이미 다시 돌렸거나 오래된 실패예요. 오늘 밤 수집을 기다립니다.")
        return
    print("어젯밤 수집이 실패해서 한 번 다시 돌립니다.")
    gh("workflow", "run", "collect.yml")


if __name__ == "__main__":
    main()
