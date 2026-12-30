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
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import serp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "thumbs"
# 12/6부터 Claude가 찾은 카페·맛집 메이트(found.txt)를 쓴다. MJ가 고른 18곳은 레시피·여행 등 분야가 섞여 있었다.
MATE_BLOGS = ROOT / "analysis" / "mate" / "found.txt"
if not MATE_BLOGS.exists():
    MATE_BLOGS = ROOT / "analysis" / "mate" / "blogs.txt"
STOP_AFTER = date(2026, 12, 28)

_env = lambda k, d: (os.environ.get(k) or "").strip() or d
MY_BLOG = _env("MY_BLOG_IDS", "haranalice").split(",")[0].strip()
KEYWORD_LIMIT = int(_env("KEYWORD_LIMIT", "60"))     # 검색어 몇 개까지
TOP_N = int(_env("TOP_N", "10"))                      # 검색어마다 몇 위까지
MATE_POSTS = int(_env("MATE_POSTS", "6"))             # 메이트 블로그마다 최근 글 몇 편(35곳이라 6편)
MY_POSTS = int(_env("MY_POSTS", "40"))                # 내 글 몇 편
MAX_IMAGES = int(_env("MAX_IMAGES", "50"))            # 이번 회차에 HCX에 보여 줄 사진 수 상한
# 통합검색은 글마다 사진 한 장이 아니라 사진 줄(대표 사진 + 본문 1~9번째, 10장)을 보여 준다
# (2026-12-04 확인). 폰 화면에 먼저 보이는 앞 몇 장을 읽는다. 1이면 대표 사진만 읽는다.
STRIP_N = max(1, int(_env("STRIP_N", "4")))
# 사진 줄은 통합검색에서 보인다. 블로그탭은 썸네일 한 장이라 2번째 장부터는 이 묶음만 읽는다.
STRIP_SURFACES = tuple(s.strip() for s in _env("STRIP_SURFACES", "all,mine,mate").split(",") if s.strip())
TOKEN_BUDGET = int(_env("TOKEN_BUDGET", "100000"))
import clova  # noqa: E402
TOKEN_BUDGET = min(TOKEN_BUDGET, clova.cap_tokens())    # 전체 상한(clova.py)을 넘지 않게
WORKERS = max(1, int(_env("WORKERS", "4")))           # 사진 몇 장을 나란히 읽을까
# GitHub 작업은 6시간(워크플로 상한 330분)이 넘으면 끊기고, 끊기면 아무것도 안 남는다.
# 사진 읽기는 이 시간이 지나면 멈추고 읽은 데까지 남긴다(뒤에 메뉴 리포트·커밋 시간을 남겨 둠).
TIME_LIMIT_MIN = int(_env("TIME_LIMIT_MIN", "280"))
T0 = time.time()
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
    """검색 결과의 블로그 후기 칸 글을 위에서부터 순서대로. 빈 화면이면 쉬었다 다시.

    12/6까지는 화면 전체에서 블로그 주소를 순서대로 셌다. 그래서 통합검색에서 이미지 칸이 후기 칸보다
    먼저 나오는 검색어('성수 카페' 등)는 이미지 칸 블로그가 '1~10위'로 잡혔다. 이제 칸별로 읽는다(serp.py)."""
    q = urllib.parse.quote(query)
    url = (f"https://search.naver.com/search.naver?query={q}" if surface == "all"
           else f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q}")
    for attempt in range(3):
        try:
            html = get(url)
        except Exception:
            html = ""
        seen = serp.main_posts(html)
        if seen or serp.sections(html)["_order"]:
            return seen[:TOP_N]                 # 화면은 읽었는데 후기 칸이 없으면 빈 목록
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
         "unparsed": 0, "samples": [], "finish": {}, "retries": 0, "budgetStop": False}
_LOCK = threading.Lock()
IMAGE_GUESS = 1200      # 사진 한 장 입력 토큰 어림(공식 예시 843). 첫 응답부터 실제 값으로 바꾼다.

