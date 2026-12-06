"""신상 가게 카드 — 밤마다 모으는 신상 글을 하이퍼클로바X가 읽고 가게마다 카드로 (2026-12-06, 매일 밤, 크레딧).

밤 수집(data/blog.json)은 '오픈했어요·가오픈·신상카페' 같은 말로 찾은 남의 블로그 글이다. 제목·요약만 있어서
가게 이름도 실제 위치도 알기 어렵다. 그래서 글을 열어
  - 글에 붙은 지도(공짜): 가게 이름·주소·플레이스 번호
  - 하이퍼클로바X(HCX-005, 크레딧): 대표 메뉴와 가격, 가오픈·정식 오픈과 날짜, 영업시간, 웨이팅·예약·주차, 특징
을 뽑아 가게마다 한 장으로 묶는다. 같은 가게 글이 여럿이면 합친다.
분석 탭 '신상 가게 카드'와 '찾아갈 메뉴'(그 메뉴를 파는 신상 가게)가 읽는다.

돈: 글 한 편에 5원 안팎. 지도 주소가 서울 밖이거나 제목에 서울 밖 지명이 있으면 읽지 않는다.
읽은 글은 다시 읽지 않는다(posts.jsonl). 한 밤 상한 SHOPS_BUDGET(기본 1만 2천 원), 시간 SHOPS_MINUTES(70분).
저장소가 공개라 남의 글 본문·사진은 저장하지 않는다. 글 주소·제목과 뽑은 칸만 남긴다.
"""

import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from html import unescape as html_unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy  # noqa: E402  (글 열기·jsonl 도구를 같이 쓴다)
import clova  # noqa: E402
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "shops"
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
BUDGET = float(_env("SHOPS_BUDGET", "12000"))
TIME_LIMIT = float(_env("SHOPS_MINUTES", "70")) * 60
WORKERS = int(_env("WORKERS", "3"))
KEEP_DAYS = 30
NO_CLOVA = _env("NO_CLOVA", "0") == "1"
MY_BLOGS = {b.strip().lower() for b in _env("MY_BLOG_IDS", "").split(",") if b.strip()}
T0 = time.time()

NOT_SEOUL = re.compile(
    r"부산|대구|대전|광주|울산|인천|송도|수원|성남|분당|판교|일산|고양|파주|김포|부천|안양|범계|평촌|과천|용인|동탄|"
    r"화성|평택|천안|청주|세종|전주|강릉|속초|춘천|제주|경주|포항|창원|여수|순천|양평|가평|남양주|하남|의정부|"
    r"광안리|해운대|서면|센텀|도쿄|오사카|후쿠오카|교토|일본|대만|타이베이|홍콩|방콕|다낭|하노이|파리|뉴욕|런던")

# 밤 수집에는 '오픈' 말 때문에 누수 공사·아파트 분양 같은 글도 섞인다. 지도도 없고 제목에 먹을 곳 말도 없으면 읽지 않는다.
FOOD_RE = re.compile(r"카페|맛집|베이커리|빵|디저트|식당|술집|이자카야|브런치|커피|케이크|레스토랑|오마카세|라멘|파스타|버거|"
                     r"포차|와인|칵테일|베이글|도넛|젤라또|빙수|떡|분식|국밥|고기|갈비|횟집|초밥|스시|메뉴|비스트로|바|펍|"
                     r"찻집|티룸|다방|제과|쿠키|마카롱|피자|치킨|돈까스|우동|국수|냉면|마라|훠궈|타코|샌드위치|샐러드|와플")

SYSTEM = """너는 블로그 글에서 가게 정보를 뽑는다. 답은 언제나 { 로 시작해서 } 로 끝나는 JSON 한 개다.
설명 문장, 마크다운은 쓰지 않는다. 글에 나온 것만 쓰고, 없는 것은 빈칸이나 '모름'으로 둔다. 지어내지 않는다."""

