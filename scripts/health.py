"""밤 수집 결과에 구멍이 없는지 살펴 data/health.json에 남긴다.

2026-11에 서울시 일반음식점 목록이 3주 멈췄는데 아무 경고도 없었다. 하루 45곳씩
들어오던 것이 0곳이 됐는데도 수집은 '성공'으로 끝났기 때문이다. 그래서 매일 밤
아래를 확인한다.

  빈칸   영업일인데 인허가 건수가 평소의 30%도 안 되는 날이 이어진다
  멈춤   가장 최근 인허가일이 며칠째 앞으로 안 나간다
  페이지 서울시 목록에서 끝내 못 받은 페이지가 있다
  출처   전국 API가 키 오류·한도 초과로 막혔다

출처마다(서울시·전국) 따로 보고, 합친 목록으로도 본다.
  - 한 출처만 비고 합친 목록은 멀쩡하면 '메움(fixed)' — 사용자에게 알리기만 한다.
  - 합친 목록도 비면 '열림(open)' — 경고를 띄운다. 다음 밤 수집 때 다시 본다.
    막힌 문제(멈춤·출처·페이지)가 사흘째 그대로면 alert.py가 장기 문제로 따로 알린다.

원본은 신고 이틀 뒤에 실리고 주말이 끼면 더 늦다. 그래서 최근 LAG_DAYS일은 보지 않는다.
"""

import statistics
from datetime import date, datetime, timedelta, timezone

LAG_DAYS = 5         # 이보다 최근 날짜는 아직 덜 들어왔을 수 있어 보지 않는다
LOW_RATIO = 0.3      # 평소의 이 비율도 안 되면 빈칸이다
MIN_BASE = 3         # 평소 하루 이보다 적은 영업 종류는 날짜 단위로 보지 않는다

SOURCE_LABEL = {"union": "합친 목록", "seoul": "서울시 자료", "national": "전국 자료"}
CATEGORY_LABEL = {
    "일반음식점": "일반음식점", "휴게음식점": "휴게음식점",
    "제과점영업": "제과점", "즉석판매제조가공업": "즉석판매",
}


def _md(iso):
    return f"{int(iso[5:7])}/{int(iso[8:10])}"


def _span(a, b):
    return _md(a) if a == b else f"{_md(a)}~{_md(b)}"


def _union_counts(opened):
    out = {}
    for p in opened:
        day = p.get("licenseDate")
        if day:
            by_day = out.setdefault(p["category"], {})
            by_day[day] = by_day.get(day, 0) + 1
    return out


def _business_days(first, last, sources):
    """주말과 공휴일을 뺀 날. 공휴일은 모든 출처·모든 영업 종류가 거의 0인 평일로 본다
    (추석·한글날 같은 날은 신고 자체가 없다). 한 출처만 0이면 공휴일이 아니라 빈칸이다."""
    days = []
    d = first
    while d <= last:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    if not days:
        return []

    def totals(counts):
        return {day: sum(c.get(day, 0) for c in counts.values()) for day in days}

    per_source = [totals(c) for c in sources if c]
    keep = []
    for day in days:
        busy = False
        for t in per_source:
            med = statistics.median(t.values()) or 0
            if med and t[day] >= 0.25 * med:
                busy = True
                break
        if busy:
            keep.append(day)
    return keep