# 12/5 빠른 점검에서 41장 중 23장이 JSON 대신 설명 문장('카페 내부를 보여주는 사진입니다.')이나
# '* 종류: 음식' 같은 목록으로 답했다. 보기를 '|'로 늘어놓은 틀을 주면 틀을 베끼거나 풀어서 설명했다.
# 그래서 보기는 따로 적고, 값을 채운 예시 한 줄을 그대로 따라 쓰게 한다.
SYSTEM = """너는 사진 분류기다. 답은 언제나 { 로 시작해서 } 로 끝나는 JSON 한 개다.
설명 문장, 목록 기호(*, -), 마크다운은 쓰지 않는다. 사진에 보이는 것만 근거로 삼는다."""

ASK = """이 사진은 서울 카페·맛집 블로그 글에 실린 사진이다. 칸마다 보기 중 하나를 골라 JSON 한 개로만 답하라.
종류: 외관, 내부전경, 좌석·창가, 음식, 음료, 디저트·빵, 메뉴판·가격, 사람, 풍경·거리, 글자카드, 여러장모음, 기타
글자(사진 위에 얹은 제목·문구): 없음, 조금, 많음
모음(한 장에 사진 여러 칸): 한장, 여러장
거리: 멀리, 중간, 가까이
사람: 없음, 손만, 있음
밝기: 밝음, 보통, 어두움
계절감: 없음, 크리스마스, 겨울, 가을, 기타
글자내용: 얹은 글자를 그대로 짧게(없으면 빈칸). 한줄: 무엇을 보여 주는지 15자 안팎.
답 예시(이 꼴 그대로, 값만 바꿔서):
{"종류": "음료", "글자": "없음", "글자내용": "", "모음": "한장", "거리": "가까이", "사람": "손만", "밝기": "밝음", "계절감": "없음", "한줄": "라떼 두 잔이 놓인 창가 자리"}"""

STRICT = "\n설명하지 말고 위 예시와 같은 JSON 한 줄만 답하라. 첫 글자는 { 이다."

# 오픈AI 호환 주소의 response_format으로 JSON 꼴을 강제할 수 있는지 시험(probe)에서 먼저 본다.
LABEL_KEYS = ("종류", "글자", "글자내용", "모음", "거리", "사람", "밝기", "계절감", "한줄")
LABEL_SCHEMA = {"type": "object", "properties": {k: {"type": "string"} for k in LABEL_KEYS},
                "required": list(LABEL_KEYS)}


CLOVA_OPENAI_URL = "https://clovastudio.stream.ntruss.com/v1/openai/chat/completions"

# 사진을 넘기는 방식. 12/5 실제로 부르니 dataUri에 base64만 넣으면 40001(Invalid parameter),
# imageUrl에 '?type=w773' 주소를 넣으면 40063(Invalid image url)이 났다. 시험(probe)에서 아래 차례로
# 한 장씩 해 보고, 처음 된 방식으로 그 회차를 돈다. 실패한 시도는 돈이 들지 않는다(400).
PROBE_MODES = ("openaiJson", "dataUriPrefixed", "openai", "imageUrlPlain", "imageUrl", "dataUri")
STRICT_MODES = ("openaiJson",)          # 시험에서 JSON까지 제대로 나와야 통과로 치는 방식
URL_MODES = ("imageUrl", "imageUrlPlain")


def plain_url(url):
    """확장자로 끝나는 사진 주소(물음표 뒤를 뗀다). postfiles는 네이버 밖에서 부르면(Referer 없이)
    막혀서, 같은 경로를 주는 mblogthumb로 바꾼다."""
    return url.split("?")[0].replace("://postfiles.pstatic.net/", "://mblogthumb-phinf.pstatic.net/")


def web_url(url):
    """네이버가 줄여 주는 크기(가로 773)로 받는 사진 주소."""
    return plain_url(url) + "?type=w773"