ASK = """아래는 네이버 블로그 글 하나다. 칸을 채워 JSON 한 개로만 답하라.
가게글: 예, 아니오 (가게 한 곳을 직접 다녀온 글이면 예. 여러 곳 모음, 체험단 모집, 다른 주제면 아니오)
가게: 가게 이름(지점이 있으면 지점까지)
업종: 카페, 빵·디저트, 식당, 술집, 기타
동네: 서울이면 동이나 역 이름 하나(예: 연남동, 성수, 을지로), 서울 밖이면 시·군 이름
서울: 예, 아니오, 모름
메뉴: 대표 메뉴 최대 4개. 가격이 글에 없으면 빈칸
오픈: 가오픈, 정식 오픈, 곧 오픈, 오래된 가게, 모름
오픈일: 2026-12-01 꼴(글에 없으면 빈칸)
영업시간: 짧게(없으면 빈칸)
휴무: 짧게(없으면 빈칸)
웨이팅: 있음, 없음, 모름
예약: 가능, 불가, 모름
주차: 가능, 불가, 모름
특징: 이 가게만의 점 한 줄(20자 안팎)
사진포인트: 사진 찍기 좋은 자리나 메뉴 한 줄(15자 안팎, 없으면 빈칸)
답 예시(이 꼴 그대로, 값만 바꿔서):
{"가게글": "예", "가게": "모닝커피 연남점", "업종": "카페", "동네": "연남동", "서울": "예", "메뉴": [{"이름": "아인슈페너", "가격": "6,500원"}, {"이름": "소금빵", "가격": "3,800원"}], "오픈": "가오픈", "오픈일": "2026-12-01", "영업시간": "11:00~21:00", "휴무": "월요일", "웨이팅": "있음", "예약": "불가", "주차": "불가", "특징": "통창 너머 공원이 보이는 2층", "사진포인트": "창가 자리 노을"}

"""
TEXT_CHARS = 3000


def read_card(meter, title, text):
    user = ASK + f"제목: {title}\n본문: {text[:TEXT_CHARS]}"
    content, status = clova.chat(meter, SYSTEM, user, max_tokens=450, guess_won=6)
    got = clova.parse_json(content) if status == "ok" else None
    if status == "ok" and got is None:
        content, status = clova.chat(meter, SYSTEM, user + "\n설명하지 말고 예시와 같은 JSON 한 줄만 답하라.",
                                     max_tokens=450, temperature=0.0, guess_won=6)
        got = clova.parse_json(content) if status == "ok" else None
    return got, status


def work(meter, p):
    """blog.json 글 하나 → posts.jsonl 한 줄(또는 None: 이번엔 못 했으니 다음 밤에)."""
    m = serp.POST_RE.search(p.get("link") or "")
    if not m:
        return {"key": p.get("link"), "skip": "주소"}
    key = f"{m.group(1)}/{m.group(2)}"
    base = {"key": key, "link": f"https://blog.naver.com/{key}", "date": p.get("date"),
            "title": html_unescape(re.sub(r"<[^>]+>", "", p.get("title") or ""))[:120]}
    if NOT_SEOUL.search(p.get("title") or ""):
        return {**base, "skip": "서울 밖"}
    info = anatomy.parse_post(key)
    if not info:
        return None
    place = info.get("_place") or {}
    base["title"] = info["title"][:120] or base["title"]
    if place:
        base["place"] = place
        if place.get("address") and not str(place["address"]).startswith("서울"):
            return {**base, "skip": "서울 밖"}
    if not place and not FOOD_RE.search(info["title"]):
        return {**base, "skip": "가게 글 아님"}
    if NO_CLOVA:
        return None
    card, status = read_card(meter, info["title"], info["_text"])
    if status != "ok":
        return None                                    # 상한·오류: 다음 밤에 다시
    if not card:
        return {**base, "skip": "못 읽음"}
    return {**base, "card": card, "readAt": clova.today_kst().isoformat()}


def norm(s):
    return re.sub(r"[\s\-_·.()\[\]'\"]", "", str(s or "")).lower()


