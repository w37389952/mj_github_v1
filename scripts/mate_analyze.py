"""네이버 메이트 블로그의 글을 뜯어본다 (2026-12).

메이트는 'AI 브리핑에 글이 인용된 횟수'로 매달 뽑힌다. 그래서 메이트 글이
어떻게 생겼는지 보면 AI 브리핑이 어떤 글을 골라 인용하는지 짐작할 수 있다.

두 단계로 나눈다.
  1) 무료 — 글의 생김새를 센다. 글자 수, 사진 수, 소제목, 지도, 표, 가격·주소·
     영업시간 같은 정보가 있는지, 제목 꼴. 내 글도 같은 잣대로 센다.
  2) 크레딧 — 하이퍼클로바X(CLOVA Studio)에게 글을 읽혀 '어떤 질문에 답하는 글인지,
     인용되기 좋은 문단이 어떻게 생겼는지'를 뽑게 한다. 끝에 한 번 더 불러 모아 정리한다.

돈 지키기:
  - 2단계는 TOKEN_BUDGET(입력+출력 토큰 합)에 닿으면 바로 멈춘다.
  - 쓴 토큰은 analysis/mate/usage.json에 회차마다 쌓는다. 실제 잔액은 콘솔에서 맞춘다.
  - 네이버 클라우드 무료 크레딧은 2026-12-31에 끝난다. 그 뒤로는 돌리지 않는다(아래 STOP_AFTER).

저장소가 공개라 남의 글 본문은 저장하지 않는다. 센 값과 짧은 분석만 남긴다.
"""

import html as htmllib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "mate"

# 크레딧이 끝나는 날. 이 날이 지나면 하이퍼클로바X를 부르지 않는다.
# 크레딧 없이 부르면 바로 요금이 나간다.
STOP_AFTER = date(2026, 12, 28)

