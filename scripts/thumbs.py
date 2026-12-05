"""검색 상위 글의 썸네일을 하이퍼클로바X(HCX-005, 사진을 읽는 모델)로 뜯어본다 (2026-12).

물음: 블로그탭·통합검색 위쪽에 뜨는 글은 첫 사진(썸네일)을 어떻게 고르나.
      방문자가 많은 블로그, 메이트, 내 글은 무엇이 다른가.

순서
  1) 모으기 (무료)  검색어마다 블로그탭·통합검색 상위 글을 순서대로 모은다.
                    메이트 블로그와 내 블로그의 최근 글도 같은 잣대로 모은다.
  2) 살 붙이기 (무료) 글마다 대표 사진(og:image)·사진 수·글자 수를, 블로그마다
                    최근 닷새 방문자 수(공개한 곳만)를 붙인다.
  3) 사진 읽기 (크레딧) 썸네일을 한 장씩 HCX-005에 보여 종류·글자·밝기·구도를 매긴다.
  4) 모으기 정리 (무료) 칸별로 센다. 상위 1~3위와 4~10위, 방문자 많은 블로그, 메이트, 내 글.

돈 지키기 (mate_analyze.py와 같은 선)
  - TOKEN_BUDGET(입력+출력 합)에 닿을 것 같으면 부르지 않는다. MAX_IMAGES로 장수도 막는다.
  - 2026-12-28이 지나면 부르지 않는다(크레딧은 12/31에 끝나고, 그 뒤는 바로 요금이다).
  - 쓴 토큰은 analysis/thumbs/usage.json에 회차마다 쌓는다. 실제 잔액은 콘솔 캡처로 맞춘다.

저장소가 공개라 남의 사진은 저장하지 않는다. 글 주소와 매긴 칸, 센 값만 남긴다.

  python scripts/thumbs.py                 Actions에서 돌 때
  NO_CLOVA=1 SHEET=1 python scripts/thumbs.py   크레딧 없이 모으기만 하고 사진 모음판을 만든다(PC 시험용)
"""

import base64
import json
import os
import random
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "thumbs"
MATE_BLOGS = ROOT / "analysis" / "mate" / "blogs.txt"
STOP_AFTER = date(2026, 12, 28)

_env = lambda k, d: (os.environ.get(k) or "").strip() or d
MY_BLOG = _env("MY_BLOG_IDS", "haranalice").split(",")[0].strip()
KEYWORD_LIMIT = int(_env("KEYWORD_LIMIT", "60"))     # 검색어 몇 개까지
TOP_N = int(_env("TOP_N", "10"))                      # 검색어마다 몇 위까지
MATE_POSTS = int(_env("MATE_POSTS", "10"))            # 메이트 블로그마다 최근 글 몇 편
MY_POSTS = int(_env("MY_POSTS", "40"))                # 내 글 몇 편
MAX_IMAGES = int(_env("MAX_IMAGES", "50"))            # 이번 회차에 HCX에 보여 줄 사진 수 상한
# 통합검색은 글마다 사진 한 장이 아니라 사진 줄(대표 사진 + 본문 1~9번째, 10장)을 보여 준다
# (2026-12-04 확인). 폰 화면에 먼저 보이는 앞 몇 장을 읽는다. 1이면 대표 사진만 읽는다.
STRIP_N = max(1, int(_env("STRIP_N", "4")))
# 사진 줄은 통합검색에서 보인다. 블로그탭은 썸네일 한 장이라 2번째 장부터는 이 묶음만 읽는다.
STRIP_SURFACES = tuple(s.strip() for s in _env("STRIP_SURFACES", "all,mine,mate").split(",") if s.strip())
TOKEN_BUDGET = int(_env("TOKEN_BUDGET", "100000"))
NO_CLOVA = _env("NO_CLOVA", "0") == "1"
SHEET = _env("SHEET", "0") == "1"
MODEL = "HCX-005"
CLOVA_KEY = os.environ.get("CLOVA_STUDIO_KEY", "").strip()
CLOVA_URL = f"https://clovastudio.stream.ntruss.com/v3/chat-completions/{MODEL}"

UA_PC = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
POST_RE = re.compile(r"https://(?:m\.)?blog\.naver\.com/([A-Za-z0-9_\-]+)/(\d{9,})")


# ── 받기 ─────────────────────────────────────────────────────────────

