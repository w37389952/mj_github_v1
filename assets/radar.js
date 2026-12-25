/* 서울 신상 레이더 공용 그림과 부품 (2026-12-25 새 단장)
   신상 찾기·글쓰기·순위·분석 네 쪽이 같이 쓴다.
   그림에는 한글을 쓰지 않는다. 고양이도 가게 표시도 지어낸 옛 글자와 문양, 휘날리는 선으로 그린다. */
(function () {
"use strict";
const R = window.Radar = {};
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
const night = window.matchMedia("(prefers-color-scheme: dark)");
const SVGNS = "http://www.w3.org/2000/svg";

/* ── 자잘한 도구 ─────────────────────────────────────────── */
R.hash = s => {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
};
/** 같은 씨앗이면 늘 같은 차례로 나오는 난수. 같은 가게는 어디서 봐도 같은 그림이다. */
R.rng = seed => () => {
  seed = (seed + 0x6D2B79F5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const token = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const n1 = v => Math.round(v * 10) / 10;
const poly = q => "M" + q.map(p => n1(p[0]) + " " + n1(p[1])).join("L") + "Z";

/* ── 획 ──────────────────────────────────────────────────── */
/** 점을 모두 지나는 부드러운 선을 잘게 나눈다. */
function trace(pts, per = 9) {
  if (pts.length === 2) {
    const [a, b] = pts;
    return Array.from({ length: per + 1 }, (_, i) => [a[0] + (b[0] - a[0]) * i / per, a[1] + (b[1] - a[1]) * i / per]);
  }
  const p = [pts[0], ...pts, pts[pts.length - 1]], out = [];
  for (let i = 1; i < p.length - 2; i++) for (let j = 0; j < per; j++) {
    const t = j / per, a = p[i - 1], b = p[i], c = p[i + 1], d = p[i + 2];
    out.push([0, 1].map(k => .5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t
      + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t * t * t)));
  }
  out.push(pts[pts.length - 1]);
  return out;
}
/** 납작한 펜촉으로 쓴 획. 내려긋는 데는 굵고 가로로 가는 데는 가늘다. */
function pen(line, w, { thin = .42, nib = -.7, ends = .55 } = {}) {
  const a = [], b = [], n = line.length - 1;
  line.forEach((p, i) => {
    const q = line[Math.max(0, i - 1)], s = line[Math.min(n, i + 1)];
    const dx = s[0] - q[0], dy = s[1] - q[1], d = Math.hypot(dx, dy) || 1, t = Math.min(i, n - i) / n;
    const h = w / 2 * (thin + (1 - thin) * Math.abs(Math.sin(Math.atan2(dy, dx) - nib))) * (ends + (1 - ends) * Math.min(1, t * 5));
    a.push([p[0] - dy / d * h, p[1] + dx / d * h]);
    b.push([p[0] + dy / d * h, p[1] - dx / d * h]);
  });
  return poly(a.concat(b.reverse()));
}
const dot = (x, y, r) => poly(Array.from({ length: 9 }, (_, i) => {
  const a = i / 9 * 6.283 + .3;
  return [x + Math.cos(a) * r, y + Math.sin(a) * r * .9];
}));
/** 휘날리는 줄기. 끝으로 갈수록 가늘고, 바람 쪽으로 잔털이 붙는다. */
function wisp(p, w, n = 0, dir = 1) {
  const l = trace(p, 14);
  let d = pen(l, w, { thin: .75, ends: .12 });
  for (let j = 0; j < n; j++) {
    const i = Math.round((.5 + j * .42 / n) * (l.length - 1)), q = l[i], s = l[Math.max(0, i - 1)];
    const a = Math.atan2(q[1] - s[1], q[0] - s[0]) - dir * 2.4, L = w * (3.6 - j * .5);
    d += pen(trace([q, [q[0] + Math.cos(a) * L * .55, q[1] + Math.sin(a) * L * .55],
      [q[0] + Math.cos(a + .35 * dir) * L, q[1] + Math.sin(a + .35 * dir) * L]], 4), w * .7, { thin: .8, ends: .2 });
  }
  return d;
}

/* ── 지어낸 옛 글자 ──────────────────────────────────────────
   뜻도 소리도 없다. 높이 100, 바닥 0, 위가 +. s는 획(점들), o는 점(x, y, 크기). */
const circ = (x, y, rx, ry = rx) => Array.from({ length: 9 }, (_, i) => {
  const a = 6.45 * i / 8;
  return [x + Math.cos(a) * rx, y + Math.sin(a) * ry];
});
const spin = (x, y, r0, r1, turns, from = 0) => Array.from({ length: 13 }, (_, i) => {
  const t = i / 12, a = from + turns * 6.283 * t, r = r0 + (r1 - r0) * t;
  return [x + Math.cos(a) * r, y + Math.sin(a) * r];
});
const ABC=[
 { w: 64, s: [[[24,-4],[27,50],[25,104]],[[26,98],[42,110],[64,92]],[[26,66],[42,76],[60,60]],[[26,40],[12,48],[2,36]]]},
 { w: 66, s: [[[62,100],[36,104],[14,72],[10,28],[34,0],[58,16],[52,44],[26,42],[14,22]]],o:[[62,74,5]]},
 { w: 72, s: [[[36,-6],[37,96]],[[6,92],[12,52],[36,42],[62,54],[68,94]]],o:[[37,113,5]]},
 { w: 70, s: [circ(35,40,30,33)],o:[[35,40,8]]},
 { w: 62, s: [[[8,96],[52,86]],[[52,86],[14,56]],[[14,56],[58,42]],[[58,42],[10,-6]]]},
 { w: 74, s: [[[4,84],[24,98],[46,84],[70,98]],[[38,90],[34,34],[44,0],[64,8]]],o:[[14,34,5]]},
 { w: 80, s: [[[2,10],[34,66],[70,52],[72,18],[40,6],[4,62]]]},
 { w: 70, s: [[[34,-8],[36,106]],[[35,84],[64,100]],[[35,56],[66,72]],[[35,28],[62,42]],[[35,84],[8,98]],[[35,56],[4,70]],[[35,28],[8,40]]]},
 { w: 62, s: [[[44,104],[12,76],[10,28],[42,-4]],[[60,90],[36,68],[34,38],[58,14]]]},
 { w: 66, s: [[[14,-6],[20,50],[14,104]],[[50,-8],[56,50],[50,106]],[[16,80],[54,82]],[[18,50],[56,52]],[[16,20],[54,22]]]},
 { w: 78, s: [[[2,58],[20,80],[38,60],[56,40],[76,62]],[[2,22],[20,44],[38,24],[56,4],[76,26]]],o:[[38,98,6]]},
 { w: 72, s: [[[36,-2],[36,102]],[[6,62],[22,78],[36,102]],[[66,62],[50,78],[36,102]]],o:[[12,24,5],[60,24,5]]},
 { w: 58, s: [circ(30,80,20,20),[[30,60],[30,-8]],[[30,8],[56,4]],[[30,28],[50,25]]]},
 { w: 76, s: [spin(38,42,3,38,1.8,2.4)]},
 { w: 74, s: [[[10,-4],[10,50],[36,90],[62,50],[64,-4]],[[36,36],[37,62]],[[24,-2],[25,30],[37,44],[49,30],[50,-2]]]},
 { w: 80, s: [[[40,100],[6,10]],[[6,10],[74,10]],[[40,100],[74,10]],[[26,10],[20,-14]],[[56,10],[62,-14]]],o:[[40,40,7]]},
 { w: 84, s: [[[2,42],[40,76],[82,44]],[[2,42],[42,10],[82,44]]],o:[[41,43,10]]},
 { w: 76, s: [[[10,8],[64,90]],[[66,8],[10,90]],[[38,-6],[38,104]],[[2,49],[74,49]]]},
 { w: 76, s: [[[38,-6],[38,56],[10,102]],[[38,54],[66,102]],[[38,58],[38,108]],[[18,18],[58,20]]]},
 { w: 66, s: [[[6,100],[34,60],[58,28],[36,-6],[12,24],[34,58],[62,102]]]},
 { w: 56, s: [[[30,106],[10,84],[42,62],[12,40],[42,20],[22,-8]]],o:[[46,94,5],[8,8,5]]},
 { w: 76, s: [[[12,0],[14,58]],[[62,0],[62,58]],[[2,56],[38,98],[74,56]],[[2,56],[74,56]]],o:[[38,28,7]]},
 { w: 70, s: [[[34,-14],[35,104]],[[35,88],[50,94],[68,82]],[[35,62],[50,70],[68,58]],[[35,88],[20,92],[4,78]],[[34,60],[18,64],[4,50]]]},
 { w: 66, s: [circ(33,56,25,42),[[10,70],[56,70]],[[10,44],[56,44]],[[33,14],[33,-16]]]},
 { w: 86, s: [[[2,44],[18,10],[62,8],[84,46]],[[41,10],[43,106]],[[43,102],[72,70],[45,56]],[[20,24],[64,23]]]},
 { w: 88, s: [[[4,8],[18,52],[32,10],[46,56],[60,10],[74,52],[86,8]]],o:[[18,78,5.5],[46,84,5.5],[74,78,5.5]]},
 { w: 60, s: [[[30,-14],[30,56]],[[6,38],[54,40]],[[30,56],[12,78],[30,104],[48,78],[30,56]]]},
 { w: 88, s: [[[8,14],[20,48],[44,60],[68,48],[80,14]],[[8,14],[80,14]],[[44,68],[44,104]],[[22,60],[8,88]],[[66,60],[82,88]]]},
 { w: 90, s: [[[2,70],[40,82],[66,44],[88,16]],[[2,20],[40,8],[66,46],[88,76]]],o:[[20,50,6]]},
 { w: 80, s: [circ(40,46,34,36),circ(40,46,16,17)],o:[[40,46,4]]},
];
/** 글자 하나를 (x, y)에 a만큼 돌려 k 크기로 놓는다. */
function put(g, x, y, a, k, r, W = 8.4, lean = .2, per = 5) {
  const c = Math.cos(a), s = Math.sin(a), w = W / 100 * k;
  const T = ([u, v]) => {
    u = (u - g.w / 2) / 100; v = (v - 46) / 100; u += v * lean; u *= k; v *= k;
    return [x + u * c + v * s, y + u * s - v * c];
  };
  let d = "";
  g.s.forEach(p => { d += pen(trace(p.map(q => T([q[0] + (r() - .5) * 4, q[1] + (r() - .5) * 4])), per), w); });
  (g.o || []).forEach(o => { const q = T(o); d += dot(q[0], q[1], o[2] / 100 * k); });
  return d;
}
/** 길을 따라 글자를 늘어놓는다. 바깥쪽이 글자의 위가 되게 시계 방향으로 준다. */
function chain(pts, k, r, gap = .12, W) {
  const line = trace(pts, 16), L = [0];
  for (let i = 1; i < line.length; i++) L.push(L[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
  const total = L[L.length - 1], seq = [];
  let s = 0, last = -1;
  for (let guard = 0; guard < 200; guard++) {
    const i = Math.floor(r() * ABC.length);
    if (i === last) continue;
    const adv = (ABC[i].w / 100 + gap) * k;
    if (s + adv > total + k * .2) break;
    last = i; seq.push([ABC[i], adv]); s += adv;
  }
  const slack = seq.length ? (total - s) / seq.length : 0;
  let at = 0, d = "";
  seq.forEach(([g, adv]) => {
    const m = at + (adv + slack) / 2;
    at += adv + slack;
    let i = 1;
    while (i < L.length - 1 && L[i] < m) i++;
    const t = (m - L[i - 1]) / (L[i] - L[i - 1] || 1), p = line[i - 1], q = line[i];
    d += put(g, p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, Math.atan2(q[1] - p[1], q[0] - p[0]), k, r, W, .2, 8);
  });
  return d;
}

/* ── 그림 문자 ───────────────────────────────────────────────
   갑골문처럼 물건을 본떴다. 가게는 파는 것으로(잔, 빵, 병, 그릇, 국수, 생선, 불, 술잔, 접시),
   탭은 하는 일로(문, 간판, 자리, 글, 사진) 그린다. 옆의 작은 글자 둘은 가게 이름에서 나온 이름표다. */
const pick = (r, a) => a[Math.floor(r() * a.length)];
const steam = (r, n, x = 46, y = 70) => Array.from({ length: n }, (_, i) => {
  const X = x + (i - (n - 1) / 2) * 17;
  return [[X, y], [X + 7, y + 10], [X - 5, y + 22], [X + 3, y + 34 + r() * 8]];
});
const PIC={
 cup:r=>({s:[[[12,58],[17,22],[32,4],[58,4],[73,22],[78,58]],[[8,58],[45,65],[82,58]],[[8,58],[45,50],[82,58]],[[77,48],[99,48],[95,22],[72,22]],...(r()>.4?[[[8,-10],[46,-15],[86,-10]]]:[]),...steam(r,1+Math.floor(r()*3)),...pick(r,[[],[[[26,34],[34,24],[42,34],[50,24],[58,34],[66,25]]],[[[22,34],[46,28],[69,34]],[[25,24],[46,18],[66,24]]],[spin(46,28,2,12,1.4)]])],o:pick(r,[[],[[32,26,5],[46,22,5],[60,26,5]]])}),
 loaf:r=>pick(r,[()=>({s:[[[8,6],[2,40],[24,74],[64,78],[96,46],[92,6]],[[4,6],[96,6]],...[26,46,66].map(x=>[[x,66],[x+6,48],[x+3,36]])],o:pick(r,[[],[[16,28,4],[84,28,4]]])}),
   ()=>({s:[[[0,10],[12,58],[50,84],[88,58],[100,10]],[[0,10],[28,32],[50,38],[72,32],[100,10]],[[28,72],[32,34]],[[50,82],[50,40]],[[72,72],[68,34]],[[10,46],[16,24]],[[90,46],[84,24]]]}),
   ()=>({s:[circ(50,44,46,40),circ(50,46,15,13),[[18,62],[26,54]],[[72,18],[80,24]]],o:[[26,30,4.5],[44,14,4.5],[74,64,4.5],[50,74,4.5]]}),
   ()=>({s:[[[2,8],[2,44],[96,44],[96,8],[2,8]],[[2,44],[44,78],[96,44]],[[2,26],[96,26]]],o:[[46,90,8]]})])(),
 jar:r=>({s:[[[26,66],[12,52],[10,12],[24,-6],[66,-6],[80,12],[78,52],[64,66]],[[28,66],[28,78]],[[62,66],[62,78]],[[20,79],[70,79]],[[24,80],[26,96],[64,96],[66,80]],...pick(r,[[[[14,36],[30,44],[46,34],[62,44],[77,36]]],[[[24,40],[66,40]],[[24,14],[66,14]],[[24,40],[24,14]],[[66,40],[66,14]]],[]])],o:pick(r,[[[30,14,6],[48,20,6],[62,10,6]],[[45,27,7]],[[28,24,5],[45,14,5],[60,26,5],[45,38,5]]])}),
 bowl:r=>({s:[[[4,50],[14,14],[36,-2],[62,-2],[84,14],[94,50]],[[-2,50],[100,50]],[[34,-4],[31,-14],[67,-14],[64,-4]],...pick(r,[[[[16,52],[28,74],[50,82],[72,74],[84,52]]],steam(r,3,49,62),[[[20,52],[34,68],[48,56],[62,70],[80,53]],[[66,62],[98,100]]]]),...pick(r,[[[[20,28],[32,20],[44,28],[56,20],[68,28],[78,21]]],[[[14,32],[49,24],[84,32]]],[]])],o:pick(r,[[],[[36,66,4.5],[52,70,4.5],[66,64,4.5]],[[49,12,6]]])}),
 noodle:r=>({s:[[[4,42],[14,8],[36,-6],[62,-6],[84,8],[94,42]],[[-2,42],[100,42]],[[104,104],[34,70]],[[108,92],[36,62]],[[38,66],[34,54],[42,42]],[[50,72],[46,56],[54,42]],[[62,78],[59,60],[66,42]],[[20,22],[34,14],[48,22],[62,14],[78,22]]]}),
 fish:r=>({s:[[[2,42],[30,70],[66,54],[98,78]],[[2,42],[30,14],[66,32],[98,6]],[[98,78],[88,42],[98,6]],[[32,64],[40,42],[32,20]],...pick(r,[[[[50,54],[56,43],[50,30]],[[64,49],[69,42],[64,35]]],[[[46,42],[82,42]],[[54,52],[54,32]],[[66,50],[66,34]]]])],o:[[20,48,5]]}),
 fire:r=>({s:[[[52,106],[24,72],[14,34],[34,4],[60,2],[82,28],[78,58],[64,74],[60,56]],[[46,58],[34,34],[46,14],[60,26],[54,44]],[[0,-10],[96,-10]],...(r()>.5?[[[10,-10],[4,-24]],[[86,-10],[92,-24]]]:[])],o:r()>.5?[[96,84,4.5],[4,72,4.5]]:[]}),
 mug:r=>({s:[[[12,66],[16,-4]],[[68,66],[64,-4]],[[14,-4],[66,-4]],[[68,54],[94,54],[92,14],[65,10]],[[8,66],[6,86],[24,90],[30,78],[42,96],[56,80],[72,90],[74,66]],[[8,66],[74,66]],...pick(r,[[[[32,52],[33,12]],[[48,52],[47,12]]],[]])],o:[[30,30,4.5],[44,44,4.5],[50,20,4.5]]}),
 plate:r=>({s:[circ(50,44,30,30),circ(50,44,17,17),[[6,-14],[7,60]],[[-4,100],[-3,72],[7,60],[17,72],[18,100]],[[7,62],[7,100]],[[94,-14],[95,102],[84,70],[86,48],[95,44]]],o:r()>.5?[[50,44,5]]:[]}),
};
Object.assign(PIC, {
  door: () => ({ s: [[[14, -6], [14, 98]], [[14, 98], [72, 98]], [[72, 98], [72, -6]], [[14, 98], [46, 84]], [[46, 84], [46, -18]], [[46, -18], [14, -6]], [[84, 92], [98, 104]], [[86, 68], [104, 70]], [[84, 44], [98, 34]]], o: [[38, 34, 5]] }),
  sign: () => ({ s: [[[8, -10], [8, 102]], [[8, 92], [84, 92]], [[30, 92], [30, 76]], [[72, 92], [72, 76]], [[18, 76], [86, 76]], [[86, 76], [86, 22]], [[86, 22], [18, 22]], [[18, 22], [18, 76]], [[34, 58], [68, 58], [58, 67]], [[70, 40], [36, 40], [46, 31]]] }),
  pin: () => ({ s: [[[45, 0], [16, 48], [20, 84], [46, 98], [72, 84], [76, 48], [47, 0]], circ(46, 64, 12), [[8, 4], [20, -12], [46, -18], [74, -12], [86, 4]]], o: [[46, 64, 4]] }),
  page: () => ({ s: [[[14, -6], [14, 92]], [[14, 92], [68, 92]], [[14, -6], [68, -6]], [[68, 92], [68, 66]], [[68, 18], [68, -6]], [[26, 72], [54, 72]], [[26, 54], [48, 54]], [[26, 36], [42, 36]], [[104, 102], [78, 66], [56, 16]], [[104, 102], [92, 60], [64, 34]], [[92, 84], [76, 76]]] }),
  lens: () => ({ s: [[[4, 6], [4, 70]], [[4, 70], [26, 72], [34, 88], [60, 88], [68, 72], [92, 70]], [[92, 70], [92, 6]], [[92, 6], [4, 6]], circ(48, 38, 21), circ(48, 38, 9)], o: [[78, 57, 4.5]] }),
});
const sticker = (d, box, cls, halo) =>
  `<svg class="mark ${cls || ""}" viewBox="${box}" aria-hidden="true" focusable="false"><path stroke-width="${halo}" d="${d}"/></svg>`;
const drawn = new Map();
/** 가게 하나의 표시. 이름이 같으면 늘 같은 그림이다. */
R.mark = function (name, kind, cls) {
  const key = kind + "|" + name;
  let d = drawn.get(key);
  if (!d) {
    const r = R.rng(R.hash(name || "")), g = (PIC[kind] || PIC.bowl)(r);
    d = put({ w: 92, s: g.s, o: g.o }, 25, 31, 0, 38, r, 8.6, .06)
      + put(pick(r, ABC), 55, 17, 0, 17, r, 11) + put(pick(r, ABC), 54, 40, 0, 17, r, 11);
    drawn.set(key, d);
  }
  return sticker(d, "0 0 66 58", cls, 9.5);
};
/** 이름표 없는 그림만. 탭과 빈 화면에 쓴다. */
R.icon = function (kind, cls) {
  const r = R.rng(R.hash(kind));
  return sticker(put({ w: 92, ...PIC[kind](r) }, 28, 29, 0, 42, r, 8.4, .06), "0 0 56 56", cls, 10);
};

/* 업종 말 → 그림. 업종을 먼저 보고, 없으면 상호, 그래도 없으면 신고 구분을 본다. */
const KINDS = [
  ["loaf", /제과|베이커리|빵|도넛|케이크|디저트|베이글|떡(?!볶)|쿠키|타르트|과자|아이스크림/],
  ["mug", /호프|맥주|주점|술집|포차|와인|위스키|칵테일|정종|소주|하이볼|비어/],
  ["fish", /횟집|숙성회|물회|방어|생선|해물|해산물|초밥|스시|일식|참치(?!.{0,6}김밥)|장어|복어|꽃게|대게|조개|굴찜|과메기|이자카야|오마카세/],
  ["fire", /숯불|육류|고기|갈비|삼겹|곱창|막창|구이|치킨|통닭|닭/],
  ["noodle", /중국|중식|국수|라멘|우동|냉면|쌀국수|베트남|마라|짬뽕|소바|파스타/],
  ["plate", /양식|이탈리|피자|버거|패스트푸드|외국음식|뷔페|레스토랑|스테이크|멕시|브런치|프랑스|샐러드|샌드위치|토스트|크레페/],
  ["bowl", /김밥|떡볶이|분식|만두|국밥|백반|도시락|덮밥|비빔밥|찌개|족발|보쌈|해장|순대/],
  ["jar", /즉석판매|반찬|로스팅|로스터|원두|수제청/],
  ["cup", /카페|까페|커피|찻집|다방|티룸|휴게음식점|에스프레소/],
];
const VAGUE = /기타|즉석판매|일반조리|휴게|편의점|백화점|음식점$|호프\/통닭/;     // 무엇을 파는지 알려 주지 않는 업종
const kindIn = R.kindIn = t => { const hit = t && KINDS.find(k => k[1].test(t)); return hit ? hit[0] : ""; };
R.kindOf = p => {
  if (p.link !== undefined) return kindIn(p.title) || kindIn(p.description) || "cup";
  const biz = p.bizType || "", clear = !VAGUE.test(biz) && kindIn(biz);
  return clear || kindIn(p.name) || kindIn(biz) || kindIn(p.category) || "bowl";
};
R.KIND_NAMES = { cup: "카페", loaf: "빵·디저트", plate: "양식", bowl: "식당", noodle: "면·중식", fish: "일식·해물", fire: "고기·치킨", mug: "술집", jar: "즉석판매" };

/* ── 줄무늬 천 ───────────────────────────────────────────────
   cols: [{x, w, cls, dip}] — 줄 가운데 자리와 굵기. 손으로 오린 것처럼 양 가장자리가 따로 논다.
   dip은 끝자락을 노랗게 물들일 몫(0~1)이다. */
const hem = x => 4 + 2.1 * Math.sin(x / 67 + .6) + 1.3 * Math.sin(x / 21);
R.weave = function (svg, w, h, cols, tail = 7) {
  const sway = (x, y) => Math.min(1, y / 42) * (4.6 * Math.sin(y / 27 + x / 88) + 2.4 * Math.sin(y / 11.5 + x / 31))
    + 9 * (y / h) * Math.sin(x / 270 + 1.1);
  const bottom = x => h - tail + 2.6 * Math.sin(x / 83 + 2) + 1.7 * Math.sin(x / 29);
  let base = `M0 ${n1(hem(0))}`;
  for (let x = 12; x < w + 12; x += 12) base += `L${Math.min(x, w)} ${n1(hem(Math.min(x, w)))}`;
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.innerHTML = `<path class="cloth-base" d="${base}V${h}H0Z"/>` + cols.map((c, i) => {
    if (c.w <= 0) return "";
    const r = R.rng(R.hash("줄" + (c.key || i))), a = [], b = [], end = bottom(c.x);
    let ea = 0, eb = 0;
    for (let y = hem(c.x) - 2; ; y += 7) {
      const yy = Math.min(y, end), jag = Math.min(1.5, c.w * .16);
      ea = ea * .55 + (r() - .5) * jag * 1.6; eb = eb * .55 + (r() - .5) * jag * 1.6;
      const s = c.x + sway(c.x, yy);
      a.push([s - c.w / 2 + ea, yy]); b.push([s + c.w / 2 + eb, yy]);
      if (yy >= end) break;
    }
    const cut = n1(100 - 100 * (c.dip || 0)) + "%";
    return (c.dip ? `<linearGradient id="dip${i}" x1="0" y1="0" x2="0" y2="1"><stop class="dry" offset="${cut}"/><stop class="wet" offset="${cut}"/></linearGradient>` : "")
      + `<path class="stripe ${c.cls || ""}"${c.dip ? ` style="fill:url(#dip${i})"` : ""} d="${poly(a.concat(b.reverse()))}"/>`;
  }).join("");
};

/* ── 고양이 ──────────────────────────────────────────────────
   천 뒤에서 눈만 내밀고 본다. 귀와 이마, 볼의 줄무늬는 옛 글자이고 수염은 휘날리는 줄기다.
   눈동자는 마우스를 따라가고, 누르면 쏙 숨었다가 다시 나온다. 단위: 머리 폭 200, 천이 y=118에서 가린다. */
const SKIN = "M4 156C-7 132 -8 112 3 96C9 87 10 80 9 70C6 50 7 24 14 7C17 0 25 -1 31 5C45 18 58 33 69 47C82 42 118 42 131 47"
  + "C142 33 155 18 169 5C175 -1 183 0 186 7C193 24 194 50 191 70C190 80 191 87 197 96C208 112 207 132 196 156Z";
let catArt = "";
function drawCat() {
  if (catArt) return catArt;
  const r = R.rng(7), W = 9.5, both = f => f(1, 0) + f(-1, 200);
  const big = chain([[13, 72], [12, 44], [17, 14]], 17, r, .06, W) + chain([[25, 13], [44, 31], [60, 50]], 16, r, .06, W)
    + chain([[140, 50], [156, 31], [175, 13]], 16, r, .06, W) + chain([[183, 14], [188, 44], [187, 72]], 17, r, .06, W)
    + chain([[74, 57], [100, 53], [126, 57]], 15, r, .1, W);
  const small = chain([[100, 66], [100, 102]], 12, r, .06, 10)
    + chain([[86, 66], [82, 76]], 10, r, .06, 10) + chain([[114, 66], [118, 76]], 10, r, .06, 10)
    + chain([[3, 101], [18, 103], [34, 110]], 12, r, .08, 10) + chain([[2, 118], [20, 121], [40, 127]], 12, r, .08, 10)
    + chain([[166, 110], [182, 103], [197, 101]], 12, r, .08, 10) + chain([[160, 127], [180, 121], [198, 118]], 12, r, .08, 10);
  const whisker = both((d, o) => [[108, -52, 84, -10], [114, -62, 106, -6], [121, -54, 128, 2]].map(([y, ex, ey, b]) =>
    wisp([[o + d * 6, y], [o - d * 18, y + b * .5], [o - d * 38, (y + ey) / 2 + b], [o + d * ex, ey]], 2.7, 3, -d)).join(""));
  const lobe = both((d, o) => `M${o + d * 25} 28C${o + d * 20} 44 ${o + d * 21} 60 ${o + d * 28} 72C${o + d * 36} 66 ${o + d * 46} 60 ${o + d * 54} 58C${o + d * 46} 46 ${o + d * 36} 36 ${o + d * 25} 28Z`);
  const fluff = both((d, o) => [0, .2, .4, .6, .8, 1].map(t =>
    wisp([[o + d * (27 + t * 25), 71 - t * 13], [o + d * (25 + t * 13), 56 - t * 8], [o + d * (24.5 + t * 4), 34 + t * 3]], 1.8)).join(""));
  const nose = "M92 107C96 104 104 104 108 107C107 112 103 115 100 116C97 115 93 112 92 107Z"
    + pen(trace([[100, 115], [100, 121], [91, 126], [84, 121]], 6), 2) + pen(trace([[100, 121], [109, 126], [116, 121]], 6), 2);
  const tail = chain([[272, 176], [286, 132], [280, 92], [262, 60], [272, 22], [300, 14]], 20, r, .02, 9);
  const eye = (x, d) => {
    const y = 87, rim = [[-23, 5], [-15, -13], [2, -20], [18, -11], [23, -2], [17, 13], [0, 19], [-14, 14]].map(([u, v]) => [x + d * u, y + v]);
    const mid = (p, q) => n1((p[0] + q[0]) / 2) + " " + n1((p[1] + q[1]) / 2);
    const shape = "M" + mid(rim[7], rim[0]) + rim.map((p, i) => `Q${n1(p[0])} ${n1(p[1])} ${mid(p, rim[(i + 1) % 8])}`).join("") + "Z";
    const rays = Array.from({ length: 26 }, (_, i) => {
      const a = i / 26 * 6.283 + .1, c = Math.cos(a), s = Math.sin(a);
      return pen(trace([[x + c * 13.2, y + s * 13], [x + c * 16.2, y + s * 16]], 3), 1, { thin: .8, ends: .4 });
    }).join("");
    const lids = wisp([[x - d * 25, y + 9], [x - d * 17, y - 13], [x + d * 2, y - 22], [x + d * 19, y - 13], [x + d * 29, y - 8]], 3.6)
      + wisp([[x - d * 21, y + 8], [x - d * 10, y + 18], [x + d * 6, y + 19], [x + d * 19, y + 9]], 1.7);
    return `<g class="eye"><path class="white" d="${shape}"/><circle class="iris" cx="${x}" cy="${y - .5}" r="17"/><path class="ink" d="${rays}"/>`
      + `<g class="pupil"><circle class="black" cx="${x}" cy="${y - .5}" r="12.6"/><circle class="white" cx="${x + 4.2}" cy="${y - 5.4}" r="4"/><circle class="white" cx="${x - 4}" cy="${y + 5}" r="1.6"/></g>`
      + `<path class="ink" d="${lids}"/></g>`;
  };
  catArt = `<svg viewBox="0 -8 200 134" aria-hidden="true" focusable="false">`
    + `<g class="tail"><path class="halo" stroke-width="17" d="${tail}"/><path class="ink" d="${tail}"/></g>`
    + `<path class="skin" d="${whisker}"/><path class="halo" stroke-width="5" d="${SKIN}"/><path class="halo" stroke-width="11" d="${big}"/>`
    + `<path class="lobe" d="${lobe}"/><path class="ink" d="${fluff}"/><path class="ink" d="${big}"/><path class="ink" d="${small}"/>`
    + eye(57, -1) + eye(143, 1) + `<path class="ink" d="${nose}"/></svg>`;
  return catArt;
}
R.Cat = class {
  constructor(host) {
    this.el = document.createElement("div");
    this.el.className = "cat";
    this.el.innerHTML = drawCat();
    host.append(this.el);
    this.look = [0, 0]; this.want = [0, 0];
    this.pupils = this.el.querySelectorAll(".pupil");
    this.el.addEventListener("click", () => this.peek());
    if (!calm.matches) { this.follow(); this.blinkLater(); }
  }
  /** x(가운데)로 옮긴다. 이미 나와 있으면 숨었다가 새 자리에서 나온다. */
  to(x, room) {
    const w = this.el.offsetWidth, side = w * .34, left = Math.max(side, Math.min(room - w - side, x - w / 2));
    const place = () => {
      this.el.style.left = left + "px";
      this.el.classList.toggle("flip", left + w * 1.56 > room);      // 꼬리는 자리가 있는 쪽으로
      this.el.classList.add("up");
    };
    if (Math.abs((parseFloat(this.el.style.left) || -999) - left) < 2) { this.el.classList.add("up"); return; }
    if (!this.el.classList.contains("up") || calm.matches || document.hidden) { place(); return; }
    this.peek(place);
  }
  peek(then) {
    if (calm.matches) return;
    clearTimeout(this.wait);
    this.el.classList.remove("up");
    this.wait = setTimeout(() => { if (then) then(); else this.el.classList.add("up"); }, then ? 260 : 700);
  }
  follow() {
    const step = () => {
      const dx = this.want[0] - this.look[0], dy = this.want[1] - this.look[1];
      this.look = [this.look[0] + dx * .2, this.look[1] + dy * .2];
      this.pupils.forEach(p => p.setAttribute("transform", `translate(${n1(this.look[0])} ${n1(this.look[1])})`));
      if (Math.hypot(dx, dy) < .1) { this.busy = false; return; }
      requestAnimationFrame(step);
    };
    window.addEventListener("pointermove", e => {
      const b = this.el.getBoundingClientRect();
      if (b.bottom < -80) return;
      const vx = e.clientX - (b.left + b.width / 2), vy = e.clientY - (b.top + b.height * .7), d = Math.hypot(vx, vy) || 1, m = Math.min(1, d / 150);
      this.want = [vx / d * m * 6, vy / d * m * 5];
      if (!this.busy) { this.busy = true; requestAnimationFrame(step); }
    }, { passive: true });
  }
  blinkLater() {
    setTimeout(() => {
      if (!document.hidden) { this.el.classList.add("blink"); setTimeout(() => this.el.classList.remove("blink"), 130); }
      this.blinkLater();
    }, 3200 + Math.random() * 5600);
  }
};

/* ── 서울 지도 ───────────────────────────────────────────────
   구 하나가 오린 종이 한 조각이고, 획 하나가 새 가게 한 곳이다. 노란 점은 새로 들어온 곳.
   구를 누르면 그 구만 본다. 구의 자리는 우리가 모은 가게 좌표 9,770개에서 뽑았다(2026-12-25). ~는 한강. */
const SEOUL = [
  "                            JJJJ",
  "                            JJJJI",
  "                         CCJJJJJIIII",
  "                        CCCCJJJIIIIII",
  "                  VVVV  CCCCJJJIIIIII",
  "                 VVVVVV CCCJJJJJIIIII",
  "               VVVVVVVV CCCCJJJJIIIIII",
  "               VVVVVVV  CCCCCJJJIIIIIII",
  "              VVVVVVV   CCCCCJJIIIIIIIIY",
  "              VVVVVVV  WCCCCCCCIIIIIIYY",
  "             VVVVVVVVWWWWQCCCCCQIIIIYYY",
  "             VVVVVVVWWWWWQQCCCQQIYYYYYY",
  "             VVVVVVVWWWWWQQQQQQQQYYYYYYY",
  "   ~~        MVVVVVNNWWWQQQQQQQKKKYYYYY",
  "    ~~     MMMVVVVNNNWWWWQQQQKKKKYYYYYY",
  "  DDDD~~~D MMMMNNNNNNWWWWWWQQQKKKKYYYYY    BBB",
  "  DDDDDDD~~MMMMNNNNNWWWWWWWWKKKKKKYYYY  BBBB~~",
  "  DDDDDDDDD~MMMMNNNNNNXXXXXXPPPKKKFFYY BB~~~BB",
  "  DDDDDDDDDD~MMMMMNNNNXXXXXXPPPPKFFFFFB~~BBBBB",
  " DDDDDDDDDDDD~MMMMMMMMUUXXXPPPPPPFFFFF~BBBBBBB",
  " DDDDDDDDDDSDT~~MMMMMMUUUXUPPPPPPFFFF~BBBBBBBB",
  " DDDSSSSDDDSSTTT~~~MMUUUUUU~~~~PFFFF~~BBBBBBBB",
  "   S SSSDDDSSTTTTT~~UUUUUUU~AA~~FFF~~RRBBBBBB",
  "     SSSSSSSSTTTTTTT~UUUUU~AAAAA~~~RRRRBBBBB",
  "     SSSSSSSSTTTTTLLL~~U~~OOAAAAARRRRRRRRRRR",
  "     GGGGGGGGGTTTLLLLLL~UOOOAAAAARRRRRRRRRRR",
  "    GGGGGGGGGGTTTLLLLLLOOOOOOAAAAARRRRRRRRRRR",
  "    GGGGGGGGGGTTLLEEEELLOOOOOAAAAAAAARRRRRRRR",
  "    GGGGGGGHHGGEEEEEEELLOOOOOOAAAAAAAARRRRRR",
  "    GGGGGGGHHHHHEEEEEEELOOOOOOOAAAAAAARRRRRR",
  "     GGGGGHHHHHHEEEEEEEEOOOOOOOAAAAAAAARRRR",
  "           HHHHHEEEEEEEEOOOOOOOOO AAAAARRRR",
  "           HHHHHHHEEEEEEEOOOOOOOOO AAAA",
  "            HHHHHHHEEEE     OOOOOO",
  "             HHHHH  EE        OOOO",
  "             HHHH             OOO",
];
const GU = {A:"강남구",B:"강동구",C:"강북구",D:"강서구",E:"관악구",F:"광진구",G:"구로구",H:"금천구",I:"노원구",J:"도봉구",K:"동대문구",L:"동작구",M:"마포구",N:"서대문구",O:"서초구",P:"성동구",Q:"성북구",R:"송파구",S:"양천구",T:"영등포구",U:"용산구",V:"은평구",W:"종로구",X:"중구",Y:"중랑구"};
const BOX = { lo0: 126.764, lo1: 127.186, la0: 37.426, la1: 37.703 }, COLS = 46, ROWS = SEOUL.length;
const HAN = [[127.186, 37.577], [127.15, 37.569], [127.12, 37.556], [127.108, 37.542], [127.094, 37.528], [127.08, 37.523], [127.06, 37.526],
  [127.04, 37.536], [127.02, 37.537], [127.01, 37.525], [126.996, 37.515], [126.98, 37.509], [126.958, 37.517], [126.945, 37.527], [126.932, 37.535],
  [126.915, 37.541], [126.9, 37.545], [126.885, 37.556], [126.862, 37.572], [126.84, 37.581], [126.81, 37.592], [126.79, 37.604]];
/** 칸 지도를 살짝 뭉갠 뒤 등고선을 따서 구마다 조각 하나를 만든다. 절반보다 조금 높은 데서 따므로
    조각 사이에 바탕 초록이 실금처럼 남는다. 좌표는 칸 단위다. */
let pieces = null;
function cutSeoul() {
  if (pieces) return pieces;
  pieces = {};
  const LEVEL = .54, SEG = { 1: ["LB"], 2: ["BR"], 3: ["LR"], 4: ["RT"], 5: ["LB", "RT"], 6: ["BT"], 7: ["LT"], 8: ["TL"],
    9: ["TB"], 10: ["TL", "BR"], 11: ["TR"], 12: ["RL"], 13: ["RB"], 14: ["BL"] };
  Object.keys(GU).forEach(code => {
    const on = (r, c) => (SEOUL[r] || "")[c] === code ? 1 : 0;
    const f = (r, c) => {
      let v = 0;
      for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) v += on(r + i, c + j) * (2 - Math.abs(i)) * (2 - Math.abs(j));
      return v / 16;
    };
    const next = new Map(), pt = {}, cut = (a, b) => (LEVEL - a) / (b - a);
    for (let r = -2; r < ROWS + 1; r++) for (let c = -2; c < COLS + 1; c++) {
      const a = f(r, c), b = f(r, c + 1), d = f(r + 1, c + 1), e = f(r + 1, c);
      const segs = SEG[(a > LEVEL) * 8 + (b > LEVEL) * 4 + (d > LEVEL) * 2 + (e > LEVEL)];
      if (!segs) continue;
      const id = { T: `h${r},${c}`, B: `h${r + 1},${c}`, L: `v${r},${c}`, R: `v${r},${c + 1}` };
      const xy = { T: () => [c + cut(a, b), r], B: () => [c + cut(e, d), r + 1], L: () => [c, r + cut(a, e)], R: () => [c + 1, r + cut(b, d)] };
      segs.forEach(([p, q]) => { pt[id[p]] = xy[p](); pt[id[q]] = xy[q](); next.set(id[p], id[q]); });
    }
    const path = new Path2D();
    while (next.size) {
      const loop = [];
      let k = next.keys().next().value;
      while (next.has(k)) { loop.push([pt[k][0] + .5, pt[k][1] + .5]); const to = next.get(k); next.delete(k); k = to; }
      if (loop.length < 5) continue;
      const mid = i => { const p = loop[i % loop.length], q = loop[(i + 1) % loop.length]; return [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; };
      path.moveTo(...mid(0));
      loop.forEach((_, i) => path.quadraticCurveTo(...loop[(i + 1) % loop.length], ...mid(i + 1)));
      path.closePath();
    }
    pieces[GU[code]] = path;
  });
  return pieces;
}
R.Map = class {
  constructor(host, onPick) {
    this.host = host; this.shops = []; this.picked = new Set(); this.over = "";
    this.cv = document.createElement("canvas");
    this.cv.setAttribute("role", "img");
    this.cv.setAttribute("aria-label", "새 가게가 있는 자리를 획으로 찍은 서울 지도. 같은 고르기를 아래 지역 단추로도 할 수 있어요.");
    host.append(this.cv);
    this.cv.addEventListener("pointermove", e => this.hover(this.at(e), e));
    this.cv.addEventListener("pointerleave", () => this.hover(""));
    this.cv.addEventListener("click", e => { const gu = this.at(e); if (gu) onPick(gu); });
    night.addEventListener("change", () => this.draw());
    if (window.ResizeObserver) new ResizeObserver(() => { if (this.host.clientWidth !== this.w) this.draw(); }).observe(host);
  }
  xy(lon, lat) { return [(lon - BOX.lo0) / (BOX.lo1 - BOX.lo0) * this.w, (BOX.la1 - lat) / (BOX.la1 - BOX.la0) * this.h]; }
  at(e) {
    const b = this.cv.getBoundingClientRect(), c = Math.floor((e.clientX - b.left) / b.width * COLS), r = Math.floor((e.clientY - b.top) / b.height * ROWS);
    return GU[(SEOUL[r] || "")[c]] || "";
  }
  hover(gu, e) {
    if (gu && e) R.tipAt(e.clientX, e.clientY - 14, this.say ? this.say(gu) : [gu]);
    else R.tipAt();
    if (gu === this.over) return;
    this.over = gu; this.cv.style.cursor = gu ? "pointer" : "";
    this.draw();
  }
  /** shops: [{lat, lon, fresh}] */
  set(shops, picked) { this.shops = shops; this.picked = picked || new Set(); this.draw(); }
  draw() {
    const w = this.w = this.host.clientWidth;
    if (!w) return;
    const h = this.h = Math.round(w * .825), dpr = Math.min(3, window.devicePixelRatio || 1), cw = w / COLS, ch = h / ROWS;
    this.cv.width = w * dpr; this.cv.height = h * dpr; this.cv.style.height = h + "px";
    const g = this.cv.getContext("2d"), sky = token("--sky"), ink = token("--on-sky");
    const pose = (sx, sy) => g.setTransform(dpr * sx, 0, 0, dpr * sy, 0, 0);
    pose(cw, ch);
    Object.entries(cutSeoul()).forEach(([gu, path]) => {
      g.fillStyle = this.picked.has(gu) ? token("--white") : gu === this.over ? token("--sky-hot") : sky;
      g.globalAlpha = this.picked.size && !this.picked.has(gu) && gu !== this.over ? .55 : 1;
      g.fill(path);
    });
    pose(1, 1);
    g.globalAlpha = .9; g.lineCap = g.lineJoin = "round"; g.strokeStyle = sky; g.lineWidth = Math.max(.7, w * .003);
    g.beginPath();                                     // 한강 물결
    trace(HAN.map(p => this.xy(p[0], p[1])), 8).forEach((p, i) => g[i ? "lineTo" : "moveTo"](p[0], p[1] + Math.sin(i / 2.6) * w * .004));
    g.stroke();
    // 가게마다 획 하나. 많으면 잘고 옅게, 적으면 크고 진하게 찍는다.
    const many = Math.pow(500 / Math.max(60, this.shops.length), .34), k = w * .0125 * Math.max(.62, Math.min(1.7, many)), r = R.rng(5), late = [];
    g.lineWidth = Math.max(.7, k * .21); g.strokeStyle = ink; g.globalAlpha = Math.max(.34, Math.min(.95, many * .8)); g.beginPath();
    this.shops.forEach(p => {
      const [x, y] = this.xy(p.lon, p.lat), a = -1.25 + r() * .7, t = r();
      if (p.fresh) { late.push([x, y]); return; }
      const dx = Math.cos(a) * k / 2, dy = Math.sin(a) * k / 2;
      g.moveTo(x - dx, y - dy); g.lineTo(x + dx, y + dy);
      if (t > .72) { g.moveTo(x - dy * .55, y + dx * .2); g.lineTo(x + dy * .55, y - dx * .2); }
      else if (t > .5) { g.moveTo(x + dx, y + dy); g.lineTo(x + dx + k * .34, y + dy + k * .3); }
    });
    g.stroke(); g.globalAlpha = 1;
    const R0 = Math.max(2.4, Math.min(5, w * .0115 * Math.pow(60 / Math.max(12, late.length), .22)));
    g.fillStyle = token("--new"); g.strokeStyle = ink; g.lineWidth = 1;
    late.forEach(([x, y]) => { g.beginPath(); g.arc(x, y, R0, 0, 7); g.fill(); g.stroke(); });
  }
};

/* ── 가볼 곳 ─────────────────────────────────────────────────
   목록에서 고른 가게를 모은다. st: go(가볼 곳) → been(다녀옴) → done(글 씀), x(뺌).
   뺀 것도 잠시 남겨 둬야 다른 기기에서 되살아나지 않는다(60일 뒤에 치운다). */
const PICKS_KEY = "seoul-radar:picks";
let spare = {};                                      // 저장이 막힌 브라우저에서는 이 화면에서만 기억한다
const guIn = t => ((t || "").match(/([가-힣]+구)(?=\s|$)/) || [])[1] || "";
const dongIn = t => (((t || "").match(/\(([^),]+(?:동|가))\s*[,)]/) || [])[1] || ((t || "").match(/\s([가-힣]+\d*가?동(?:\d+가)?)(?=\s|$)/) || [])[1] || "").trim();
R.guIn = guIn; R.dongIn = dongIn;
R.picks = {
  KEY: PICKS_KEY,
  all() {
    try { return JSON.parse(localStorage.getItem(PICKS_KEY) || "null") || spare; } catch (e) { return spare; }
  },
  save(all, quiet) {
    spare = all;
    try { localStorage.setItem(PICKS_KEY, JSON.stringify(all)); } catch (e) { /* 저장이 막힌 환경 */ }
    if (!quiet) document.dispatchEvent(new CustomEvent("radar:picks"));
  },
  /** 같은 가게는 어느 탭에서 골라도 한 곳으로 친다. 글은 링크로 가린다. */
  idOf(p) {
    if (p.link) return p.link;
    return (p.name || "").replace(/\([^)]*\)/g, "").replace(/\s+/g, "").toLowerCase() + "|" + (p.district || guIn(p.address));
  },
  get(id) { const p = this.all()[id]; return p && p.st !== "x" ? p : null; },
  put(id, patch) {
    const all = this.all(), now = Date.now();
    all[id] = { ...(all[id] || {}), ...patch, at: now };
    Object.keys(all).forEach(k => { if (all[k].st === "x" && now - all[k].at > 60 * 864e5) delete all[k]; });
    this.save(all);
  },
  list(st) {
    return Object.entries(this.all()).filter(([, p]) => p.st === st)
      .map(([id, p]) => ({ id, ...p })).sort((a, b) => b.at - a.at);
  },
  /** 기기 둘의 목록을 합친다. 가게마다 더 나중에 만진 쪽을 따른다. */
  merge(a, b) {
    const out = { ...a };
    Object.entries(b || {}).forEach(([id, p]) => { if (!out[id] || (p.at || 0) > (out[id].at || 0)) out[id] = p; });
    return out;
  },
};
/** 화면에 있는 가게 한 곳을 가볼 곳에 담을 꼴로 줄인다. */
R.snap = p => ({
  n: p.name || p.title, a: p.address || p.area || "", d: p.district || guIn(p.address) || "", t: p.bizType || p.category || "",
  k: p.k || R.kindOf(p), u: p.url || p.link || "", c: p.lat ? [p.lat, p.lon || p.lng] : undefined,
  o: p.day || "", post: p.link ? 1 : undefined,
});
/** 가볼 곳 한 곳을 글쓰기 칸에 넣을 말로 바꾼다. 블로그 글로 담은 곳은 가게 이름을 모른다. */
const WRITE_TYPE = { cup: "카페", loaf: "베이커리", mug: "술집" };
R.forWrite = p => {
  const last = (p.a || "").trim().split(/\s+/).pop();        // 인스타와 블로그는 '서대문 연희'처럼 동네만 온다
  return {
    name: p.post ? "" : p.n,
    area: dongIn(p.a) || (/^[가-힣]{2,6}$/.test(last) && !/[구층호]$/.test(last) ? last : "") || (p.d || "").replace(/구$/, ""),
    type: WRITE_TYPE[p.k] || "맛집",
  };
};
const RING = '<svg class="ring" viewBox="0 0 52 52" aria-hidden="true"><path pathLength="100" d="M31 5C15 1 4 12 4 26c0 14 11 22 24 22 13-1 21-11 20-24C47 11 35 2 19 7"/></svg>';
/** 가게 글자. 누르면 신문 광고에 동그라미 치듯 둘러지고 가볼 곳에 담긴다. */
R.seal = function (shop) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "seal"; b.tabIndex = -1; b.title = "누르면 가볼 곳에 담아요";
  b.setAttribute("aria-hidden", "true");
  b.innerHTML = R.mark(shop.name || shop.n || shop.title || "", shop.k || R.kindOf(shop), shop.fresh ? "new" : "") + RING;
  return b;
};
/** 글자 버튼(seal)과 글씨 버튼 둘을 같은 가게에 묶는다. */
R.pickable = function (shop, seal, btn) {
  const id = R.picks.idOf(shop);
  const show = () => {
    const p = R.picks.get(id), on = !!p;
    seal.classList.toggle("on", on);
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = !p ? "가볼 곳" : p.st === "been" ? "다녀온 곳" : p.st === "done" ? "글 쓴 곳" : "담아 둠";
  };
  const flip = e => {
    e.preventDefault(); e.stopPropagation();
    R.picks.put(id, R.picks.get(id) ? { st: "x" } : { ...R.snap(shop), st: "go" });
    show();
  };
  seal.addEventListener("click", flip); btn.addEventListener("click", flip);
  show();
  return show;
};

/* ── 메뉴: 가볼 곳 수 ────────────────────────────────────── */
R.drawNav = function () {
  const n = R.picks.list("go").length;
  document.querySelectorAll("[data-picks]").forEach(el => { el.textContent = n || ""; el.hidden = !n; });
};
document.addEventListener("radar:picks", R.drawNav);
window.addEventListener("storage", e => { if (e.key === PICKS_KEY) document.dispatchEvent(new CustomEvent("radar:picks")); });

/* ── 마우스 옆에 뜨는 쪽지 ───────────────────────────────── */
let tip = null;
/** (x, y) 바로 위에 띄운다. 아무것도 안 주면 거둔다. */
R.tipAt = function (x, y, lines, below) {
  if (!lines) { if (tip) tip.hidden = true; return; }
  if (!tip) { tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("role", "status"); document.body.append(tip); }
  tip.textContent = "";
  lines.forEach((line, i) => { const s = document.createElement(i ? "span" : "b"); s.textContent = line; tip.append(s); });
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, x - w / 2)) + "px";
  tip.style.top = (y - h > 4 ? y - h : Math.min((below || y) + 8, window.innerHeight - h - 8)) + "px";
};
R.tip = function (el, text) {
  const on = () => {
    const t = typeof text === "function" ? text() : text, b = el.getBoundingClientRect();
    if (t) R.tipAt(b.left + b.width / 2, b.top - 8, t, b.bottom);
  };
  const off = () => R.tipAt();
  el.addEventListener("pointerenter", on); el.addEventListener("focus", on);
  el.addEventListener("pointerleave", off); el.addEventListener("blur", off);
};

