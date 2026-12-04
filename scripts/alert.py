"""수집 상태를 사용자에게 알린다. 깃허브 Actions 안에서 돌고 Claude 사용량과는 상관없다.

알림은 두 층이다.
  1) 그날 문제   깃허브 이슈에 기록하고 사이트 경고 띠에 띄운다.
  2) 장기 문제   이틀 넘게 수집이 실패하거나, 막힌 문제가 사흘 넘게 안 풀리면
                 data/notice.json을 켠다. 그러면 현황판 레이더 방에 비상등이 켜지고,
                 사이트 맨 위에 빨간 띠가 뜨고, 사용자 PC의 알림창(tools/notice-popup.ps1)이 뜬다.
                 풀리면 저절로 꺼진다.

  python scripts/alert.py precheck   수집 전에 지난번 상태를 한 번 확인한다
  python scripts/alert.py            수집이 끝난 뒤 건강 점검(data/health.json)을 보고 알린다
  python scripts/alert.py failed     수집이 중간에 넘어졌다고 알린다
  python scripts/alert.py dashboard  notice.json에 맞춰 현황판 비상등을 켜거나 끈다

사용자와 정한 규칙 (2026-12-04)
  - 몇 시간마다 들여다보지 않는다. 수집 직전에 한 번 확인한다(precheck).
  - 실패하면 6시간 뒤 한 번만 다시 돌린다(retry.yml). 그래도 안 되면 다음 날 밤을 기다린다.
  - 밀린 날은 다음에 한 번 성공할 때 한꺼번에 채운다. 수집은 매번 최근 90일을 통째로 받는다.
  - 메일은 잘 안 본다. 그래서 이슈 멘션은 하지 않고, 장기 문제는 PC 알림창과 현황판으로 알린다.
"""

import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEALTH = ROOT / "data" / "health.json"
STATE = ROOT / "data" / "alert-state.json"
NOTICE = ROOT / "data" / "notice.json"
DASHBOARD = ROOT / "dashboard" / "data.json"
KST = timezone(timedelta(hours=9))

TITLE_ALERT = "⚠ 신상 레이더 수집 경고"
TITLE_INFO = "ℹ 신상 레이더: 자료 빈칸을 메웠어요"
SITE = "https://w37389952.github.io/mj_github_v1/"
PROJECT_ID = "radar"

FAIL_DAYS_LONG = 2     # 이만큼의 밤 연속 실패하면 장기 문제
STUCK_DAYS_LONG = 2    # 막힌 문제가 첫 발견 뒤 이만큼 지나도(= 사흘째 밤) 그대로면 장기 문제
STUCK_KINDS = ("source", "freeze", "pages")   # 지금 무언가 고장 나 있다는 뜻인 문제만 센다


# ── 날짜 ─────────────────────────────────────────────────────────────

def now_kst():
    return datetime.now(KST)


def collect_day():
    """이 실행이 '어느 밤 수집'인지. 23:30 밤 수집과 다음 날 아침 재시도(05:30에 시작해
    늦으면 8시쯤 끝난다)를 같은 날로 본다."""
    return (now_kst() - timedelta(hours=10)).date()


def stamp():
    return now_kst().strftime("%Y-%m-%d %H:%M")


def _date(iso):
    try:
        return date.fromisoformat(iso[:10])
    except (TypeError, ValueError):
        return None


# ── 상태 파일 ────────────────────────────────────────────────────────

def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_state():
    state = load_json(STATE, {})
    state.setdefault("told", {})
    state.setdefault("failDays", [])
    state.setdefault("openSince", {})
    return state


# ── 깃허브 이슈 (기록용. 멘션하지 않는다) ──────────────────────────────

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


def issue_safe(fn, *args):
    """이슈를 못 써도 장기 알림(notice.json)과 수집 커밋은 계속한다."""
    try:
        return fn(*args)
    except Exception as exc:
        print(f"이슈를 쓰지 못했습니다: {exc}", file=sys.stderr)
        return None


def open_alert_issue():
    issues = api("GET", "/issues?state=open&creator=github-actions%5Bbot%5D&per_page=30") or []
    for it in issues:
        if it.get("title", "").startswith(TITLE_ALERT) and "pull_request" not in it:
            return it
    return None


def post_alert(title_suffix, body, new_comment=None):
    issue = open_alert_issue()
    if issue is None:
        api("POST", "/issues", {"title": f"{TITLE_ALERT} ({title_suffix})", "body": body})
        print("경고 이슈를 열었습니다.")
    elif new_comment:
        api("POST", f"/issues/{issue['number']}/comments", {"body": new_comment})
        print("경고 이슈에 덧붙였습니다.")


def close_alert(msg):
    issue = open_alert_issue()
    if issue is not None:
        api("POST", f"/issues/{issue['number']}/comments", {"body": msg})
        api("PATCH", f"/issues/{issue['number']}", {"state": "closed"})
        print("경고 이슈를 닫았습니다.")
        return True
    return False


