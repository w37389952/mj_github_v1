"""요즘 뜨는 말: 어제까지 7일을 그 전 7일과 견준다 (2026-12-30, 밤마다, 무료).

전에는 keywords.json의 달 단위 값(지난달이 그 앞달의 몇 배)을 보여 주었다. 그 값은 달이 바뀔 때만
달라져서, 12월 30일 화면에 11월에 뛴 말이 '12월 30일 기준'으로 적혀 있었다.

up    어제까지 7일이 그 전 7일의 몇 배인가
was   같은 것을 일주일 전에 쟀다면 몇 배였나. 날마다의 값을 받아 두 번 세므로 지난 기록이 없어도 된다.
late  마지막 사흘이 지난주 같은 요일 사흘의 몇 배인가. 크리스마스처럼 7일 안에 끝난 일은 up이 커도
      이미 식었다. 이 값으로 거른다.
monthly  한 달 검색 수(검색광고 키워드 도구). 너무 적게 찾는 말은 들쭉날쭉해서 '늘어난 말'에서 뺀다.

7일씩 묶으면 요일이 똑같이 들어가 주말 때문에 흔들리지 않는다. 결과: data/themes.json → 글쓰기 쪽.
"""

import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_keywords as ck  # noqa: E402
import naver  # noqa: E402
import searchad  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "themes.json"
KST = timezone(timedelta(hours=9))


def words_now(today):
    """늘 재는 말 + 이달의 철 말. 25일부터는 다음 달 말도 같이 재서 미리 보이게 한다."""
    months = [today.month] + ([today.month % 12 + 1] if today.day >= 25 else [])
    season = [w for m in months for w in ck.SEASONS.get(m, {}).get("themes", [])]
    return list(dict.fromkeys(ck.THEMES + season))


def ratio(series, last, n=7):
    """last까지 n일의 합 ÷ 일주일 앞 같은 요일 n일의 합. 빠진 날은 0(아무도 안 찾은 날)으로 친다."""
    total = lambda end: sum(series.get((end - timedelta(days=i)).isoformat(), 0) for i in range(n))
    before = total(last - timedelta(days=7))
    return round(total(last) / before, 2) if before else None


def main():
    if not naver.enabled():
        print("네이버 인증키가 없어 건너뜁니다.")
        return
    today = datetime.now(KST).date()
    words = words_now(today)
    start, end = today - timedelta(days=29), today - timedelta(days=1)
    days = {}
    for i in range(0, len(words), 5):
        days.update(naver.search_trend(words[i:i + 5], start.isoformat(), end.isoformat(), time_unit="date", dates=True))
        time.sleep(0.1)
    if len(days) < len(words) * .6:
        print(f"{len(words)}개 중 {len(days)}개만 받아 옛 파일을 그대로 둡니다.")
        return
    last = date.fromisoformat(max(d for s in days.values() for d in s))      # 어제 값이 아직 없으면 그저께까지
    monthly = searchad.stats(words, pause=0.15) if searchad.enabled() else {}
    rows = [{"word": w, "up": ratio(s, last), "was": ratio(s, last - timedelta(days=7)), "late": ratio(s, last, 3),
             "monthly": (monthly.get(w) or {}).get("monthly")} for w, s in days.items()]
    rows = sorted((r for r in rows if r["up"] is not None), key=lambda r: -r["up"])
    OUT.write_text(json.dumps({
        "generatedAt": datetime.now(KST).isoformat(timespec="seconds"),
        "until": last.isoformat(), "before": (last - timedelta(days=7)).isoformat(), "words": rows,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"주제어 {len(rows)}개 · {last}까지 · 검색 수를 아는 말 {sum(r['monthly'] is not None for r in rows)}개")
    for r in rows[:15]:
        print("  ", r)


if __name__ == "__main__":
    main()