BLOGS_FILE = OUT / "blogs.txt"
# 사용자가 직접 골라 저장한 글(블로그아이디/글번호). 최근 글보다 먼저 읽는다.
PICKS_FILE = OUT / "picks.txt"
# 워크플로는 저장소 변수가 없으면 빈 문자열을 넘긴다. 빈 값은 '안 정함'으로 본다.
_env = lambda k, d: (os.environ.get(k) or "").strip() or d
MY_BLOG = _env("MY_BLOG_IDS", "haranalice").split(",")[0].strip()
POSTS_PER_BLOG = int(_env("POSTS_PER_BLOG", "3"))
TOKEN_BUDGET = int(_env("TOKEN_BUDGET", "40000"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import clova  # noqa: E402
TOKEN_BUDGET = min(TOKEN_BUDGET, clova.cap_tokens())    # 전체 상한(clova.py)을 넘지 않게
USE_CLOVA = _env("USE_CLOVA", "1") == "1"
# 끝에 하이퍼클로바X로 모아 정리하는 단계. 2026-12-01 시험에서 뻔한 말만 나와
# 기본은 끈다. 모아 정리하는 것은 글마다 뽑은 결과를 보고 따로 한다.
SUMMARY = _env("SUMMARY", "0") == "1"
MODEL = _env("CLOVA_MODEL", "HCX-005")
CLOVA_KEY = os.environ.get("CLOVA_STUDIO_KEY", "").strip()
CLOVA_URL = f"https://clovastudio.stream.ntruss.com/v3/chat-completions/{MODEL}"
# 한 편을 읽힐 때 넣는 본문 길이. 길수록 토큰이 든다.
BODY_FOR_MODEL = int(os.environ.get("BODY_FOR_MODEL", "3500"))

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "ko-KR,ko;q=0.9",
    "Referer": "https://m.search.naver.com/",
}

INFO_WORDS = {
    "주소": r"주소|위치",
    "영업시간": r"영업\s*시간|운영\s*시간|오픈\s*시간|\d{1,2}:\d{2}\s*[-~]",
    "휴무": r"휴무|정기\s*휴일",
    "주차": r"주차",
    "가격": r"\d[\d,]*\s*원",
    "웨이팅": r"웨이팅|대기",
    "예약": r"예약",
    "메뉴": r"메뉴",
    "화장실": r"화장실",
    "좌석": r"좌석|자리",
}


def fetch(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=25) as resp:
        return resp.read().decode("utf-8", "replace")


def recent(blog_id, limit):
    xml = fetch(f"https://rss.blog.naver.com/{blog_id}.xml")
    out = []
    for block in re.findall(r"(?s)<item>(.*?)</item>", xml):
        title = re.search(r"(?s)<title><!\[CDATA\[(.*?)\]\]></title>", block)
        link = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", block)
        cat = re.search(r"(?s)<category><!\[CDATA\[(.*?)\]\]></category>", block)
        when = re.search(r"<pubDate>(.*?)</pubDate>", block)
        if not (title and link):
            continue
        found = re.search(rf"{re.escape(blog_id)}/(\d+)", link.group(1))
        if found:
            out.append({
                "title": htmllib.unescape(title.group(1).strip()),
                "logNo": found.group(1),
                "category": cat.group(1).strip() if cat else "",
                "date": when.group(1).strip() if when else "",
            })
        if len(out) >= limit:
            break
    return out


def page_of(blog_id, log_no):
    return fetch(f"https://m.blog.naver.com/{blog_id}/{log_no}", HEADERS)


def text_of(html):
    body = re.search(r"(?s)se-main-container(.*)", html)
    if not body:
        return ""
    text = re.sub(r"(?s)<(script|style).*?</\1>", " ", body.group(1))
    text = re.sub(r"(?i)</p>|<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = htmllib.unescape(text).replace("​", "")
    lines = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t\r\xa0]+", " ", raw).strip()
        if line.startswith('{"title"'):
            break
        if line and line not in ('">', "이 블로그의 체크인", "이 장소의 다른 글"):
            lines.append(line)
    return "\n".join(lines)


def shape(title, html, text):
    """글의 생김새를 센다. 돈이 안 드는 단계다."""
    count = lambda cls: len(re.findall(rf'class="se-component se-{cls}\b', html))
    flat = text.replace("\n", " ")
    lines = [l for l in text.split("\n") if l]
    return {
        "titleLen": len(title),
        "titleBar": bool(re.search(r"[ㅣ|]", title)),
        "titleEmoji": bool(re.search(r"[\U0001F300-\U0001FAFF☀-➿]", title)),
        "titleBracket": bool(re.search(r"[\[\(]", title)),
        "titleQuestion": title.strip().endswith("?"),
        "chars": len(re.sub(r"\s", "", text)),
        "lines": len(lines),
        "photos": count("image") + count("imageStrip") + count("imageGroup"),
        "videos": count("video") + count("oembed"),
        "maps": count("placesMap") + count("map"),
        "tables": count("table"),
        "quotes": count("quotation"),
        "headings": count("sectionTitle"),
        "dividers": count("horizontalLine"),
        "linkCards": count("oglink"),
        "stickers": count("sticker"),
        "questions": sum(1 for l in lines if l.endswith("?")),
        "checkLines": sum(1 for l in lines if re.match(r"^[✔✅✓☑▶▷•·\-]", l)),
        "info": {k: bool(re.search(p, flat)) for k, p in INFO_WORDS.items()},
        "prices": len(re.findall(r"\d[\d,]*\s*원", flat)),
    }


# ── 하이퍼클로바X ─────────────────────────────────────────────

SPENT = {"prompt": 0, "completion": 0, "calls": 0}


def clova(system, user, max_tokens=900):
    """한 번 부른다. 예산을 넘길 것 같으면 부르지 않는다."""
    used = SPENT["prompt"] + SPENT["completion"]
    # 입력은 대략 글자 수의 절반 토큰으로 어림한다(한국어). 넘길 듯하면 멈춘다.
    guess = (len(system) + len(user)) // 2 + max_tokens
    if used + guess > TOKEN_BUDGET:
        return None
    body = json.dumps({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "maxTokens": max_tokens,
        "temperature": 0.3,
    }).encode("utf-8")
    req = urllib.request.Request(CLOVA_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {CLOVA_KEY}",
        "Content-Type": "application/json",
        "X-NCP-CLOVASTUDIO-REQUEST-ID": uuid.uuid4().hex,
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            got = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # 키는 찍지 않는다. 응답 본문만 앞부분을 보여 준다.
        detail = exc.read().decode("utf-8", "replace")[:300]
        print(f"  하이퍼클로바X 오류 {exc.code}: {detail}", file=sys.stderr)
        raise
    result = got.get("result") or {}
    usage = result.get("usage") or got.get("usage") or {}
    SPENT["prompt"] += int(usage.get("promptTokens") or 0)
    SPENT["completion"] += int(usage.get("completionTokens") or 0)
    SPENT["calls"] += 1
    msg = result.get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
    return content or ""


SYSTEM_POST = """너는 네이버 블로그 글을 분석한다. 이 글을 쓴 블로그는 '네이버 메이트'다.
메이트는 네이버 검색 맨 위의 AI 브리핑(AI 요약)에 글이 자주 인용되어 뽑힌 블로그다.
이 글이 왜 AI 브리핑에 인용되기 좋은지, 생김새와 내용으로 짚어라.
지어내지 말고 본문에 실제로 있는 것만 근거로 삼아라. 본문을 길게 옮겨 적지 마라.
JSON 하나만 내놓아라. 다른 말은 붙이지 마라."""

POST_FORMAT = """{
  "답하는질문": ["이 글이 답해 주는 검색 질문 3~5개 (사람이 검색창에 칠 말투로)"],
  "인용될만한문단": "AI가 그대로 요약해 가기 좋은 문단이 어떻게 생겼는지 한두 문장",
  "정보정리": "주소·영업시간·가격·주차 같은 정보를 어디에 어떤 꼴로 정리했는지",
  "제목공식": "제목이 어떤 말을 어떤 차례로 놓았는지",
  "도입부": "첫 3~5줄이 무엇으로 시작하는지",
  "철정보": "지금 시기(계절·행사·신메뉴)와 엮인 정보가 있으면 무엇인지, 없으면 빈칸",
  "따라할점": ["카페·맛집 블로그가 따라 할 만한 점 2~3개"]
}"""

SYSTEM_SUM = """너는 네이버 블로그 컨설턴트다. 아래는 네이버 메이트 블로그 글 여러 편을 한 편씩
분석한 결과와, 내 블로그(서울 카페·맛집 후기) 글의 생김새를 센 값이다.
메이트 글의 공통점을 뽑고, 내 블로그가 AI 브리핑에 인용되고 메이트에 뽑히려면 무엇을 바꿔야 하는지
구체적으로 정리하라. 근거가 약한 것은 약하다고 말하라. 한국어로, 짧은 목록으로 써라."""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    blogs = [b.strip() for b in os.environ.get("MATE_BLOGS", "").split(",") if b.strip()]
    if not blogs and BLOGS_FILE.exists():
        blogs = [l.split("#")[0].strip() for l in BLOGS_FILE.read_text(encoding="utf-8").splitlines()]
        blogs = [b for b in blogs if b]
    if not blogs:
        print("분석할 메이트 블로그가 없습니다 (analysis/mate/blogs.txt).", file=sys.stderr)
        sys.exit(1)

    posts = []
    picks = []
    if PICKS_FILE.exists():
        for line in PICKS_FILE.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*([A-Za-z0-9_-]+)/(\d{9,})", line)
            if m:
                picks.append((m.group(1), m.group(2)))
    for blog_id, log_no in picks:
        try:
            html = page_of(blog_id, log_no)
        except Exception as exc:
            print(f"  {blog_id}/{log_no} 실패: {exc}", file=sys.stderr)
            continue
        title = re.search(r'<meta property="og:title" content="([^"]*)"', html)
        title = htmllib.unescape(title.group(1)) if title else ""
        text = text_of(html)
        if len(text) < 300:
            continue
        posts.append({"blog": blog_id, "mine": False, "picked": True, "title": title,
                      "logNo": log_no, "category": "", "date": "",
                      "shape": shape(title, html, text), "_text": text})
        time.sleep(0.6)
    if picks:
        print(f"  고른 글: {len(posts)}편")
    seen = {(p["blog"], p["logNo"]) for p in posts}

    for blog_id in blogs + [MY_BLOG]:
        mine = blog_id == MY_BLOG
        try:
            items = recent(blog_id, POSTS_PER_BLOG if not mine else max(POSTS_PER_BLOG, 5))
        except Exception as exc:
            print(f"  {blog_id} RSS 실패: {exc}", file=sys.stderr)
            continue
        for item in items:
            if (blog_id, item["logNo"]) in seen:
                continue
            try:
                html = page_of(blog_id, item["logNo"])
            except Exception as exc:
                print(f"  {blog_id}/{item['logNo']} 실패: {exc}", file=sys.stderr)
                continue
            text = text_of(html)
            if len(text) < 300:
                continue
            posts.append({"blog": blog_id, "mine": mine, **item,
                          "shape": shape(item["title"], html, text), "_text": text})
            time.sleep(0.6)
        print(f"  {blog_id}: {sum(1 for p in posts if p['blog'] == blog_id)}편")

    clova_on = USE_CLOVA and CLOVA_KEY and date.today() <= STOP_AFTER
    if USE_CLOVA and not CLOVA_KEY:
        print("CLOVA_STUDIO_KEY가 없어 하이퍼클로바X 단계를 건너뜁니다.")
    if USE_CLOVA and date.today() > STOP_AFTER:
        print(f"{STOP_AFTER} 이후라 하이퍼클로바X를 부르지 않습니다(크레딧 만료 대비).")

    stopped = None
    if clova_on:
        for p in posts:
            if p["mine"]:
                continue
            user = (f"[제목]\n{p['title']}\n\n[생김새]\n{json.dumps(p['shape'], ensure_ascii=False)}\n\n"
                    f"[본문 앞부분]\n{p['_text'][:BODY_FOR_MODEL]}\n\n[이 꼴로 답하라]\n{POST_FORMAT}")
            try:
                got = clova(SYSTEM_POST, user)
            except Exception:
                stopped = "오류"
                break
            if got is None:
                stopped = "예산"
                break
            m = re.search(r"(?s)\{.*\}", got)
            try:
                p["analysis"] = json.loads(m.group(0)) if m else {"raw": got[:1200]}
            except json.JSONDecodeError:
                p["analysis"] = {"raw": got[:1200]}
            print(f"  분석: {p['title'][:30]}  (누적 {SPENT['prompt'] + SPENT['completion']:,}토큰)")
            time.sleep(1.0)

    summary = None
    if clova_on and SUMMARY and stopped != "오류":
        done = [{"blog": p["blog"], "title": p["title"], "shape": p["shape"], "analysis": p.get("analysis")}
                for p in posts if not p["mine"] and p.get("analysis")]
        mine = [{"title": p["title"], "shape": p["shape"]} for p in posts if p["mine"]]
        if done:
            user = (f"[메이트 글 분석 {len(done)}편]\n{json.dumps(done, ensure_ascii=False)}\n\n"
                    f"[내 글 생김새 {len(mine)}편]\n{json.dumps(mine, ensure_ascii=False)}")
            try:
                summary = clova(SYSTEM_SUM, user[:24000], max_tokens=1500)
            except Exception:
                summary = None

    for p in posts:
        p.pop("_text", None)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    (OUT / "posts.json").write_text(json.dumps({
        "generatedAt": now, "model": MODEL if clova_on else None,
        "note": "메이트 블로그와 내 블로그 최근 글의 생김새·분석. 남의 글 본문은 담지 않는다.",
        "posts": posts,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if summary:
        (OUT / "summary.md").write_text(f"# 메이트 글 정리 ({now})\n\n{summary}\n", encoding="utf-8")

    # 회차마다 쓴 토큰을 쌓아 둔다. 콘솔 잔액과 맞춰 단가를 알아낸다.
    log_file = OUT / "usage.json"
    try:
        log = json.loads(log_file.read_text(encoding="utf-8"))
    except Exception:
        log = []
    if SPENT["calls"]:
        log.append({"at": now, "model": MODEL, "calls": SPENT["calls"],
                    "promptTokens": SPENT["prompt"], "completionTokens": SPENT["completion"],
                    "budget": TOKEN_BUDGET, "stopped": stopped})
        log_file.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"글 {len(posts)}편 · 하이퍼클로바X {SPENT['calls']}회 · "
          f"입력 {SPENT['prompt']:,} + 출력 {SPENT['completion']:,}토큰"
          + (f" · 멈춘 까닭: {stopped}" if stopped else ""))


if __name__ == "__main__":
    main()