def clova_request(data, url, mode, strict=False):
    """방식별 (주소, 요청 본문). strict면 'JSON 한 줄만' 다짐을 붙이고 온도를 0으로."""
    b64 = base64.b64encode(data).decode()
    ask = ASK + (STRICT if strict else "")
    temp = 0.0 if strict else 0.1
    if mode in ("openai", "openaiJson"):
        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
                    {"type": "text", "text": ask},
                ]},
            ],
            "max_tokens": 300, "temperature": temp, "top_p": 0.8,
        }
        if mode == "openaiJson":
            payload["response_format"] = {"type": "json_schema",
                                          "json_schema": {"name": "label", "schema": LABEL_SCHEMA}}
        return CLOVA_OPENAI_URL, payload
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
            {"role": "user", "content": [image, {"type": "text", "text": ask}]},
        ],
        "maxTokens": 300, "temperature": temp, "topP": 0.8,
    }


KV_RE = re.compile(r"(종류|글자내용|글자|모음|거리|사람|밝기|계절감|한줄)\s*[:：=]\s*([^\n*]+)")


def parse_label(content):
    """답에서 칸을 읽는다. JSON이 아니어도 '종류: 음식' 같은 줄이 셋 넘게 있으면 받아 준다."""
    m = re.search(r"\{.*\}", content, re.S)
    if m:
        try:
            got = json.loads(m.group(0))
            if isinstance(got, dict):
                return got
        except json.JSONDecodeError:
            pass
    pairs = {}
    for k, v in KV_RE.findall(content):
        pairs.setdefault(k, v.strip().strip('",').strip())
    return pairs if len(pairs) >= 3 else None