def get(url, ua=UA_PC, referer=None, raw=False, timeout=25):
    headers = {"User-Agent": ua, "Accept-Language": "ko-KR,ko;q=0.9"}
    if referer:
        headers["Referer"] = referer
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
        body = r.read()
    return body if raw else body.decode("utf-8", "replace")


def pause(lo=2.0, hi=4.5):
    time.sleep(random.uniform(lo, hi))


def search(query, surface):
    """검색 결과에 나온 블로그 글을 위에서부터 순서대로. 빈 화면이면 쉬었다 다시."""
    q = urllib.parse.quote(query)
    url = (f"https://search.naver.com/search.naver?query={q}" if surface == "all"
           else f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q}")
    for attempt in range(3):
        try:
            html = get(url).replace("\\u002F", "/").replace("\\u002f", "/")
        except Exception:
            html = ""
        seen = []
        for m in POST_RE.finditer(html):
            key = (m.group(1), m.group(2))
            if key not in seen:
                seen.append(key)
        if seen:
            return seen[:TOP_N]
        time.sleep(6 * (attempt + 1))
    return []


def rss(blog_id, limit):
    try:
        xml = get(f"https://rss.blog.naver.com/{blog_id}.xml", ua=UA_M)
    except Exception:
        return []
    out = []
    for link in re.findall(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", xml):
        m = re.search(rf"{re.escape(blog_id)}/(\d{{9,}})", link)
        if m and (blog_id, m.group(1)) not in out:
            out.append((blog_id, m.group(1)))
        if len(out) >= limit:
            break
    return out


def photo_key(url):
    """같은 사진이 크기·주소만 바뀌어 여러 번 나와도 하나로 본다."""
    m = re.search(r"(MDAx[^/?#&]+)", urllib.parse.unquote(url or ""))
    return m.group(1) if m else (url or "").split("?")[0]


def post_info(blog_id, log_no):
    """대표 사진·제목·사진 수·글자 수. 본문은 저장하지 않는다."""
    try:
        html = get(f"https://m.blog.naver.com/{blog_id}/{log_no}", ua=UA_M)
    except Exception:
        return None
    og = re.search(r'<meta property="og:image" content="([^"]+)"', html)
    title = re.search(r'<meta property="og:title" content="([^"]*)"', html)
    body = re.search(r"(?s)se-main-container(.*)", html)
    text = re.sub(r"<[^>]+>", "", re.sub(r"(?s)<(script|style).*?</\1>", " ", body.group(1))) if body else ""
    photos = len(re.findall(r'class="se-component se-image\b', html)) + \
        len(re.findall(r'class="se-component se-imageStrip\b', html))
    thumb = og.group(1).replace("&amp;", "&") if og else ""
    # 통합검색 사진 줄과 같은 순서: 대표 사진, 그다음 본문 사진을 위에서부터(대표 사진은 한 번만).
    pics, seen = [], ({photo_key(thumb)} if thumb else set())
    for u in re.findall(r'https://(?:mblogthumb-phinf|postfiles|blogfiles)\.pstatic\.net/[^"\s]+',
                        body.group(1) if body else ""):
        u = u.replace("&amp;", "&")
        k = photo_key(u)
        if k not in seen:
            seen.add(k)
            pics.append(u)
    return {
        "_strip": ([thumb] if thumb else []) + pics[:9],
        "thumb": thumb,
        "title": (title.group(1) if title else "").replace("&amp;", "&").replace("&#39;", "'"),
        "photos": photos,
        "chars": len(re.sub(r"\s", "", text)),
    }


def visitors(blog_id):
    """최근 닷새 방문자 수의 가운데값. 블로그가 숨겼으면 None."""
    try:
        xml = get(f"https://blog.naver.com/NVisitorgp4Ajax.naver?blogId={blog_id}")
    except Exception:
        return None
    nums = [int(n) for _, n in re.findall(r'<visitorcnt id="(\d+)" cnt="(\d+)"', xml)]
    # 오늘 칸은 아직 덜 찼으니 뺀다.
    return int(statistics.median(nums[:-1])) if len(nums) >= 2 else None


def shrink(data, side=768):
    """긴 쪽을 768px로 줄인 JPEG. 원본이 수 MB인 글이 있어 토큰·용량을 아낀다(HCX 한도 2240px)."""
    try:
        from io import BytesIO
        from PIL import Image
        im = Image.open(BytesIO(data))
        im = im.convert("RGB")
        w, h = im.size
        if max(w, h) / max(1, min(w, h)) > 5:      # HCX는 1:5보다 길쭉한 사진을 안 받는다
            return b""
        im.thumbnail((side, side))
        out = BytesIO()
        im.save(out, "JPEG", quality=85)
        return out.getvalue()
    except ImportError:
        return data if len(data) < 2_000_000 else b""
    except Exception:
        return b""


def image_bytes(url):
    """썸네일을 받아 HCX에 맞게 줄인다."""
    base = url.split("?")[0]
    for u in (base + "?type=w773", url):
        try:
            data = get(u, referer="https://blog.naver.com/", raw=True)
            if len(data) > 500:
                return shrink(data)
        except Exception:
            continue
    return b""


# ── 하이퍼클로바X ────────────────────────────────────────────────────

SPENT = {"prompt": 0, "completion": 0, "calls": 0, "errors": 0,
         "streak": 0, "fatal": False, "lastError": None, "mode": "dataUriPrefixed", "probe": [],
         "unparsed": 0, "samples": [], "finish": {}}
IMAGE_GUESS = 1200      # 사진 한 장 입력 토큰 어림(공식 예시 843). 첫 응답부터 실제 값으로 바꾼다.

SYSTEM = """너는 네이버 블로그 썸네일(글의 대표 사진)을 분류한다. 사진에 보이는 것만 근거로 삼는다.
JSON 하나만 내놓는다. 다른 말은 붙이지 않는다."""

ASK = """이 사진은 서울 카페·맛집 블로그 글의 썸네일이다. 아래 꼴로만 답하라.
{
  "종류": "외관 | 내부전경 | 좌석·창가 | 음식 | 음료 | 디저트·빵 | 메뉴판·가격 | 사람 | 풍경·거리 | 글자카드 | 여러장모음 | 기타 중 하나",
  "글자": "없음 | 조금(가게이름 정도) | 많음(제목·설명 문구)",
  "글자내용": "사진 위에 얹은 글자가 있으면 그대로 짧게, 없으면 빈칸",
  "모음": "한장 | 여러장(2~4칸 콜라주)",
  "거리": "멀리(공간 전체) | 중간 | 가까이(음식·음료 클로즈업)",
  "각도": "정면 | 위에서 내려다봄 | 비스듬히",
  "밝기": "밝음 | 보통 | 어두움",
  "색감": "따뜻함 | 차가움 | 중간",
  "사람": "없음 | 손만 | 사람 있음",
  "계절감": "크리스마스·연말 장식, 단풍, 눈 같은 철 느낌이 있으면 짧게, 없으면 빈칸",
  "한줄": "이 썸네일이 무엇을 보여 주는지 15자 안팎"
}"""


CLOVA_OPENAI_URL = "https://clovastudio.stream.ntruss.com/v1/openai/chat/completions"

# 사진을 넘기는 방식. 12/5 실제로 부르니 dataUri에 base64만 넣으면 40001(Invalid parameter),
# imageUrl에 '?type=w773' 주소를 넣으면 40063(Invalid image url)이 났다. 시험(probe)에서 아래 차례로
# 한 장씩 해 보고, 처음 된 방식으로 그 회차를 돈다. 실패한 시도는 돈이 들지 않는다(400).
PROBE_MODES = ("dataUriPrefixed", "openai", "imageUrlPlain", "imageUrl", "dataUri")
URL_MODES = ("imageUrl", "imageUrlPlain")


def plain_url(url):
    """확장자로 끝나는 사진 주소(물음표 뒤를 뗀다). postfiles는 네이버 밖에서 부르면(Referer 없이)
    막혀서, 같은 경로를 주는 mblogthumb로 바꾼다."""
    return url.split("?")[0].replace("://postfiles.pstatic.net/", "://mblogthumb-phinf.pstatic.net/")


def web_url(url):
    """네이버가 줄여 주는 크기(가로 773)로 받는 사진 주소."""
    return plain_url(url) + "?type=w773"


def clova_request(data, url, mode):
    """방식별 (주소, 요청 본문)."""
    b64 = base64.b64encode(data).decode()
    if mode == "openai":
        return CLOVA_OPENAI_URL, {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
                    {"type": "text", "text": ASK},
                ]},
            ],
            "max_tokens": 300, "temperature": 0.1, "top_p": 0.8,
        }
    if mode == "imageUrl":
        image = {"type": "image_url", "imageUrl": {"url": web_url(url)}}
    elif mode == "imageUrlPlain":
        image = {"type": "image_url", "imageUrl": {"url": plain_url(url)}}
    elif mode == "dataUriPrefixed":
        image = {"type": "image_url", "dataUri": {"data": "data:image/jpeg;base64," + b64}}
    else:
        image = {"type": "image_url", "dataUri": {"data": b64}}
    return CLOVA_URL, {
        "messages": [
            {"role": "system", "content": [{"type": "text", "text": SYSTEM}]},
            {"role": "user", "content": [image, {"type": "text", "text": ASK}]},
        ],
        "maxTokens": 300, "temperature": 0.1, "topP": 0.8,
    }