def merge(rows):
    """글들을 가게마다 묶는다. 지도 플레이스 번호가 있으면 그것으로, 없으면 이름+동네로."""
    cutoff = (clova.today_kst() - timedelta(days=KEEP_DAYS)).isoformat()
    shops = {}
    for r in sorted(rows, key=lambda r: r.get("date") or ""):
        c = r.get("card")
        if not c or c.get("가게글") != "예" or c.get("서울") == "아니오" or not c.get("가게"):
            continue
        if (r.get("date") or "") < cutoff:
            continue
        place = r.get("place") or {}
        sid = f"p{place['placeId']}" if place.get("placeId") else "n" + norm(c.get("가게")) + norm(c.get("동네"))
        s = shops.setdefault(sid, {"id": sid, "name": place.get("name") or c.get("가게"), "kind": c.get("업종"),
                                   "area": c.get("동네"), "address": place.get("address"),
                                   "menus": [], "posts": [], "firstSeen": r.get("date")})
        for k_src, k_dst in (("오픈", "open"), ("오픈일", "openDate"), ("영업시간", "hours"), ("휴무", "closed"),
                             ("웨이팅", "waiting"), ("예약", "reserve"), ("주차", "parking"), ("특징", "feature"),
                             ("사진포인트", "photoSpot")):
            v = str(c.get(k_src) or "").strip()
            if v and v != "모름":
                s[k_dst] = v[:40]                      # 뒤(최근) 글이 이긴다
        for mnu in c.get("메뉴") or []:
            if not isinstance(mnu, dict):
                continue
            name = str(mnu.get("이름") or "").strip()[:20]
            if name and all(norm(x["name"]) != norm(name) for x in s["menus"]):
                s["menus"].append({"name": name, "price": str(mnu.get("가격") or "").strip()[:12]})
        s["posts"].append({"link": r["link"], "title": r.get("title", "")[:60], "date": r.get("date")})
        s["lastSeen"] = r.get("date")
    out = []
    for s in shops.values():
        s["menus"] = s["menus"][:6]
        s["n"] = len(s["posts"])
        s["posts"] = sorted(s["posts"], key=lambda x: x["date"] or "", reverse=True)[:4]
        out.append(s)
    return sorted(out, key=lambda s: (s.get("lastSeen") or "", s["n"]), reverse=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    left = clova.cap_left()
    budget = 0 if NO_CLOVA else max(0.0, min(BUDGET, left))
    meter = clova.Meter("shops", budget)
    blog = anatomy.load_json(ROOT / "data" / "blog.json", {}) or {}
    posts = blog.get("posts") or []
    done = {r["key"] for r in anatomy.load_jsonl(OUT / "posts.jsonl") if r.get("key")}
    todo = []
    for p in sorted(posts, key=lambda p: p.get("date") or "", reverse=True):
        m = serp.POST_RE.search(p.get("link") or "")
        if not m or m.group(1).lower() in MY_BLOGS:
            continue
        if f"{m.group(1)}/{m.group(2)}" not in done:
            todo.append(p)
    print(f"신상 글 {len(posts)}편 · 새로 볼 글 {len(todo)}편 · 오늘 상한 {budget:,.0f}원")
    new = []
    for i in range(0, len(todo), 30):
        if time.time() - T0 > TIME_LIMIT or meter.stopped:
            break
        chunk = todo[i:i + 30]
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            rows = [r for r in ex.map(lambda p: work(meter, p), chunk) if r]
        anatomy.append_jsonl(OUT / "posts.jsonl", rows)
        new += rows
        print(f"  {i + len(chunk)}/{len(todo)} · 카드 {sum(1 for r in rows if r.get('card'))} · {meter.spent:,.0f}원")
    all_rows = {}
    for r in anatomy.load_jsonl(OUT / "posts.jsonl"):
        all_rows[r.get("key")] = r
    shops = merge(list(all_rows.values()))
    (OUT / "cards.json").write_text(json.dumps({
        "generatedAt": anatomy.now_iso(), "postsRead": sum(1 for r in all_rows.values() if r.get("card")),
        "shops": shops}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")  # 분석 탭이 통째로 받으니 작게
    if meter.calls:
        clova.append_usage(OUT / "usage.json", meter.entry(posts=len(new),
                                                         cards=sum(1 for r in new if r.get("card"))))
    print(f"새 글 {len(new)}편 · 가게 {len(shops)}곳 · HCX {meter.calls}회 · 약 {meter.spent:,.0f}원 · "
          f"429 {meter.rate_limited}번 · 멈춘 까닭 {meter.stopped}")


if __name__ == "__main__":
    main()