def ask(data, url=None, mode=None, strict=False):
    """사진 한 장을 읽힌다. (칸 dict 또는 None, 상태)를 돌려준다.
    상태: ok(읽음) · unparsed(답은 왔는데 칸을 못 읽음) · error(HTTP·연결 오류) · skip(부르지 않음).
    실패해도 멈추지 않고 까닭은 SPENT["lastError"]에 남긴다. 12/4 첫 회차가 50분 모은 뒤 예외로 끝나
    아무것도 못 남긴 뒤로 이렇게 했다. 다섯 번 연달아 HTTP 오류면 SPENT["fatal"]로 사진 읽기만 접는다.
    여러 장을 나란히 읽으므로 SPENT는 _LOCK 안에서만 고친다."""
    with _LOCK:
        if NO_CLOVA or not CLOVA_KEY or date.today() > STOP_AFTER or SPENT["fatal"]:
            return None, "skip"
        used = SPENT["prompt"] + SPENT["completion"]
        per = (SPENT["prompt"] // SPENT["calls"]) if SPENT["calls"] else IMAGE_GUESS
        if used + per + 400 > TOKEN_BUDGET:
            SPENT["budgetStop"] = True
            return None, "skip"
        mode = mode or SPENT["mode"]
    if mode in URL_MODES and not url:
        return None, "skip"
    endpoint, payload = clova_request(data, url, mode, strict)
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
            with _LOCK:
                SPENT["streak"] = 0
            break
        except urllib.error.HTTPError as exc:
            msg = exc.read().decode("utf-8", "replace")[:300]
            with _LOCK:
                SPENT["errors"] += 1
                SPENT["lastError"] = f"{exc.code} {msg}"
            print(f"  HCX 오류 {exc.code}: {msg[:200]}", file=sys.stderr)
            if exc.code == 429 and attempt < 2:      # 잠깐 몰렸다. 쉬었다 같은 사진을 다시.
                time.sleep(20 * (attempt + 1))
                continue
            if exc.code in (401, 403):
                with _LOCK:
                    SPENT["fatal"] = True
        except Exception as exc:
            with _LOCK:
                SPENT["errors"] += 1
                SPENT["lastError"] = f"연결 {exc}"[:300]
            print(f"  HCX 연결 오류: {exc}", file=sys.stderr)
        with _LOCK:
            SPENT["streak"] += 1
            if SPENT["streak"] >= 5:                 # 다섯 번 연달아 실패하면 사진 읽기를 접는다
                SPENT["fatal"] = True
        return None, "error"
    if "choices" in got:            # 오픈AI 호환 응답
        usage = got.get("usage") or {}
        p, c = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        choice = (got.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content") or ""
        finish = choice.get("finish_reason")
    else:
        result = got.get("result") or {}
        usage = result.get("usage") or {}
        p, c = int(usage.get("promptTokens") or 0), int(usage.get("completionTokens") or 0)
        content = (result.get("message") or {}).get("content") or ""
        finish = result.get("finishReason")
    if isinstance(content, list):   # 혹시 조각 목록으로 오면 글자만 잇는다
        content = "".join(x.get("text", "") for x in content if isinstance(x, dict))
    label = parse_label(content)
    with _LOCK:
        SPENT["prompt"] += p
        SPENT["completion"] += c
        SPENT["calls"] += 1
        if strict:
            SPENT["retries"] += 1
        SPENT["finish"][str(finish)] = SPENT["finish"].get(str(finish), 0) + 1
        if label is None:
            # 무슨 말이었는지 몇 개는 그대로 남겨 다음에 고칠 수 있게 한다.
            SPENT["unparsed"] += 1
            if len(SPENT["samples"]) < 12:
                SPENT["samples"].append({"finish": finish, "strict": strict, "text": content[:200]})
    if label is None:
        return None, "unparsed"
    # 보기 목록을 통째로 베껴 답한 칸('외관 | 내부전경 | …')은 모름으로 둔다.
    return {k: ("?" if isinstance(v, str) and v.count("|") >= 2 else v) for k, v in label.items()}, "ok"


def clova_image(data, url=None, mode=None, strict=False):
    """칸만 돌려준다(시험·예전 호출용)."""
    return ask(data, url, mode, strict)[0]


def label_photo(url):
    """사진 한 장: 받아서 읽히고, 칸을 못 읽은 답이면 'JSON 한 줄만' 다짐을 붙여 한 번 더 묻는다.
    돌려주는 값: (주소, 칸 또는 None, HCX를 불렀는지)."""
    data = image_bytes(url)
    if not data:
        return url, None, False
    label, status = ask(data, url)
    if status == "unparsed":
        label, _ = ask(data, url, strict=True)
    return url, label, status != "skip"


# ── 정리 ────────────────────────────────────────────────────────────

FIELDS = ("종류", "글자", "모음", "거리", "사람", "밝기", "계절감")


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
    add("카페·맛집 메이트" if MATE_BLOGS.name == "found.txt" else "메이트", lambda it: it["surface"] == "mate")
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
    """사진 읽기가 되는지 내 글 대표 사진 한 장으로 먼저 본다(장당 2~3원). 방식을 차례로 해 보고 처음
    된 방식으로 돈다. JSON 꼴을 강제하는 방식(openaiJson)은 칸까지 제대로 읽혀야 통과로 친다.
    다 안 되면 50분 모으기 전에 멈춘다."""
    for bid, log in rss(MY_BLOG, 3):
        thumb = (post_info(bid, log) or {}).get("thumb")
        data = image_bytes(thumb) if thumb else b""
        if not data:
            continue
        for mode in PROBE_MODES:
            SPENT["streak"], SPENT["fatal"], SPENT["lastError"] = 0, False, None
            label, status = ask(data, thumb, mode)
            ok = status == "ok" if mode in STRICT_MODES else status in ("ok", "unparsed")
            SPENT["probe"].append({"mode": mode, "ok": ok, "status": status,
                                   "error": None if status in ("ok", "unparsed") else SPENT["lastError"]})
            if ok:
                SPENT["mode"] = mode
                print(f"사진 읽기 시험 통과 ({mode})", flush=True)
                return True
            if str(SPENT["lastError"] or "").startswith(("401", "403")):
                break
        SPENT["fatal"] = True
        return False
    print("시험할 사진을 못 받아 시험 없이 갑니다.", flush=True)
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
                "unparsed": SPENT["unparsed"], "retries": SPENT["retries"], "workers": WORKERS,
                "minutes": round((time.time() - T0) / 60), "timeStop": bool(SPENT.get("timeStop")),
                "finish": SPENT["finish"], "unparsedSamples": SPENT["samples"]})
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
    print(f"검색어 {len(words)}개 × 블로그탭·통합검색 상위 {TOP_N}위", flush=True)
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
    print(f"모은 글 {len(items)}편 (메이트 {len(mates)}곳, 내 글 포함)", flush=True)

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
    # 걸려도 글마다 고르게 들어간다. 한 장에 6~7초 걸려(12/5 실측) WORKERS장씩 나란히 읽는다.
    if SHEET:                           # PC 시험용 사진 모음판
        for it in order:
            if it.get("thumb"):
                it["_img"] = image_bytes(it["thumb"])
    labels, shown, stop = {}, 0, NO_CLOVA
    started = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for pos in range(STRIP_N):
            if stop:
                break
            todo = []
            for it in order:
                strip = it.get("_strip") or ([it["thumb"]] if it.get("thumb") else [])
                if pos >= len(strip) or (pos > 0 and it["surface"] not in STRIP_SURFACES):
                    continue
                if strip[pos] not in labels and strip[pos] not in todo:
                    todo.append(strip[pos])
            todo = todo[:max(0, MAX_IMAGES - shown)]
            step = WORKERS * 10
            for k in range(0, len(todo), step):
                for url, got, called in pool.map(label_photo, todo[k:k + step]):
                    shown += called
                    if got:
                        labels[url] = got
                # 다짐해서 다시 물어도 칸이 거의 안 읽히면 돈과 시간만 든다. 40장 넘게 읽고도 다섯에
                # 하나도 안 읽히면 멈추고, 못 읽은 답 원문(unparsedSamples)을 보고 고친다.
                if shown >= 40 and len(labels) < shown * 0.2:
                    SPENT["lastError"] = f"칸이 거의 안 읽힘({len(labels)}/{shown}) — unparsedSamples를 볼 것"
                    print(SPENT["lastError"], file=sys.stderr, flush=True)
                    SPENT["fatal"] = True
                if (time.time() - T0) / 60 > TIME_LIMIT_MIN:
                    print(f"{TIME_LIMIT_MIN}분이 지나 사진 읽기를 멈추고 읽은 데까지 남깁니다.", flush=True)
                    SPENT["timeStop"] = True
                if SPENT["fatal"] or SPENT["budgetStop"] or SPENT.get("timeStop"):
                    break
                if k and k % (step * 5) == 0:
                    print(f"    … {shown}장 · {(time.time() - started) / 60:.0f}분", flush=True)
            print(f"  {pos + 1}번째 사진까지: {shown}장 읽음 · 칸 읽힘 {len(labels)}장 · "
                  f"{(time.time() - started) / 60:.0f}분", flush=True)
            if SPENT["fatal"]:
                print(f"사진 읽기가 연달아 실패해 멈춥니다: {SPENT['lastError']}", file=sys.stderr, flush=True)
                stop = True
            elif SPENT["budgetStop"] or SPENT.get("timeStop") or shown >= MAX_IMAGES:
                print("토큰·장수·시간 상한에 닿아 사진 읽기를 멈춥니다.", flush=True)
                stop = True
    for it in order:
        strip = it.get("_strip") or ([it["thumb"]] if it.get("thumb") else [])
        for pos, url in enumerate(strip[:STRIP_N]):
            got = labels.get(url)
            if not got or (pos > 0 and it["surface"] not in STRIP_SURFACES):
                continue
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
