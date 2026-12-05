"""네이버 통합검색 화면을 칸별로 갈라 읽는다 (2026-12-06).

통합검색 화면은 칸이 여러 개다. 칸마다 HTML에 data-meta-ssuid-extra="fender_renderer-<이름>"이 붙는다.
  review       블로그·카페 후기 칸. 글마다 사진 10장 줄이 붙는 그 칸이다. '통합검색에 떴다'는 보통 여기.
  ai_briefing  AI 브리핑. 답 밑에 인용한 블로그 글이 붙는다.
  intentblock  주제별 블로그 묶음(예: '스타벅스 신메뉴 후기').
  influencer   인플루언서 글.
  fuq          함께 많이 찾는 질문.
  image        이미지 칸. 사진 한 장씩만 보이고, 누르면 그 글로 간다.
  그 밖에 video, qra, web, news, kin ...

예전 코드(thumbs.py, track_ranks.py)는 화면 위에서부터 블로그 주소를 순서대로 셌다.
그래서 '성수 카페'처럼 이미지 칸이 후기 칸보다 먼저 나오는 검색어는 이미지 칸의 블로그 20개가
'1~20위'로 잡혔고, '스타벅스 신메뉴'는 AI 브리핑이 인용한 글이 1위로 잡혔다. 이제 칸 이름으로 갈라 읽는다.
"""

import re

SEC_RE = re.compile(r'data-meta-ssuid-extra="fender_renderer-([A-Za-z_]+)"')
POST_RE = re.compile(r"https://(?:m\.)?blog\.naver\.com/([A-Za-z0-9_\-]+)/(\d{9,})")
MAIN = "review"
# 사람이 '통합검색에 내 글이 보인다'고 느끼는 칸들(이미지 칸은 사진 한 장뿐이라 따로 센다)
VISIBLE = ("review", "ai_briefing", "intentblock", "influencer", "fuq")


def unescape(html):
    return html.replace("\\u002F", "/").replace("\\u002f", "/")


def sections(html):
    """{칸 이름: [(블로그, 글번호), ...]}. 칸 안에서는 위에서부터, 같은 글은 한 번만.

    같은 이름의 칸이 여러 번 나오면(후기 칸은 카드마다 붙기도 한다) 이어 붙인다.
    '브랜드 콘텐츠'(광고)가 든 후기 칸은 'brand'로 따로 둔다. '_order'에 칸이 처음 나온 차례를 둔다.
    """
    html = unescape(html or "")
    marks = [(m.start(), m.group(1)) for m in SEC_RE.finditer(html)]
    out, order = {}, []
    for i, (start, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(html)
        seg = html[start:end]
        if name == MAIN and "브랜드 콘텐츠" in seg[:20000]:
            name = "brand"
        lst = out.setdefault(name, [])
        if name not in order:
            order.append(name)
        for m in POST_RE.finditer(seg):
            key = (m.group(1), m.group(2))
            if key not in lst:
                lst.append(key)
    out["_order"] = order
    out["_ai"] = "ai_briefing" in order
    return out


def main_posts(html):
    """후기 칸의 블로그 글만 위에서부터. 칸 표시가 하나도 없는 화면(블로그 탭 등 옛 꼴)이면 화면 전체 차례."""
    secs = sections(html)
    if secs["_order"]:
        return secs.get(MAIN, [])
    seen = []
    for m in POST_RE.finditer(unescape(html or "")):
        key = (m.group(1), m.group(2))
        if key not in seen:
            seen.append(key)
    return seen


def where(secs, blog_id, log_no=None):
    """한 블로그(또는 그 글)가 어느 칸에 몇 번째로 나왔나. {'review': 2, 'ai_briefing': 1, ...}

    review 자리는 후기 칸 안에서 '블로그' 기준 몇 번째인지(같은 블로그 글이 둘이면 앞의 것).
    """
    got = {}
    for name, items in secs.items():
        if name.startswith("_"):
            continue
        blogs = []
        for b, n in items:
            if b not in blogs:
                blogs.append(b)
            if b == blog_id and (log_no is None or n == log_no):
                got[name] = blogs.index(b) + 1
                break
    return got
