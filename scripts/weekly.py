"""이번 주 할 일 — 한 주 자료를 하이퍼클로바X가 읽고 갈 곳과 쓸 글을 정리한다 (2026-12-06, 매주 월요일, 크레딧).

읽는 자료(모두 저장소에 쌓인 결과, 공짜로 만든 것과 크레딧으로 만든 것이 섞여 있다)
  analysis/hotmenu/summary.json   찾아갈 메뉴: 찾는 사람, 뜨는 중, 들어갈 틈
  analysis/anatomy/summary.json   후기 칸 해부: 든 글과 못 든 글의 차이
  analysis/shops/cards.json       신상 가게 카드: 이번 주 새로 연 서울 가게, 대표 메뉴와 가격
쓰는 모델: HCX-007(생각하는 모델). 안 되면 HCX-005로.
결과: analysis/weekly/latest.json(분석 탭 맨 위 '이번 주 할 일')과 analysis/weekly/YYYY-MM-DD.json.
돈: 한 번에 수백 원. 상한·기한은 clova.py가 지킨다.
"""

import json
import os
import re
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402
import clova  # noqa: E402
from hotmenu import NOT_MENU  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "weekly"
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
BUDGET = float(_env("WEEKLY_BUDGET", "1500"))

SYSTEM = """너는 서울 카페·맛집 블로거의 한 주 계획을 짜 주는 도우미다. 블로거의 목표는 네이버 통합검색 후기 칸에 글이 뜨는 것이다.
주어진 자료에 있는 사실과 숫자만 쓴다. 숫자를 지어내지 않는다. 쉬운 우리말로, 한 문장은 짧게 쓴다.
답은 { 로 시작해서 } 로 끝나는 JSON 한 개다."""

ASK = """아래 자료를 읽고 이번 주 할 일을 JSON 한 개로만 답하라.
- 한줄: 이번 주 핵심 한 문장(40자 안팎)
- 갈곳: 이번 주에 찾아갈 신상 가게 3~5곳. [가게] 목록의 번호(S1 같은)만 고른다. 찾는 사람이 많거나 뜨는 메뉴를 파는 곳, 들어갈 틈이 있는 메뉴를 파는 곳을 먼저. 왜: 메뉴 이름과 근거 숫자를 넣어 한 문장
- 쓸글: 이번 주에 쓸 글 3개. 검색어는 [메뉴] 목록의 검색어에서 고른다. 제목: 그 검색어가 제목 앞쪽에 오는 예시 제목. 왜: 근거 숫자를 넣어 한 문장
- 쓰는법: [후기 칸 해부]에서 차이가 큰 것으로 글 쓰는 법 2~4개. 각 한 문장, 든 글과 못 든 글의 숫자를 넣는다. 해부 자료가 없으면 빈 목록
답 꼴:
{"한줄": "", "갈곳": [{"번호": "S1", "왜": ""}], "쓸글": [{"검색어": "", "제목": "", "왜": ""}], "쓰는법": [""]}

"""


def fmt_menu(hot):
    rows = []
    for r in (hot or {}).get("items", [])[:40]:
        if r.get("room") == "큰 블로그 판" or NOT_MENU.search(r.get("menu") or ""):
            continue
        bits = [f"검색어 '{r.get('query')}'", f"찾는 사람 {round(r['demand'])}" if r.get("demand") else "찾는 사람 모름"]
        if r.get("rising"):
            bits.append("뜨는 중")
        if r.get("trend") and r["trend"] >= 1.2:
            bits.append(f"석 달 새 {r['trend']:.1f}배")
        if r.get("week") and r["week"] >= 1.2:
            bits.append(f"지난주 {r['week']:.1f}배")
        if r.get("room"):
            bits.append(f"들어갈 틈: {r['room']}" + (f"(작은 블로그 {r['small']}/{r['known']})" if r.get("known") else ""))
        rows.append(f"- {r['menu']}: " + ", ".join(bits))
    return "\n".join(rows) or "(없음)"


def fmt_anatomy(an):
    if not an or not an.get("highlights"):
        return "(아직 자료가 적다)"
    c = an.get("compared", {})
    unit = lambda r, v: f"{v}%" if r["kind"] == "pct" else f"{v}"
    lines = [f"(든 글 {c.get('in')}편, 못 든 글 {c.get('out')}편을 견줌. 작은 블로그끼리: 든 글 {c.get('smallIn')}편, 못 든 글 {c.get('smallOut')}편)"]
    for r in an["highlights"]:
        s = f"- {r['label']}: 든 글 {unit(r, r['in'])}, 못 든 글 {unit(r, r['out'])}"
        if r.get("smallIn") is not None and r.get("smallOut") is not None:
            s += f" (작은 블로그끼리 {unit(r, r['smallIn'])} 대 {unit(r, r['smallOut'])})"
        lines.append(s)
    return "\n".join(lines)