def _runs(days, flagged):
    """영업일 순서에서 이어진 빈칸을 묶는다."""
    runs, cur = [], []
    for day in days:
        if day in flagged:
            cur.append(day)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def check(today, cutoff, opened, counts, unresolved_pages, national, dropped, excluded):
    union = _union_counts(opened)
    last = today - timedelta(days=LAG_DAYS)
    # 곧 목록에서 빠질 맨 앞 2주는 보지 않는다. 손쓸 것도 없고 헛경고만 낸다.
    first = cutoff + timedelta(days=14)
    nat_on = bool((national or {}).get("enabled"))
    sources = {"union": union, "seoul": counts.get("seoul", {})}
    if nat_on:
        sources["national"] = counts.get("national", {})
    nat_broken = {e.get("category") for e in (national or {}).get("errors", [])}
    healthy = {k: v for k, v in sources.items()
               if k != "national" or any(any(c.values()) for c in v.values())}
    biz = _business_days(first, last, list(healthy.values()))

    problems = []
    union_low = {}

    for category in CATEGORY_LABEL:
        u = union.get(category, {})
        base_vals = [u.get(day, 0) for day in biz]
        if not base_vals:
            continue
        # 평소 건수는 합친 목록으로 잰다. 빈칸이 난 출처로 재면 평소 자체가 낮아진다.
        base = statistics.median(base_vals)
        for source in ("union", "seoul", "national"):
            if source not in sources:
                continue
            c = sources[source].get(category, {})
            label = f"{SOURCE_LABEL[source]} {CATEGORY_LABEL[category]}"
            if source == "national" and category in nat_broken:
                continue            # 받기 자체가 막힌 것은 아래 '출처' 경고 한 줄로 알린다
            if source == "national" and not any(c.values()):
                problems.append({
                    "level": "open", "kind": "source", "source": "national", "category": category,
                    "message": (f"{label}: 한 건도 안 왔어요. 활용신청이 안 됐거나 API가 막힌 것 같아요. "
                                "서울시 자료만으로 보여 주는 중이에요."),
                })
                continue

            if base >= MIN_BASE:
                limit = max(1, LOW_RATIO * base)
                flagged = {day for day in biz if c.get(day, 0) < limit}
                for run in _runs(biz, flagged):
                    got = sum(c.get(day, 0) for day in run)
                    if len(run) == 1 and (base < 15 or got >= 0.15 * base):
                        continue        # 하루 반짝 적은 날은 흔하다. 거의 0일 때만 본다
                    if source == "union":
                        union_low.setdefault(category, set()).update(run)
                        level = "open"
                    elif set(run) <= union_low.get(category, set()):
                        continue        # 합친 목록 빈칸으로 이미 올렸다
                    else:
                        level = "fixed"
                    problems.append({
                        "level": level, "kind": "gap", "source": source,
                        "category": category, "from": run[0], "to": run[-1],
                        "days": len(run), "expected": round(base * len(run)), "got": got,
                        "message": (f"{label}: {_span(run[0], run[-1])} 인허가가 {got}곳만 "
                                    f"들어왔어요(평소라면 약 {round(base * len(run))}곳). "
                                    + ("어느 출처에도 없어 빠진 채예요." if level == "open"
                                       else "다른 출처로 메웠어요.")),
                    })

            # 멈춤: 가장 최근 인허가일이 마지막 영업일보다 영업일로 이틀 넘게 뒤처졌다.
            if base >= MIN_BASE and biz:
                have = [day for day, n in c.items() if n and day <= last.isoformat()]
                latest = max(have) if have else ""
                behind = [day for day in biz if day > latest]
                if len(behind) >= 3:
                    union_latest = max([d for d, n in u.items() if n and d <= last.isoformat()] or [""])
                    union_ok = len([day for day in biz if day > union_latest]) < 3
                    level = "fixed" if source != "union" and union_ok else "open"
                    if not (source != "union" and not union_ok):
                        problems.append({
                            "level": level, "kind": "freeze", "source": source,
                            "category": category, "from": behind[0], "to": behind[-1],
                            "days": len(behind), "latest": latest,
                            "message": (f"{label}: 가장 최근 인허가가 {_md(latest) if latest else '없음'}에서 "
                                        f"멈췄어요(영업일 {len(behind)}일째). "
                                        + ("다른 출처로 메우는 중이에요." if level == "fixed"
                                           else "원본이 멈춘 것 같아요.")),
                        })

    if unresolved_pages:
        problems.append({
            "level": "open", "kind": "pages", "source": "seoul",
            "pages": unresolved_pages,
            "message": (f"서울시 자료에서 끝내 못 받은 묶음이 {len(unresolved_pages)}개 있어요"
                        f"(한 묶음 1,000건). 그 안의 새 가게가 빠졌을 수 있어요. 다음 밤 수집 때 다시 받아요."),
        })

    if nat_on:
        for err in national.get("errors", []):
            problems.append({
                "level": "open", "kind": "source", "source": "national",
                "category": err.get("category"),
                "message": f"전국 자료 {CATEGORY_LABEL.get(err.get('category'), '')} 받기 실패: {err.get('error', '')[:160]}",
            })
        failed = [(cat, f) for cat, st in national.get("services", {}).items()
                  for f in st.get("failedCodes", [])]
        if failed:
            problems.append({
                "level": "open", "kind": "source", "source": "national",
                "failed": [{"category": c, **f} for c, f in failed][:30],
                "message": f"전국 자료에서 못 받은 자치구 묶음이 {len(failed)}개 있어요. 다음 밤 수집 때 다시 받아요.",
            })

    recovered = {}
    for p in opened:
        r = p.get("recovered")
        if r:
            recovered[r["on"]] = recovered.get(r["on"], 0) + 1

    open_ = [p for p in problems if p["level"] == "open"]
    status = "alert" if open_ else ("warn" if problems else "ok")

    return {
        "checkedAt": today.isoformat(),
        "checkedThrough": last.isoformat(),
        "status": status,
        "problems": sorted(problems, key=lambda p: (p["level"] != "open", p.get("from", ""))),
        "nationalEnabled": nat_on,
        "national": national,
        "latest": {src: {cat: max([d for d, n in by.items() if n] or [""])
                         for cat, by in counts_by.items()}
                   for src, counts_by in sources.items()},
        "recovered": dict(sorted(recovered.items())),
        "dropped": dropped,
        "excluded": excluded,
    }