/* ── 긴 쪽 안에서 옮겨 다니기 ────────────────────────────── */
/** 메뉴에 지금 보고 있는 구역을 표시한다. 숨어 있는 구역은 메뉴에서도 뺀다. */
R.watch = function (nav) {
  const links = [...nav.querySelectorAll("a")], sec = a => document.getElementById(a.hash.slice(1));
  let now = null, wait = false;
  const mark = () => {
    wait = false;
    const live = links.filter(a => { a.hidden = !(sec(a) && sec(a).getClientRects().length); return !a.hidden; });
    let at = live[0];
    live.forEach(a => { if (sec(a).getBoundingClientRect().top < 220) at = a; });
    if (window.innerHeight + window.scrollY > document.documentElement.scrollHeight - 4) at = live[live.length - 1];
    if (!at || at === now) return;
    if (now) now.removeAttribute("aria-current");
    now = at;
    now.setAttribute("aria-current", "true");
    if (nav.scrollWidth > nav.clientWidth) nav.scrollTo({ left: now.offsetLeft - 14, behavior: "smooth" });
  };
  window.addEventListener("scroll", () => { if (!wait) { wait = true; requestAnimationFrame(mark); } }, { passive: true });
  mark();
  return mark;
};
/** 화면보다 긴 칸을 붙여 둘 때 아래쪽 끝이 보이도록 높이를 알려 준다(--tall). */
R.tall = el => new ResizeObserver(() => el.style.setProperty("--tall", el.offsetHeight + "px")).observe(el);

/* ── 글쓰기·순위·분석 머리: 천 한 자락과 고양이 ──────────── */
/** 날짜 없이 무늬만 있는 천. */
R.plain = function (svg, w, h, tail) {
  const r = R.rng(7), n = Math.round(w / 34), gap = w / n;
  R.weave(svg, w, h, Array.from({ length: n }, (_, i) => ({ x: (i + .5) * gap, w: i % 7 > 4 ? 1.8 : 10 + r() * 9 })), tail);
};
R.band = function (stage, svg, at = .8) {
  const cat = new R.Cat(stage), big = () => window.innerWidth > 760;
  const lay = () => {
    const w = stage.clientWidth;
    R.plain(svg, w, svg.clientHeight || 40);
    cat.to(big() ? w * at : w - 96, w);
  };
  lay();
  let wait = 0;
  window.addEventListener("resize", () => { clearTimeout(wait); wait = setTimeout(lay, 120); });
  return cat;
};

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", R.drawNav); else R.drawNav();
})();