def clova_image(data, url=None, mode=None):
    """사진 한 장을 읽힌다. 실패해도 멈추지 않고 None을 돌려주고, 까닭은 SPENT["lastError"]에 남긴다.
    12/4 첫 회차가 50분 모은 뒤 사진 읽기에서 예외로 끝나 아무것도 못 남겼다(로그는 로그인해야 보여
    까닭을 몰랐다). 그래서 오류 문구를 usage.json에 남기고, 몇 번 연달아 실패하면 SPENT["fatal"]로
    사진 읽기만 접는다."""
    if NO_CLOVA or not CLOVA_KEY or date.today() > STOP_AFTER or SPENT["fatal"]:
        return None
    used = SPENT["prompt"] + SPENT["completion"]
    per = (SPENT["prompt"] // SPENT["calls"]) if SPENT["calls"] else IMAGE_GUESS
    if used + per + 400 > TOKEN_BUDGET:
        return None
    mode = mode or SPENT["mode"]
    if mode in URL_MODES and not url:
        return None
    endpoint, payload = clova_request(data, url, mode)
    body = json.dumps(payload).encode()
    got = None
    for attempt in range(3):
        req = urllib.request.Request(endpoint, data=body, method="POST", headers={
            "Authorization": f"Bearer {CLOVA_KEY}",
            "Content-Type": "application/json",
            "X-NCP-CLOVASTUDIO-REQUEST-ID": uuid.uuid4().hex,
        })
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                got = json.loads(r.read().decode())
            SPENT["streak"] = 0
            break
        except urllib.error.HTTPError as exc:
            msg = exc.read().decode("utf-8", "replace")[:300]
            SPENT["errors"] += 1
            SPENT["lastError"] = f"{exc.code} {msg}"
            print(f"  HCX 오류 {exc.code}: {msg[:200]}", file=sys.stderr)
            if exc.code == 429 and attempt < 2:      # 잠깐 몰렸다. 쉬었다 같은 사진을 다시.
                time.sleep(20 * (attempt + 1))
                continue
            if exc.code in (401, 403):
                SPENT["fatal"] = True
        except Exception as exc:
            SPENT["errors"] += 1
            SPENT["lastError"] = f"연결 {exc}"[:300]
            print(f"  HCX 연결 오류: {exc}", file=sys.stderr)
        SPENT["streak"] += 1
        if SPENT["streak"] >= 5:                     # 다섯 장 연달아 실패하면 사진 읽기를 접는다
            SPENT["fatal"] = True
        return None
    if "choices" in got:            # 오픈AI 호환 응답
        usage = got.get("usage") or {}
        SPENT["prompt"] += int(usage.get("prompt_tokens") or 0)
        SPENT["completion"] += int(usage.get("completion_tokens") or 0)
        choice = (got.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content") or ""
        finish = choice.get("finish_reason")
    else:
        result = got.get("result") or {}
        usage = result.get("usage") or {}
        SPENT["prompt"] += int(usage.get("promptTokens") or 0)
        SPENT["completion"] += int(usage.get("completionTokens") or 0)
        content = (result.get("message") or {}).get("content") or ""
        finish = result.get("finishReason")
    SPENT["calls"] += 1
    SPENT["finish"][str(finish)] = SPENT["finish"].get(str(finish), 0) + 1
    if isinstance(content, list):   # 혹시 조각 목록으로 오면 글자만 잇는다
        content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
    m = re.search(r"\{.*\}", content, re.S)
    if not m:
        # 12/5 시험 회차에서 60장 중 36장이 JSON 없이 짧게 답했는데, 무슨 말이었는지 안 남겨서
        # 까닭을 몰랐다. 몇 개는 그대로 남겨 다음에 고칠 수 있게 한다.
        SPENT["unparsed"] += 1
        if len(SPENT["samples"]) < 12:
            SPENT["samples"].append({"finish": finish, "text": content[:200]})
        return None
    try:
        got = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"한줄": content[:60]}
    if not isinstance(got, dict):
        return None
    # 보기 목록을 통째로 베껴 답한 칸('외관 | 내부전경 | …')은 모름으로 둔다.
    return {k: ("?" if isinstance(v, str) and v.count("|") >= 2 else v) for k, v in got.items()}


# ── 정리 ────────────────────────────────────────────────────────────

FIELDS = ("종류", "글자", "모음", "거리", "각도", "밝기", "색감", "사람")


def tally(items):
    out = {}
    labeled = [it for it in items if it.get("labels")]
    for f in FIELDS:
        c = {}
        for it in labeled:
            v = str(it["labels"].get(f, "")).split("(")[0].strip() or "?"
            c[v] = c.get(v, 0) + 1
        out[f] = dict(sorted(c.items(), key=lambda kv: -kv[1]))
    return {"n": len(labeled), **out}


FOOD = ("음식", "음료", "디저트")


def strip_tally(items):
    """통합검색 사진 줄의 앞 STRIP_N장. 자리마다 종류를 세고, 앞 몇 장 중 먹을 것 사진이 몇 장인지 본다."""
    by_pos, food = {}, []
    for it in items:
        labs = {1: it.get("labels")}
        labs.update({int(k): v for k, v in (it.get("stripLabels") or {}).items()})
        for pos, lab in labs.items():
            if lab:
                v = str(lab.get("종류", "")).split("(")[0].strip() or "?"
                c = by_pos.setdefault(str(pos), {})
                c[v] = c.get(v, 0) + 1
        row = [labs.get(p) for p in range(1, STRIP_N + 1)]
        if all(row):
            food.append(sum(1 for lab in row if str(lab.get("종류", "")).startswith(FOOD)))
    return {
        "글수": len(food),
        f"앞{STRIP_N}장중먹을것평균": round(statistics.mean(food), 2) if food else None,
        "먹을것0장인글": sum(1 for n in food if n == 0),
        "자리별종류": {k: dict(sorted(v.items(), key=lambda kv: -kv[1])) for k, v in sorted(by_pos.items())},
    }


def groups(items):
    g = {}

    def add(name, cond):
        sel = [it for it in items if cond(it)]
        if sel:
            g[name] = tally(sel)
            if STRIP_N > 1:
                g[name]["사진줄"] = strip_tally(sel)

    add("블로그탭 1~3위", lambda it: it["surface"] == "tab" and it["rank"] <= 3)
    add("블로그탭 4~10위", lambda it: it["surface"] == "tab" and it["rank"] > 3)
    add("통합검색 1~3위", lambda it: it["surface"] == "all" and it["rank"] <= 3)
    add("통합검색 4~10위", lambda it: it["surface"] == "all" and it["rank"] > 3)
    vis = sorted(v for v in (it.get("visitors") for it in items if it["surface"] in ("tab", "all")) if v)
    if vis:
        hi = vis[int(len(vis) * 0.75)]
        add(f"방문자 많은 블로그(하루 {hi:,}명 이상)", lambda it: it["surface"] in ("tab", "all")
            and (it.get("visitors") or 0) >= hi)
    add("메이트", lambda it: it["surface"] == "mate")
    add("내 글", lambda it: it["surface"] == "mine")
    return g


def contact_sheet(items, path, per_row=6, size=180):
    """PC 시험용: 썸네일을 한 장에 모은다. 저장소에는 올리지 않는다."""
    from io import BytesIO
    from PIL import Image, ImageDraw
    cells = [it for it in items if it.get("_img")]
    if not cells:
        return
    rows = (len(cells) + per_row - 1) // per_row
    sheet = Image.new("RGB", (per_row * size, rows * (size + 18)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, it in enumerate(cells):
        try:
            im = Image.open(BytesIO(it["_img"])).convert("RGB")
            im.thumbnail((size, size))
        except Exception:
            continue
        x, y = (i % per_row) * size, (i // per_row) * (size + 18)
        sheet.paste(im, (x, y))
        tag = f"{it['surface']}{it['rank']} v{it.get('visitors') or '-'}"
        draw.text((x + 2, y + size + 2), tag, fill="black")
    sheet.save(path, quality=80)
    print(f"사진 모음판: {path}")


def keywords():
    f = OUT / "keywords.txt"
    words = [l.split("#")[0].strip() for l in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []
    return [w for w in words if w][:KEYWORD_LIMIT]


def probe():
    """사진 읽기가 되는지 내 글 대표 사진 한 장으로 먼저 본다(1원 안팎). 파일로 보내기(dataUri)가
    안 되면 주소로 보내기(imageUrl)를 해 보고, 둘 다 안 되면 50분 모으기 전에 멈춘다."""
    for bid, log in rss(MY_BLOG, 3):
        thumb = (post_info(bid, log) or {}).get("thumb")
        data = image_bytes(thumb) if thumb else b""
        if not data:
            continue
        for mode in PROBE_MODES:
            SPENT["streak"], SPENT["fatal"], SPENT["lastError"] = 0, False, None
            before = SPENT["calls"]
            clova_image(data, thumb, mode)
            ok = SPENT["calls"] > before
            SPENT["probe"].append({"mode": mode, "ok": ok, "error": None if ok else SPENT["lastError"]})
            if ok:
                SPENT["mode"] = mode
                print(f"사진 읽기 시험 통과 ({mode})")
                return True
            if str(SPENT["lastError"] or "").startswith(("401", "403")):
                break
        SPENT["fatal"] = True
        return False
    print("시험할 사진을 못 받아 시험 없이 갑니다.")
    return True


def write_usage(now):
    """쓴 토큰을 회차마다 쌓는다. 실패한 회차도 까닭(lastError)과 함께 남긴다."""
    log_path = OUT / "usage.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    won = SPENT["prompt"] * 1.25 / 1000 + SPENT["completion"] * 5 / 1000
    log.append({"at": now, "model": MODEL, "images": SPENT["calls"], "promptTokens": SPENT["prompt"],
                "completionTokens": SPENT["completion"], "wonGuess": round(won, 1),
                "perImage": round(SPENT["prompt"] / SPENT["calls"]) if SPENT["calls"] else None,
                "budget": TOKEN_BUDGET, "errors": SPENT["errors"], "mode": SPENT["mode"],
                "stoppedByError": SPENT["fatal"], "lastError": SPENT["lastError"], "probe": SPENT["probe"],
                "unparsed": SPENT["unparsed"], "finish": SPENT["finish"], "unparsedSamples": SPENT["samples"]})
    if not NO_CLOVA:
        log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return won


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = []
    # 사진 읽기가 되는지 먼저 한 장으로 본다. 안 되면 50분 모으기 전에 까닭을 남기고 멈춘다.
    if not NO_CLOVA and CLOVA_KEY and date.today() <= STOP_AFTER and not probe():
        write_usage(datetime.now(timezone.utc).isoformat(timespec="seconds"))
        print(f"사진 읽기가 안 됩니다: {SPENT['lastError']}", file=sys.stderr)
        sys.exit(1)

    words = keywords()
    print(f"검색어 {len(words)}개 × 블로그탭·통합검색 상위 {TOP_N}위")
    for word in words:
        for surface in ("tab", "all"):
            for rank, (bid, log) in enumerate(search(word, surface), 1):
                items.append({"surface": surface, "keyword": word, "rank": rank, "blogId": bid, "logNo": log})
            pause()

    mates = []
    if MATE_BLOGS.exists():
        mates = [l.split("#")[0].strip() for l in MATE_BLOGS.read_text(encoding="utf-8").splitlines()]
        mates = [m for m in mates if m]
    for bid in mates:
        for rank, (b, log) in enumerate(rss(bid, MATE_POSTS), 1):
            items.append({"surface": "mate", "keyword": "", "rank": rank, "blogId": b, "logNo": log})
    for rank, (b, log) in enumerate(rss(MY_BLOG, MY_POSTS), 1):
        items.append({"surface": "mine", "keyword": "", "rank": rank, "blogId": b, "logNo": log})
    print(f"모은 글 {len(items)}편 (메이트 {len(mates)}곳, 내 글 포함)")

    # 같은 글은 한 번만 받는다.
    info, vis = {}, {}
    for it in items:
        key = (it["blogId"], it["logNo"])
        if key not in info:
            info[key] = post_info(*key) or {}
            time.sleep(random.uniform(0.6, 1.4))
        if it["blogId"] not in vis:
            vis[it["blogId"]] = visitors(it["blogId"])
            time.sleep(random.uniform(0.3, 0.8))
        it.update({k: v for k, v in info[key].items()})
        it["visitors"] = vis[it["blogId"]]

    # 사진 읽기. 방문자가 몰리는 통합검색이 기준이다(사용자 요청, 2026-12-04).
    # 통합검색 1~3위를 한 바퀴에 두 장씩 가장 먼저 뽑고, 나머지 묶음은 견줄 거리로 한 장씩 섞는다.
    # 사진 수십 장짜리 시험 회차에도 묶음마다 몇 장씩은 들어간다.
    queues = [
        ([it for it in items if it["surface"] == "all" and it["rank"] <= 3], 2),
        ([it for it in items if it["surface"] == "all" and it["rank"] > 3], 1),
        ([it for it in items if it["surface"] == "mine"], 1),
        ([it for it in items if it["surface"] == "mate"], 1),
        ([it for it in items if it["surface"] == "tab" and it["rank"] <= 3], 1),
        ([it for it in items if it["surface"] == "tab" and it["rank"] > 3], 1),
    ]
    order = []
    while any(q for q, _ in queues):
        for q, weight in queues:
            for _ in range(weight):
                if q:
                    order.append(q.pop(0))
    # 자리 순서로 읽는다. 먼저 모든 글의 대표 사진(1번)을, 그다음 2번 사진을 … 장수 상한에
    # 걸려도 글마다 고르게 들어간다.
    labels, shown, stop = {}, 0, False
    for pos in range(STRIP_N):
        for it in order:
            strip = it.get("_strip") or ([it["thumb"]] if it.get("thumb") else [])
            if pos >= len(strip) or (pos > 0 and it["surface"] not in STRIP_SURFACES):
                continue
            url = strip[pos]
            got = labels.get(url)
            if got is None:
                want_label = shown < MAX_IMAGES and not stop and not NO_CLOVA
                if not want_label and not (SHEET and pos == 0):
                    continue
                data = image_bytes(url)
                if not data:
                    continue
                if SHEET and pos == 0:
                    it["_img"] = data
                if not want_label:
                    continue
                got = clova_image(data, url)
                if SPENT["fatal"]:
                    print(f"사진 읽기가 연달아 실패해 멈춥니다: {SPENT['lastError']}", file=sys.stderr)
                    stop = True
                    continue
                if got is None and SPENT["prompt"] + SPENT["completion"] + 1600 > TOKEN_BUDGET:
                    print("토큰 상한에 닿아 사진 읽기를 멈춥니다.")
                    stop = True
                    continue
                shown += 1
                if not got:
                    continue
                labels[url] = got
            if pos == 0:
                it["labels"] = got
            else:
                it.setdefault("stripLabels", {})[str(pos + 1)] = got

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if SHEET:
        for surface in ("tab", "all", "mate", "mine"):
            sel = [it for it in items if it["surface"] == surface and it.get("_img")]
            contact_sheet(sel[:60], OUT / f"_sheet_{surface}.jpg")

    keep = [{k: v for k, v in it.items() if not k.startswith("_")} for it in items]
    summary = {
        "generatedAt": now, "model": MODEL, "keywords": words,
        "posts": len(keep), "labeled": sum(1 for it in keep if it.get("labels")),
        "groups": groups(keep),
        "photosMedian": {s: statistics.median([it["photos"] for it in keep if it["surface"] == s and it.get("photos")] or [0])
                         for s in ("tab", "all", "mate", "mine")},
    }
    (OUT / "results.json").write_text(json.dumps(keep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    won = write_usage(now)
    print(f"사진 {SPENT['calls']}장 읽음 · 입력 {SPENT['prompt']:,} + 출력 {SPENT['completion']:,}토큰 · 약 {won:,.0f}원(어림)")
    if SPENT["fatal"]:
        sys.exit(1)      # 결과는 남겼다. 실행은 빨갛게 보이게 한다.


if __name__ == "__main__":
    main()
