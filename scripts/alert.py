"""수집에 문제가 생기면 깃허브 이슈로 알린다.

서비스를 내기 전이라 문제를 아는 사람이 사용자 한 명뿐이다. 깃허브는 저장소
이슈가 열리거나 댓글이 달리면 주인에게 메일을 보낸다. 그래서 이슈를 알림 통로로 쓴다.
Claude 사용량과는 상관없이 깃허브 Actions 안에서 돈다.

  python scripts/alert.py              건강 점검(data/health.json) 결과를 알린다
  python scripts/alert.py failed       밤 수집이 중간에 실패했다고 알린다
  python scripts/alert.py rerun 이유   경고태세로 수집을 다시 돌렸다고 알린다

같은 문제를 매일 다시 알리지 않도록 이미 알린 것은 data/alert-state.json에 적어 둔다.
필요한 환경변수: GITHUB_TOKEN, GITHUB_REPOSITORY (Actions가 넣어 준다), OWNER(멘션할 아이디).
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEALTH = ROOT / "data" / "health.json"
STATE = ROOT / "data" / "alert-state.json"
KST = timezone(timedelta(hours=9))

TITLE_ALERT = "⚠ 신상 레이더 수집 경고"
TITLE_INFO = "ℹ 신상 레이더: 자료 빈칸을 메웠어요"
SITE = "https://w37389952.github.io/mj_github_v1/"


def api(method, path, body=None):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GITHUB_TOKEN/GITHUB_REPOSITORY가 없어 이슈 알림을 건너뜁니다.")
        return None
    url = f"https://api.github.com/repos/{repo}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "seoul-radar-alert",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return json.loads(raw) if raw else {}


def open_alert_issue():
    issues = api("GET", "/issues?state=open&creator=github-actions%5Bbot%5D&per_page=30") or []
    for it in issues:
        if it.get("title", "").startswith(TITLE_ALERT) and "pull_request" not in it:
            return it
    return None


def mention():
    owner = (os.environ.get("OWNER") or "").strip()
    return f"@{owner} " if owner else ""


def now_kst():
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M")


def sig(p):
    return "|".join(str(p.get(k, "")) for k in ("level", "kind", "source", "category", "from", "to"))


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"told": {}}


def save_state(state):
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def lines(problems):
    return "\n".join(f"- {'🔴' if p['level'] == 'open' else '🟢'} {p['message']}" for p in problems)


def from_health():
    health = json.loads(HEALTH.read_text(encoding="utf-8"))
    problems = health.get("problems", [])
    state = load_state()
    told = state.setdefault("told", {})
    today = health.get("checkedAt", "")
    new = [p for p in problems if sig(p) not in told]
    issue = open_alert_issue()

    if health["status"] == "alert":
        body = (f"{mention()}밤 수집({now_kst()})에서 빈 곳을 찾았어요.\n\n{lines(problems)}\n\n"
                + ("**경고태세**: 몇 시간마다 수집을 다시 돌려 볼게요. 채워지면 이 이슈에 알리고 닫아요.\n"
                   if health.get("rerun") else
                   "지난 날짜라 다시 돌려도 안 바뀌어요. 다른 출처가 채우면 알릴게요.\n")
                + f"\n🔴 빠진 채 · 🟢 다른 출처로 메움 · 사이트: {SITE}")
        if issue is None:
            api("POST", "/issues", {"title": f"{TITLE_ALERT} ({today})", "body": body})
            print("경고 이슈를 열었습니다.")
        elif new:
            api("POST", f"/issues/{issue['number']}/comments",
                {"body": f"{mention()}새로 찾은 문제예요.\n\n{lines(new)}"})
            print("경고 이슈에 새 문제를 덧붙였습니다.")
    else:
        fixed = [p for p in problems if p["level"] == "fixed"]
        if issue is not None:
            msg = f"{mention()}수집이 정상으로 돌아왔어요({now_kst()})."
            if fixed:
                msg += f"\n\n다른 출처로 메운 것:\n{lines(fixed)}"
            api("POST", f"/issues/{issue['number']}/comments", {"body": msg})
            api("PATCH", f"/issues/{issue['number']}", {"state": "closed"})
            print("경고 이슈를 닫았습니다.")
        elif new and fixed:
            # 사용자가 모르는 채 지나가지 않게, 메운 것도 한 번은 알린다(열었다 바로 닫음).
            made = api("POST", "/issues", {
                "title": f"{TITLE_INFO} ({today})",
                "body": (f"{mention()}한 출처가 비었지만 다른 출처로 메웠어요. "
                         f"따로 하실 일은 없어요.\n\n{lines(fixed)}\n\n"
                         f"되찾은 가게는 사이트의 '놓쳤다가 되찾은 곳'에서 볼 수 있어요: {SITE}"),
            })
            if made:
                api("PATCH", f"/issues/{made['number']}", {"state": "closed"})
            print("메운 빈칸을 알렸습니다.")

    # 지금 문제는 알린 것으로 적고, 한 달 넘게 안 보인 것은 잊는다.
    for p in problems:
        told.setdefault(sig(p), today)
    keep = {s: d for s, d in told.items()
            if any(sig(p) == s for p in problems) or d >= _days_ago(today, 30)}
    state["told"] = keep
    save_state(state)


def _days_ago(iso, n):
    try:
        return (datetime.fromisoformat(iso) - timedelta(days=n)).date().isoformat()
    except ValueError:
        return ""


def failed():
    run = os.environ.get("RUN_URL", "")
    body = (f"{mention()}밤 수집이 중간에 실패했어요({now_kst()}). 어제 자료는 그대로 남아 있어요.\n\n"
            f"**경고태세**: 1시간 안에 다시 돌려요(하루 최대 4번). 실행 기록: {run}")
    issue = open_alert_issue()
    if issue is None:
        api("POST", "/issues", {"title": f"{TITLE_ALERT} (수집 실패)", "body": body})
    else:
        api("POST", f"/issues/{issue['number']}/comments", {"body": body})
    print("수집 실패를 알렸습니다.")


def rerun(reason):
    issue = open_alert_issue()
    body = f"🔁 경고태세: {reason} → 수집을 다시 시작했어요({now_kst()})."
    if issue is None:
        api("POST", "/issues", {"title": f"{TITLE_ALERT} ({reason})", "body": f"{mention()}{body}"})
    else:
        api("POST", f"/issues/{issue['number']}/comments", {"body": body})


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "health"
    try:
        if mode == "failed":
            failed()
        elif mode == "rerun":
            rerun(" ".join(sys.argv[2:]) or "다시 수집")
        else:
            from_health()
    except Exception as exc:
        # 알림이 실패해도 수집 결과 커밋은 막지 않는다.
        print(f"알림을 보내지 못했습니다: {exc}", file=sys.stderr)