def post_info(today, body):
    made = api("POST", "/issues", {"title": f"{TITLE_INFO} ({today})", "body": body})
    if made:
        api("PATCH", f"/issues/{made['number']}", {"state": "closed"})


def sig(p):
    return "|".join(str(p.get(k, "")) for k in ("level", "kind", "source", "category", "from", "to"))


def lines(problems):
    return "\n".join(f"- {'🔴' if p['level'] == 'open' else '🟢'} {p['message']}" for p in problems)


# ── 장기 알림 (notice.json) ──────────────────────────────────────────

def set_notice(kind, since, days, title, message, run_url=""):
    old = load_json(NOTICE, {})
    notice = {
        "active": True,
        "kind": kind,
        "key": f"{kind}:{since}",     # 알림창은 key가 바뀌면 다시 뜬다(같은 문제는 하루 한 번까지)
        "since": since,
        "days": days,
        "title": title,
        "message": message,
        "site": SITE,
        "runUrl": run_url,
        "updatedAt": stamp(),
    }
    save_json(NOTICE, notice)
    if old.get("key") != notice["key"]:
        print(f"🚨 장기 문제 알림을 켭니다: {title}")
    return notice


def clear_notice(reason):
    old = load_json(NOTICE, {})
    if old.get("active"):
        print(f"장기 문제 알림을 끕니다: {reason}")
    save_json(NOTICE, {"active": False, "lastKind": old.get("kind") or old.get("lastKind", ""),
                       "clearedAt": stamp() if old.get("active") else old.get("clearedAt", ""),
                       "reason": reason if old.get("active") else old.get("reason", "")})


# ── 모드: precheck ───────────────────────────────────────────────────

def precheck():
    """밤 수집 직전에 한 번 본다. 따로 감시 작업을 돌리지 않는 대신 여기서 확인한다."""
    state = load_state()
    health = load_json(HEALTH, {})
    today = collect_day()
    last_ok = _date(state.get("lastOk", "")) or _date(health.get("checkedAt", ""))
    out = [f"## 수집 전 확인 ({stamp()})"]
    if last_ok:
        behind = (today - last_ok).days
        if behind <= 1:
            out.append(f"- 지난 수집 {last_ok:%m/%d} 성공. 평소대로 받습니다.")
        else:
            out.append(f"- 마지막 성공이 {last_ok:%m/%d}, {behind}일 전이에요. "
                       f"밀린 {behind - 1}일치는 이번 한 번에 같이 받습니다(최근 90일을 통째로 받으니 따로 돌리지 않아요).")
    else:
        out.append("- 지난 기록이 없어요. 처음부터 받습니다.")
    if state["failDays"]:
        out.append(f"- 실패했던 밤: {', '.join(state['failDays'])}")
    open_ = [p for p in health.get("problems", []) if p.get("level") == "open"]
    if open_:
        out.append(f"- 지난번에 열려 있던 문제 {len(open_)}개. 이번 수집 뒤 다시 봅니다:")
        out += [f"  - {p['message']}" for p in open_[:6]]
    notice = load_json(NOTICE, {})
    if notice.get("active"):
        out.append(f"- 🚨 장기 문제 알림 켜져 있음: {notice.get('title')}")
    text = "\n".join(out)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")


# ── 모드: health (수집 성공 뒤) ───────────────────────────────────────

