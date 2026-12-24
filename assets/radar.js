/* 서울 신상 레이더 공용 그림과 부품 (2026-12-25 새 단장)
   첫 화면·글쓰기·순위·분석 네 쪽이 같이 쓴다.
   고양이(가게 이름으로 채운 털), 날짜 줄무늬 천, 가게마다 하나씩 있는 붓 글자, 글자로 그린 서울 지도. */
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
/** 같은 씨앗이면 늘 같은 차례로 나오는 난수. 같은 가게는 늘 같은 글자를 갖는다. */
R.rng = seed => () => {
  seed = (seed + 0x6D2B79F5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const token = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const n1 = v => Math.round(v * 10) / 10;

/* ── 붓 획 ───────────────────────────────────────────────── */
function bez(p, t) {
  const u = 1 - t;
  if (p.length === 3) return [0, 1].map(k => u * u * p[0][k] + 2 * u * t * p[1][k] + t * t * p[2][k]);
  return [0, 1].map(k => u * u * u * p[0][k] + 3 * u * u * t * p[1][k] + 3 * u * t * t * p[2][k] + t * t * t * p[3][k]);
}
/** 한 획. 누른 데는 굵고 끝은 가늘다. */
function brush(pts, w, rnd, taper = .72) {
  const n = 8, mid = [], a = [], b = [];
  for (let i = 0; i <= n; i++) mid.push(bez(pts, i / n));
  mid.forEach((p, i) => {
    const q = mid[Math.max(0, i - 1)], s = mid[Math.min(n, i + 1)];
    const dx = s[0] - q[0], dy = s[1] - q[1], d = Math.hypot(dx, dy) || 1, t = i / n;
    const half = w / 2 * (1 - taper * Math.pow(t, 1.7)) * (.84 + .32 * rnd());
    a.push([p[0] - dy / d * half, p[1] + dx / d * half]);
    b.push([p[0] + dy / d * half, p[1] - dx / d * half]);
  });
  return "M" + a.concat(b.reverse()).map(q => n1(q[0]) + " " + n1(q[1])).join("L") + "Z";
}

/* ── 가게 글자 ───────────────────────────────────────────────
   아세믹 라이팅(뜻 없는 붓글씨)처럼 쓰되, 가게 하나에 글자 하나다. 이름에서 만들므로
   같은 가게는 어디서 봐도 같은 글자이고, 색 방울은 영업 종류다. 식당은 먹으로만 쓴다. */
/* 색 방울: 카페는 둥근 콩, 빵집은 반달, 즉석판매는 잎. 색을 못 가려도 모양으로 가른다. */
const DROP = {
  cafe:  (x, y) => `M${n1(x)} ${n1(y + 4)}C${n1(x - 1)} ${n1(y - 5)} ${n1(x + 12)} ${n1(y - 9)} ${n1(x + 15)} ${n1(y - 1)}C${n1(x + 17)} ${n1(y + 7)} ${n1(x + 3)} ${n1(y + 13)} ${n1(x)} ${n1(y + 4)}Z`,
  bread: (x, y) => `M${n1(x - 2)} ${n1(y + 6)}C${n1(x - 1)} ${n1(y - 8)} ${n1(x + 16)} ${n1(y - 8)} ${n1(x + 17)} ${n1(y + 5)}C${n1(x + 10)} ${n1(y + 2.5)} ${n1(x + 5)} ${n1(y + 3)} ${n1(x - 2)} ${n1(y + 6)}Z`,
  jar:   (x, y) => `M${n1(x + 1)} ${n1(y - 8)}C${n1(x + 10)} ${n1(y - 7)} ${n1(x + 15)} ${n1(y + 2)} ${n1(x + 8)} ${n1(y + 15)}C${n1(x + 1)} ${n1(y + 9)} ${n1(x - 4)} ${n1(y)} ${n1(x + 1)} ${n1(y - 8)}Z`,
};
R.kindOf = p => {
  const c = p.category || "", b = p.bizType || "";
  if (c === "휴게음식점" || /카페|커피|찻집/.test(b)) return "cafe";
  if (c === "제과점영업" || /제과|베이커리|빵|디저트|케이크|도넛/.test(b)) return "bread";
  if (c === "즉석판매제조가공업") return "jar";
  return "food";
};
/* 뼈대 여섯 가지. 기둥+가로획, 갈래, 지그재그, 고리, 나란한 획, 흘림. */
const BONES = [
  r => [[[[15 + r() * 6, 2 + r() * 3], [17 + r() * 4, 18], [14 + r() * 7, 38]], 4.8], [[[3 + r() * 4, 12 + r() * 6], [18, 9 + r() * 6], [32, 10 + r() * 7]], 2.6], [[[18, 22], [33, 20 + r() * 6], [24 + r() * 8, 37]], 3.4]],
  r => [[[[25 + r() * 7, 2 + r() * 3], [17, 14], [4 + r() * 5, 36]], 4.6], [[[14 + r() * 4, 16], [22, 24], [33, 34 + r() * 4]], 4.4], [[[4 + r() * 4, 6 + r() * 5], [9, 9], [13 + r() * 5, 8 + r() * 5]], 3]],
  r => [[[[5 + r() * 4, 8 + r() * 4], [8, 20], [6 + r() * 4, 36]], 4.4], [[[6, 10 + r() * 4], [16, 26], [21, 30 + r() * 5]], 2.2], [[[21, 32], [21 + r() * 4, 16], [27 + r() * 4, 3 + r() * 4]], 4], [[[27, 6], [30, 22], [32, 36]], 2.4]],
  r => [[[[20 + r() * 5, 2], [5, 12 + r() * 6], [16, 25], [31, 13 + r() * 6]], 3.4], [[[18 + r() * 5, 4 + r() * 5], [16, 22], [18 + r() * 8, 38]], 4.6], [[[5, 30 + r() * 4], [15, 35], [33, 28 + r() * 6]], 2.4]],
  r => [[[[7 + r() * 3, 5 + r() * 5], [6, 20], [9 + r() * 3, 35]], 4.2], [[[17 + r() * 3, 9 + r() * 5], [18, 20], [16 + r() * 4, 30 + r() * 6]], 3.2], [[[28 + r() * 4, 2 + r() * 4], [27, 20], [29 + r() * 4, 37]], 4.8], [[[3, 20 + r() * 6], [18, 16 + r() * 5], [34, 18 + r() * 6]], 2]],
  r => [[[[4, 15 + r() * 6], [13, 2], [19, 30], [31, 9 + r() * 5]], 3.6], [[[24 + r() * 6, 8], [27, 24], [12 + r() * 6, 38]], 4.4], [[[5 + r() * 4, 30], [10, 33], [15, 31 + r() * 4]], 3]],
];
R.glyph = function (seed, kind) {
  const r = R.rng(R.hash(seed)), ink = [];
  BONES[Math.floor(r() * BONES.length)](r).forEach(([pts, w]) =>
    ink.push(brush(pts.map(q => [q[0] + (r() - .5) * 3, q[1] + (r() - .5) * 2.4]), w * (.85 + r() * .3), r)));
  const ticks = Math.floor(r() * 3);
  for (let i = 0; i < ticks; i++) {
    const tx = 3 + r() * 28, ty = 3 + r() * 32;
    ink.push(brush([[tx, ty], [tx + 1.6, ty + 1.2], [tx + 2.2 + r() * 2.6, ty + 2 + r() * 2.4]], 3.3, r, .4));
  }
  const drop = DROP[kind];
  return `<svg class="glyph k-${kind || "food"}" viewBox="0 0 36 40" aria-hidden="true" focusable="false">`
    + (drop ? `<path class="drop" d="${drop(7 + r() * 11, 13 + r() * 10)}"/>` : "")
    + `<path class="ink" d="${ink.join("")}"/></svg>`;
};
R.brush = brush;

/* ── 줄무늬 천 ───────────────────────────────────────────────
   cols: [{x, w}] — 줄 가운데 자리와 굵기. 손으로 오린 것처럼 양 가장자리가 따로 논다. */
const hem = x => 4 + 2.1 * Math.sin(x / 67 + .6) + 1.3 * Math.sin(x / 21);
R.hem = hem;
R.weave = function (svg, w, h, cols) {
  const sway = (x, y) => Math.min(1, y / 42) * (4.6 * Math.sin(y / 27 + x / 88) + 2.4 * Math.sin(y / 11.5 + x / 31))
    + 15 * (y / h) * Math.sin(x / 270 + 1.1);
  const bottom = x => h - 7 + 2.6 * Math.sin(x / 83 + 2) + 1.7 * Math.sin(x / 29);
  let base = `M0 ${n1(hem(0))}`;
  for (let x = 12; x < w + 12; x += 12) base += `L${Math.min(x, w)} ${n1(hem(Math.min(x, w)))}`;
  for (let x = w; x > -12; x -= 12) base += `L${Math.max(0, x)} ${n1(bottom(Math.max(0, x)))}`;
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.innerHTML = `<path class="cloth-base" d="${base}Z"/>`;
  cols.forEach((c, i) => {
    if (c.w <= 0) return;
    const r = R.rng(R.hash("줄" + i)), a = [], b = [];
    let ea = 0, eb = 0;
    const end = bottom(c.x);
    for (let y = hem(c.x) - 2; ; y += 7) {
      const yy = Math.min(y, end), jag = Math.min(1.5, c.w * .16);
      ea = ea * .55 + (r() - .5) * jag * 1.6; eb = eb * .55 + (r() - .5) * jag * 1.6;
      const s = c.x + sway(c.x, yy);
      a.push([s - c.w / 2 + ea, yy]); b.push([s + c.w / 2 + eb, yy]);
      if (yy >= end) break;
    }
    const p = document.createElementNS(SVGNS, "path");
    p.setAttribute("class", "stripe" + (c.cls ? " " + c.cls : ""));
    p.setAttribute("d", "M" + a.concat(b.reverse()).map(q => n1(q[0]) + " " + n1(q[1])).join("L") + "Z");
    if (c.i !== undefined) p.dataset.i = c.i;
    svg.appendChild(p);
  });
};

/* ── 고양이 ──────────────────────────────────────────────────
   눈은 ㅇ, 코는 ㅅ. 검은 먹 덩어리 위에 새 가게 이름을 털처럼 긁어 넣는다. */
const CAT = "M13 140C9 122 8 108 12 96C14 89 14 83 13 76C7 58 5 30 10 9C11 1 19 -1 25 4C41 15 56 32 67 46"
          + "C79 42 121 42 133 46C144 32 159 15 175 4C181 -1 189 1 190 9C195 30 193 58 187 76C186 83 186 89 188 96C192 108 191 122 187 140Z";
const EYES = [[60, 87], [140, 87]], NOSE = [100, 110];

R.Cat = class {
  constructor(host, { size = 190, words = [] } = {}) {
    this.host = host; this.size = size; this.words = words;
    this.cv = document.createElement("canvas");
    this.cv.className = "cat";
    this.cv.setAttribute("aria-hidden", "true");
    host.appendChild(this.cv);
    this.look = [0, 0]; this.want = [0, 0]; this.lid = 1;
    this.paint();
    this.draw();
    this.follow();
    this.blinkLater();
    night.addEventListener("change", () => { this.paint(); this.draw(); });
  }
  setWords(words) { this.words = words; this.paint(); this.draw(); }
  setSize(size) { if (size !== this.size) { this.size = size; this.paint(); this.draw(); } }

  /** 털은 한 번만 그려 두고 눈만 다시 그린다. */
  paint() {
    const dpr = Math.min(3, window.devicePixelRatio || 1), k = this.size / 200 * dpr;
    this.k = k;
    this.cv.width = Math.round(204 * k + 12 * k); this.cv.height = Math.round(146 * k);
    this.cv.style.width = this.cv.width / dpr + "px"; this.cv.style.height = this.cv.height / dpr + "px";
    const fur = this.fur = document.createElement("canvas");
    fur.width = this.cv.width; fur.height = this.cv.height;
    const g = fur.getContext("2d"), r = R.rng(20261225);
    g.setTransform(k, 0, 0, k, 8 * k, 6 * k);
    const body = new Path2D(CAT), dark = night.matches;
    const black = dark ? "#04070c" : "#14130f", light = dark ? "#a9cfe8" : "#f1e8cb";
    g.fillStyle = black; g.fill(body);

    // 가장자리 잔털
    const probe = document.createElementNS(SVGNS, "path");
    probe.setAttribute("d", CAT);
    const len = probe.getTotalLength() - 176;
    g.lineCap = "round";
    for (let s = 0; s < len; s += 1.15) {
      const p = probe.getPointAtLength(s), q = probe.getPointAtLength(s + .6);
      const nx = q.y - p.y, ny = p.x - q.x, d = Math.hypot(nx, ny) || 1;
      const turn = (r() - .5) * 1.5, L = 2 + r() * 4.4;
      const ux = (nx / d) * Math.cos(turn) - (ny / d) * Math.sin(turn), uy = (nx / d) * Math.sin(turn) + (ny / d) * Math.cos(turn);
      g.strokeStyle = dark && r() > .45 ? "#48637a" : black; g.lineWidth = .5 + r() * .8;
      g.beginPath(); g.moveTo(p.x - ux * 2, p.y - uy * 2); g.lineTo(p.x + ux * L, p.y + uy * L); g.stroke();
    }

    const text = (this.words.length ? this.words.join(" ") : "서울 신상 레이더 새로 문 연 가게 ").replace(/\s+/g, " ");
    let at = 0;
    const next = () => text[at++ % text.length];
    const inEye = (x, y) => EYES.some(e => Math.hypot(x - e[0], y - e[1]) < 21.5);
    const inEar = (x, y) => y < 58 && ((x > 15 && x < 46 && y > 16 + (x - 15) * .8) || (x > 154 && x < 185 && y > 16 + (185 - x) * .8));
    const inside = (x, y) => g.isPointInPath(body, (x + 8) * k, (y + 6) * k);
    const put = [];                                   // 이미 쓴 자리. 글자끼리 겹치면 읽히지 않는다
    const free = (x, y, size) => !put.some(q => Math.abs(q[0] - x) < (q[2] + size) * .43 && Math.abs(q[1] - y) < (q[2] + size) * .43);
    g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = light;
    {
      // 코에서 바깥으로 빗은 결을 따라 글자를 긁어 넣는다
      const RAYS = 62;
      for (let i = 0; i < RAYS; i++) {
        const a = Math.PI - .2 + (i + .5) / RAYS * (Math.PI + .4) + (r() - .5) * .03, bend = (r() - .5) * .16;
        let d = 14 + r() * 26 + (i % 2) * 14;
        const loud = r();
        while (d < 150) {
          const t = a + bend * d / 100, size = 5.2 + d / 34;
          const x = NOSE[0] + Math.cos(t) * d * 1.02, y = NOSE[1] + Math.sin(t) * d;
          d += size * 1.02;
          if (!inside(x, y) || inEye(x, y) || !free(x, y, size)) continue;
          const ch = next();
          if (ch === " ") continue;
          put.push([x, y, size]);
          const ear = inEar(x, y);
          g.globalAlpha = ear ? .5 + .5 * r() : loud > .62 ? .55 + .35 * r() : .12 + .24 * r();
          g.save(); g.translate(x, y); g.rotate(Math.cos(t) < 0 ? t + Math.PI : t);
          g.font = `${loud > .8 ? 600 : 400} ${size.toFixed(2)}px "IBM Plex Sans KR", "Malgun Gothic", sans-serif`;
          g.fillText(ch, 0, 0); g.restore();
        }
      }
    }
    // 코: ㅅ
    g.globalAlpha = 1; g.fillStyle = light;
    g.fill(new Path2D(brush([[101, 102], [98, 109], [88, 116]], 2.6, r)));
    g.fill(new Path2D(brush([[99.5, 104], [104, 111], [112, 116]], 2.4, r)));
  }

  draw() {
    const g = this.cv.getContext("2d"), k = this.k, dark = night.matches;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, this.cv.width, this.cv.height);
    g.drawImage(this.fur, 0, 0);
    g.setTransform(k, 0, 0, k, 8 * k, 6 * k);
    const light = dark ? "#f4ecd3" : "#f4ecd3", iris = dark ? "#8fc3ea" : "#a9c9dc", black = dark ? "#04070c" : "#14130f";
    EYES.forEach(([x, y]) => {
      g.save(); g.translate(x, y); g.scale(1, Math.max(.07, this.lid));
      g.fillStyle = black; g.beginPath(); g.arc(0, 0, 20.5, 0, 7); g.fill();
      g.lineWidth = 2.5; g.strokeStyle = light; g.fillStyle = iris;
      g.beginPath(); g.ellipse(0, 0, 16.6, 16.2, 0, 0, 7); g.fill(); g.stroke();
      g.strokeStyle = black; g.globalAlpha = .55; g.lineWidth = .7;
      for (let a = 0; a < 6.28; a += .33) { g.beginPath(); g.moveTo(Math.cos(a) * 12, Math.sin(a) * 12); g.lineTo(Math.cos(a) * 15, Math.sin(a) * 15); g.stroke(); }
      g.globalAlpha = 1;
      const px = this.look[0] * 4.4, py = this.look[1] * 3.6;
      g.fillStyle = black; g.beginPath(); g.arc(px, py, 10.8, 0, 7); g.fill();
      g.fillStyle = light; g.beginPath(); g.arc(px + 3.6, py - 4, 3.3, 0, 7); g.fill();
      g.beginPath(); g.arc(px - 3.4, py + 4.2, 1.3, 0, 7); g.fill();
      g.restore();
    });
  }

  follow() {
    if (calm.matches) return;
    const step = () => {
      const dx = this.want[0] - this.look[0], dy = this.want[1] - this.look[1];
      if (Math.hypot(dx, dy) < .01) { this.busy = false; return; }
      this.look = [this.look[0] + dx * .18, this.look[1] + dy * .18];
      this.draw(); requestAnimationFrame(step);
    };
    window.addEventListener("pointermove", e => {
      const b = this.cv.getBoundingClientRect();
      if (b.bottom < -80) return;
      const vx = e.clientX - (b.left + b.width / 2), vy = e.clientY - (b.top + b.height * .62), d = Math.hypot(vx, vy) || 1;
      const m = Math.min(1, d / 160);
      this.want = [vx / d * m, vy / d * m];
      if (!this.busy) { this.busy = true; requestAnimationFrame(step); }
    }, { passive: true });
  }

  blinkLater() {
    if (calm.matches) return;
    setTimeout(() => { if (!document.hidden) this.blink(); this.blinkLater(); }, 2600 + Math.random() * 5200);
  }
  blink() {
    const t0 = performance.now();
    const step = t => {
      const u = (t - t0) / 190;
      this.lid = u >= 1 ? 1 : Math.abs(1 - 2 * u);
      this.draw();
      if (u < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
};

/* ── 글자로 그린 서울 ────────────────────────────────────────
   25개 구를 구 이름 글자로 채우고, 새 가게가 많은 구일수록 글자가 크고 진하다. ~는 한강.
   칸은 우리가 모은 가게 좌표 9,770개에서 뽑았다(2026-12-25). */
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
R.Map = class {
  constructor(host, onPick) {
    this.host = host; this.onPick = onPick; this.counts = {}; this.picked = new Set(); this.over = "";
    this.cv = document.createElement("canvas");
    this.cv.className = "seoul"; this.cv.setAttribute("role", "img");
    host.prepend(this.cv);
    this.cv.addEventListener("pointermove", e => this.hover(this.at(e)));
    this.cv.addEventListener("pointerleave", () => this.hover(""));
    this.cv.addEventListener("click", e => { const gu = this.at(e); if (gu) this.onPick(gu); });
    night.addEventListener("change", () => this.draw());
  }
  at(e) {
    const b = this.cv.getBoundingClientRect(), n = 46;
    const c = Math.floor((e.clientX - b.left) / b.width * n), r = Math.floor((e.clientY - b.top) / b.height * SEOUL.length);
    return GU[(SEOUL[r] || "")[c]] || "";
  }
  hover(gu) {
    if (gu === this.over) return;
    this.over = gu;
    this.cv.style.cursor = gu ? "pointer" : "";
    this.draw();
    if (this.say) this.say(gu);
  }
  set(counts, picked) { this.counts = counts; this.picked = picked || new Set(); this.draw(); }
  draw() {
    const w = this.host.clientWidth, cols = 46, cell = w / cols, dpr = Math.min(3, window.devicePixelRatio || 1);
    if (!w) return;
    this.cv.width = Math.round(w * dpr); this.cv.height = Math.round(cell * SEOUL.length * dpr);
    this.cv.style.height = cell * SEOUL.length + "px";
    const g = this.cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.textAlign = "center"; g.textBaseline = "middle";
    const ink = token("--ink"), sky = token("--sky"), wash = token("--sky-2"), paper = token("--paper");
    const max = Math.max(1, ...Object.values(this.counts));
    SEOUL.forEach((row, r) => [...row].forEach((ch, c) => {
      const x = (c + .5) * cell, y = (r + .55) * cell;
      if (ch === "~") { g.globalAlpha = 1; g.fillStyle = sky; g.font = `700 ${cell * 1.5}px "IBM Plex Sans KR", sans-serif`; g.fillText("~", x, y); return; }
      const gu = GU[ch];
      if (!gu) return;
      const v = Math.pow((this.counts[gu] || 0) / max, .7), on = this.picked.has(gu), hot = this.over === gu;
      if (on || hot) { g.globalAlpha = 1; g.fillStyle = on ? ink : wash; g.fillRect(c * cell - .3, r * cell - .3, cell + .6, cell + .6); }
      const name = gu.slice(0, -1);
      g.globalAlpha = on || hot ? 1 : this.counts[gu] ? .34 + .66 * v : .16;
      g.fillStyle = on ? paper : ink;
      g.font = `${v > .55 ? 700 : 500} ${(cell * (on || hot ? 1.02 : .62 + .5 * v)).toFixed(2)}px "IBM Plex Sans KR", "Malgun Gothic", sans-serif`;
      g.fillText(name[c % name.length], x, y);
    }));
    g.globalAlpha = 1;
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
  n: p.name, a: p.address || "", d: p.district || guIn(p.address) || "", t: p.bizType || p.category || "",
  k: p.link ? "food" : R.kindOf(p), u: p.url || "", c: p.lat ? [p.lat, p.lon || p.lng] : undefined,
  o: p.day || "", post: p.link ? 1 : undefined,
});
const RING = '<svg class="ring" viewBox="0 0 52 52" aria-hidden="true"><path pathLength="100" d="M31 5C15 1 4 12 4 26c0 14 11 22 24 22 13-1 21-11 20-24C47 11 35 2 19 7"/></svg>';
/** 가게 글자. 누르면 신문 광고에 동그라미 치듯 둘러지고 가볼 곳에 담긴다. */
R.seal = function (shop) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "seal"; b.tabIndex = -1; b.title = "누르면 가볼 곳에 담아요";
  b.setAttribute("aria-hidden", "true");
  b.innerHTML = R.glyph(shop.name || shop.n || "", shop.kind || shop.k || R.kindOf(shop)) + RING;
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
R.tip = function (el, text) {
  const on = () => {
    const t = typeof text === "function" ? text() : text;
    if (!t) return;
    if (!tip) { tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("role", "status"); document.body.append(tip); }
    tip.textContent = "";
    t.forEach((line, i) => { const s = document.createElement(i ? "span" : "b"); s.textContent = line; tip.append(s); });
    tip.hidden = false;
    const b = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, b.left + b.width / 2 - w / 2)) + "px";
    tip.style.top = (b.top - h - 8 > 4 ? b.top - h - 8 : Math.min(b.bottom + 8, innerHeight - h - 8)) + "px";
  };
  const off = () => { if (tip) tip.hidden = true; };
  el.addEventListener("pointerenter", on); el.addEventListener("focus", on);
  el.addEventListener("pointerleave", off); el.addEventListener("blur", off); el.addEventListener("click", off);
};

/* ── 글쓰기·순위·분석 머리: 천 한 자락과 고양이 ──────────── */
R.band = function (host, { at = .8, words = [] } = {}) {
  const sky = document.createElement("div"), svg = document.createElementNS(SVGNS, "svg");
  sky.className = "band-cat"; svg.setAttribute("class", "band-cloth"); svg.setAttribute("aria-hidden", "true");
  host.append(sky, svg);
  const cat = new R.Cat(sky, { size: 118, words });
  const lay = () => {
    const w = host.clientWidth, r = R.rng(7), n = Math.round(w / 34), gap = w / n;
    R.weave(svg, w, 46, Array.from({ length: n }, (_, i) => ({ x: (i + .5) * gap, w: 9 + r() * 9 })));
    sky.style.left = Math.round(w < 640 ? w - 136 : w * at - 60) + "px";
  };
  lay();
  let wait = 0;
  window.addEventListener("resize", () => { clearTimeout(wait); wait = setTimeout(lay, 120); });
  requestAnimationFrame(() => host.classList.add("up"));
  if (document.hidden) host.classList.add("up");
  return cat;
};

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", R.drawNav); else R.drawNav();
})();