def pick_shops(cards, hot):
    """이번 주 가게 후보: 지난 7일에 글이 나온 서울 가게. 찾아갈 메뉴를 파는 곳을 먼저."""
    shops = (cards or {}).get("shops", [])
    since = (clova.today_kst() - timedelta(days=7)).isoformat()
    menus = [r["menu"] for r in (hot or {}).get("items", [])[:40]
             if r.get("room") != "큰 블로그 판" and not NOT_MENU.search(r.get("menu") or "")]
    def hit(s):
        names = " ".join(m["name"] for m in s.get("menus", []))
        return next((m for m in menus if m.replace(" ", "") in names.replace(" ", "")), None)
    recent = [s for s in shops if (s.get("lastSeen") or "") >= since and s.get("menus")]
    first = [s for s in recent if hit(s)]
    rest = [s for s in recent if not hit(s)]
    return (first + rest)[:30], hit


def fmt_shops(shops, hit):
    rows = []
    for i, s in enumerate(shops, 1):
        menu = ", ".join(f"{m['name']}{' ' + m['price'] if m.get('price') else ''}" for m in s["menus"][:4])
        bits = [s.get("kind") or "", s.get("area") or "", s.get("open") or ""]
        if s.get("openDate"):
            bits.append(f"오픈일 {s['openDate']}")
        if s.get("waiting") == "있음":
            bits.append("웨이팅 있음")
        m = hit(s)
        rows.append(f"S{i}. {s['name']} ({' · '.join(b for b in bits if b)}) 메뉴: {menu}"
                    + (f" · 찾아갈 메뉴 '{m}'" if m else "") + (f" · {s['feature']}" if s.get("feature") else ""))
    return "\n".join(rows) or "(없음)"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    hot = anatomy.load_json(ROOT / "analysis" / "hotmenu" / "summary.json", {})
    an = anatomy.load_json(ROOT / "analysis" / "anatomy" / "summary.json", {})
    cards = anatomy.load_json(ROOT / "analysis" / "shops" / "cards.json", {})
    shops, hit = pick_shops(cards, hot)
    text = (f"[메뉴]\n{fmt_menu(hot)}\n\n[후기 칸 해부]\n{fmt_anatomy(an)}\n\n[가게]\n{fmt_shops(shops, hit)}\n")
    meter = clova.Meter("weekly", max(0.0, min(BUDGET, clova.cap_left())), model="HCX-007")
    content, status = clova.chat(meter, SYSTEM, ASK + text, model="HCX-007", max_tokens=6000,
                                 temperature=0.3, guess_won=60, thinking="medium")
    got = clova.parse_json(content) if status == "ok" else None
    used = "HCX-007"
    if got is None and not meter.stopped:
        meter.stopped = None
        content, status = clova.chat(meter, SYSTEM, ASK + text, model="HCX-005", max_tokens=1500,
                                     temperature=0.3, guess_won=20)
        got = clova.parse_json(content) if status == "ok" else None
        used = "HCX-005"
    if meter.calls:
        clova.append_usage(OUT / "usage.json", meter.entry(used=used, ok=bool(got)))
    if not got:
        print(f"이번 주 할 일을 못 만들었습니다 ({status}, {meter.last_error}).")
        return
    go = []
    for g in got.get("갈곳") or []:
        m = re.fullmatch(r"S(\d+)", str(g.get("번호", "")).strip())
        if m and 1 <= int(m.group(1)) <= len(shops):
            s = shops[int(m.group(1)) - 1]
            go.append({"name": s["name"], "area": s.get("area"), "kind": s.get("kind"), "open": s.get("open"),
                       "openDate": s.get("openDate"), "menus": s.get("menus", [])[:3],
                       "link": (s.get("posts") or [{}])[0].get("link"), "address": s.get("address"),
                       "why": str(g.get("왜", ""))[:120]})
    queries = {r.get("query") for r in (hot or {}).get("items", [])}
    write = [{"query": str(w.get("검색어", ""))[:30], "title": str(w.get("제목", ""))[:60], "why": str(w.get("왜", ""))[:120]}
             for w in got.get("쓸글") or [] if str(w.get("검색어", "")) in queries][:4]
    how = [str(x)[:140] for x in got.get("쓰는법") or [] if str(x).strip()][:4]
    result = {"generatedAt": anatomy.now_iso(), "week": clova.today_kst().isoformat(), "model": used,
              "headline": str(got.get("한줄", ""))[:80], "go": go, "write": write, "how": how,
              "basis": {"menus": len((hot or {}).get("items", [])), "shops": len(shops),
                        "compared": (an or {}).get("compared")}}
    body = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    (OUT / "latest.json").write_text(body, encoding="utf-8")
    (OUT / f"{result['week']}.json").write_text(body, encoding="utf-8")
    print(f"이번 주 할 일: 갈 곳 {len(go)} · 쓸 글 {len(write)} · 쓰는 법 {len(how)} · 약 {meter.spent:,.0f}원 ({used})")


if __name__ == "__main__":
    main()