def from_health():
    health = load_json(HEALTH, None)
    state = load_state()
    today = collect_day().isoformat()
    had_failures = list(state["failDays"])
    state["lastOk"] = today
    state["failDays"] = []

    if health is None:
        print("health.json이 없어 점검 알림을 건너뜁니다.")
        clear_notice("수집 성공")
        save_json(STATE, state)
        return

    problems = health.get("problems", [])
    told = state["told"]
    new = [p for p in problems if sig(p) not in told]
    open_ = [p for p in problems if p["level"] == "open"]
    fixed = [p for p in problems if p["level"] == "fixed"]

    # 막힌 문제가 언제부터였는지 센다. 사라진 것은 잊는다.
    since = state["openSince"]
    now_open = {sig(p): p for p in open_ if p["kind"] in STUCK_KINDS}
    for s in now_open:
        since.setdefault(s, today)
    for s in list(since):
        if s not in now_open:
            del since[s]
    stuck = [(since[s], p) for s, p in now_open.items()
             if (_date(today) - _date(since[s])).days >= STUCK_DAYS_LONG]

    back = (f"수집이 다시 됐어요({stamp()}). 실패했던 밤 {', '.join(had_failures)}의 몫까지 "
            "이번에 한꺼번에 받았어요.") if had_failures else ""

    if health["status"] == "alert":
        body = (f"밤 수집({stamp()})에서 빈 곳을 찾았어요.\n\n{lines(problems)}\n\n"
                "다음 밤 수집 때 다시 확인해요. 사흘 넘게 안 풀리면 현황판 비상등과 PC 알림창으로 알려요.\n"
                f"\n🔴 빠진 채 · 🟢 다른 출처로 메움 · 사이트: {SITE}")
        comment = "\n\n".join(x for x in (back, f"새로 찾은 문제예요.\n\n{lines(new)}" if new else "") if x)
        issue_safe(post_alert, health.get("checkedAt", today), body, comment or None)
    else:
        msg = back or f"수집이 정상으로 돌아왔어요({stamp()})."
        if fixed:
            msg += f"\n\n다른 출처로 메운 것:\n{lines(fixed)}"
        closed = issue_safe(close_alert, msg)
        if not closed and new and fixed:
            # 사용자가 모르는 채 지나가지 않게, 메운 것도 한 번은 기록한다(열었다 바로 닫음).
            issue_safe(post_info, today,
                       f"한 출처가 비었지만 다른 출처로 메웠어요. 따로 하실 일은 없어요.\n\n{lines(fixed)}\n\n"
                       f"되찾은 가게는 사이트의 '놓쳤다가 되찾은 곳'에서 볼 수 있어요: {SITE}")

    if stuck:
        first = min(d for d, _ in stuck)
        days = (_date(today) - _date(first)).days + 1
        set_notice("problem-stuck", first, days,
                   f"신상 레이더: 같은 문제가 {days}일째 안 풀려요",
                   " / ".join(p["message"] for _, p in stuck[:3]))
    else:
        clear_notice("수집 성공, 막힌 문제 없음")

    for p in problems:
        told.setdefault(sig(p), today)
    cutoff = (_date(today) - timedelta(days=30)).isoformat()
    state["told"] = {s: d for s, d in told.items()
                     if any(sig(p) == s for p in problems) or d >= cutoff}
    save_json(STATE, state)


# ── 모드: failed (수집이 넘어짐) ──────────────────────────────────────

def failed():
    state = load_state()
    today = collect_day().isoformat()
    run = os.environ.get("RUN_URL", "")
    retry = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if today not in state["failDays"]:
        state["failDays"].append(today)
    state["failDays"] = sorted(state["failDays"])[-14:]
    nights = len(state["failDays"])
    last_ok = state.get("lastOk", "")

    if retry:
        next_step = "다시 돌린 것도 실패했어요. 더 두드리지 않고 오늘 밤 수집을 기다려요."
    else:
        next_step = "6시간 뒤(05:30) 한 번만 다시 돌려요. 그래도 안 되면 다음 날 밤 수집을 기다려요."
    body = (f"수집이 중간에 실패했어요({stamp()}). 전에 받은 자료는 그대로 남아 있어요.\n\n"
            f"{next_step}\n밀린 날은 다음에 성공할 때 한꺼번에 채워져요.\n\n실행 기록: {run}")
    issue_safe(post_alert, "수집 실패", body, body)

    if nights >= FAIL_DAYS_LONG:
        set_notice("collect-failing", state["failDays"][0], nights,
                   f"신상 레이더: 수집이 {nights}일째 안 돼요",
                   (f"마지막 성공 {last_ok or '기록 없음'}. 매일 밤 다시 시도하고 있고, "
                    "성공하면 밀린 날까지 한 번에 채워요. 오래가면 Claude에게 실행 기록을 보여 주세요."),
                   run)
    save_json(STATE, state)
    print(f"수집 실패를 기록했습니다(연속 {nights}일째 밤).")


# ── 모드: dashboard (현황판 비상등) ───────────────────────────────────

def dashboard():
    """notice.json에 맞춰 현황판 레이더 방의 urgent를 켜거나 끈다. 다른 방은 건드리지 않는다."""
    if not DASHBOARD.exists():
        return
    raw = DASHBOARD.read_text(encoding="utf-8")
    data = json.loads(raw)
    notice = load_json(NOTICE, {})
    want = f"{notice.get('title', '수집 문제')} — 레이더 창에서 Claude에게 알려 주세요" if notice.get("active") else None
    changed = False
    for p in data.get("projects", []):
        if p.get("id") != PROJECT_ID:
            continue
        if want and p.get("urgent") != want:
            p["urgent"] = want
            changed = True
        elif not want and str(p.get("urgent", "")).startswith("신상 레이더:"):
            # 우리가 켠 비상등만 끈다. 사람이 직접 적은 urgent는 남긴다.
            del p["urgent"]
            changed = True
    if not changed:
        print("현황판 비상등: 바꿀 것 없음.")
        return
    tail = raw[len(raw.rstrip()):]
    DASHBOARD.write_text(json.dumps(data, ensure_ascii=False, indent=2) + tail, encoding="utf-8")
    print("현황판 비상등을 " + ("켰습니다." if want else "껐습니다."))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "health"
    try:
        {"precheck": precheck, "failed": failed, "dashboard": dashboard}.get(mode, from_health)()
    except Exception as exc:
        # 알림이 실패해도 수집 결과 커밋은 막지 않는다.
        print(f"알림 처리 중 문제: {exc}", file=sys.stderr)
