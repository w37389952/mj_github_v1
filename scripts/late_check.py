"""원본이 늦은 날, 그날 안에 몇 번 더 들어왔는지 본다 (2026-12-18, late-check.yml).

MJ: "이런 날은 올라오는지 안 올라오는지 그날에 좀 확인을 해줘야 할 것 같아."
밤 수집이 data/health.json의 late에 '실렸어야 할 평일이 서울시·전국 모두 비었다'고 남기면
collect.yml이 이 작업을 부른다. CHECKS번, WAIT분마다 전국 API에서 그날 뒤 서울 인허가 건수만 센다.
  - 들어왔으면: health.json에 남기고 밤 수집(collect.yml)을 바로 한 번 부르고 끝낸다.
  - 끝까지 없으면: 그렇게 남기고 끝낸다. 오늘 밤 서울시 원본(22:50)을 기다린다.
확인할 때마다 health.json을 올리고 사이트 배포를 불러, 사이트에 '마지막 확인 시각'이 보인다.
서울시 목록은 밤에만 실리므로 낮에는 전국 API만 본다. 호출은 한 번에 104번(4종 × 26곳).
"""

import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import national  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HEALTH = ROOT / "data" / "health.json"
KST = timezone(timedelta(hours=9))
CHECKS = int(os.environ.get("LATE_CHECKS", "5"))
WAIT = int(os.environ.get("LATE_WAIT_MIN", "70"))
FOUND_MIN = 5


def sh(*args, check=False):
    return subprocess.run(list(args), capture_output=True, text=True, check=check)


def save(health, note):
    HEALTH.write_text(json.dumps(health, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sh("git", "config", "user.name", "github-actions[bot]")
    sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    for _ in range(3):
        sh("git", "add", "data/health.json")
        sh("git", "commit", "-q", "-m", f"원본 늦음 확인: {note}")
        if sh("git", "pull", "--rebase", "--autostash", "-q", "origin", "main").returncode == 0 \
                and sh("git", "push", "-q").returncode == 0:
            sh("gh", "workflow", "run", "deploy.yml")
            return
        sh("git", "rebase", "--abort")
        time.sleep(5)
    print("health.json을 올리지 못했습니다.")


def main():
    if not national.enabled():
        print("전국 API 키가 없어 확인하지 않습니다.")
        return
    for i in range(1, CHECKS + 1):
        time.sleep(WAIT * 60)
        sh("git", "pull", "-q", "--rebase", "--autostash", "origin", "main")
        health = json.loads(HEALTH.read_text(encoding="utf-8"))
        late = health.get("late")
        if not late or late.get("found"):
            print("늦은 날이 없거나 이미 들어왔어요. 끝냅니다.")
            return
        day = date.fromisoformat(late["date"])
        try:
            n = sum(national.count_since(cat, day) for cat in national.SERVICES)
        except Exception as exc:  # noqa: BLE001
            print(f"{i}번째 확인 실패: {national._hide_key(str(exc))[:200]}")
            n = None
        now = datetime.now(KST).isoformat(timespec="minutes")
        late.setdefault("checks", []).append({"at": now, "national": n})
        if n is not None and n >= FOUND_MIN:
            late["found"] = True
            late["foundAt"] = now
            late["message"] = (f"{late['label']} 인허가가 {now[11:16]}에 전국 원본에 들어왔어요. "
                               "바로 다시 모으는 중이라 2~3시간 뒤 목록에 보여요.")
            save(health, f"{late['date']} 들어옴")
            sh("gh", "workflow", "run", "collect.yml")
            print(f"들어왔어요({n}건). 밤 수집을 불렀습니다.")
            return
        if i == CHECKS:
            late["message"] = (f"{late['label']} 인허가가 서울시·전국 원본 모두에 아직 없어요(오늘 {CHECKS}번 확인, "
                               f"마지막 {now[11:16]}). 원본이 늦는 날이에요. 오늘 밤 원본(22:50)이 들어오면 받아요.")
        save(health, f"{late['date']} {i}번째 확인")
        print(f"{i}번째 확인: 아직 없어요({n}건).")


if __name__ == "__main__":
    main()