KST = timezone(timedelta(hours=9))
LATE_MIN = 5          # 평일 하루 인허가가 이보다 적으면 '아직 안 실렸다'로 본다(평소 40~75곳)
WEEKDAY = "월화수목금토일"


def late(opened, counts, now=None):
    """오늘 원본에 실렸어야 할 평일 인허가가 서울시·전국 어디에도 없는지 (2026-12-18).

    MJ: "이번에는 둘 다 안 올라왔다는 거지? 이런 날은 올라오는지 안 올라오는지 그날에 확인을 해줘야 할 것 같아."
    서울시 원본은 밤 22:17~22:48에 한 번 실리고, 그 밤에는 전날 인허가가 들어온다(12/16 밤 → 12/15 신고분).
    12/17 밤에는 12/16(수) 인허가가 두 출처 모두 비었다. 위 check()는 최근 5일을 보지 않으므로
    이런 날을 그날 알리지 못한다. 그래서 '가장 최근 밤에 실렸어야 할 날' 하나만 따로 본다.
    한 출처만 비고 다른 출처에 있으면 문제로 치지 않는다(합친 목록이 멀쩡하다).
    """
    now = (now or datetime.now(KST)).astimezone(KST)
    batch = now.replace(hour=22, minute=50, second=0, microsecond=0)
    if now < batch:
        batch -= timedelta(days=1)
    want = (batch - timedelta(days=1)).date()
    if want.weekday() >= 5:
        return None                      # 주말 신고는 원래 거의 없다
    key = want.isoformat()
    total = lambda by_cat: sum((by or {}).get(key, 0) for by in (by_cat or {}).values())
    union = total(_union_counts(opened))
    if union >= LATE_MIN:
        return None
    label = f"{_md(key)}({WEEKDAY[want.weekday()]})"
    return {
        "date": key,
        "label": label,
        "union": union,
        "seoul": total(counts.get("seoul")),
        "national": total(counts.get("national")),
        "firstSeenAt": now.isoformat(timespec="minutes"),
        "checks": [],
        "found": False,
        "message": (f"{label} 인허가가 서울시·전국 원본 모두에 아직 없어요. 원본이 늦는 날이에요"
                    "(공휴일이면 원래 없어요). 오늘 몇 번 더 확인하고, 들어오면 바로 받아요."),
    }


def print_report(report):
    icon = {"ok": "✅", "warn": "ℹ️", "alert": "⚠️"}[report["status"]]
    print(f"\n{icon} 건강 점검({report['checkedThrough']}까지): {report['status']}")
    if not report["nationalEnabled"]:
        print("  전국 자료가 꺼져 있어 서울시 자료만으로 봤어요.")
    for p in report["problems"]:
        print(f"  [{p['level']}] {p['message']}")
