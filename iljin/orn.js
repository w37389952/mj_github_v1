/* 무늬 — 상표 테두리, 십자수, 도장, 망점을 그때그때 선으로 그린다.
 *
 * 그림 파일을 쓰지 않는 까닭: 상표의 색이 날마다 바뀐다. 천간의 오행이 위쪽 잉크, 지지의 오행이
 * 아래쪽 잉크다. 그림이었다면 스물다섯 벌이 있어야 하고 어두운 화면용으로 스물다섯 벌이 더 있어야
 * 한다. 색은 전부 CSS 변수로 받으므로 낮과 밤이 바뀌어도 다시 그릴 필요가 없다. */
(function (root) {
  "use strict";
  const 수 = (n) => String(+n.toFixed(1));
  const 점 = (p) => 수(p[0]) + " " + 수(p[1]);

  /* 붓으로 그은 선: 가운데 줄과 굵기를 받아 양쪽 가장자리를 잇는다. */
  function 붓(줄, 굵기) {
    const 위 = [], 아래 = [];
    for (let i = 0; i < 줄.length; i++) {
      const a = 줄[Math.max(0, i - 1)], b = 줄[Math.min(줄.length - 1, i + 1)];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const w = 굵기(i / (줄.length - 1)) / 2, nx = -(b[1] - a[1]) / L * w, ny = (b[0] - a[0]) / L * w;
      위.push([줄[i][0] + nx, 줄[i][1] + ny]);
      아래.push([줄[i][0] - nx, 줄[i][1] - ny]);
    }
    return "M" + 위.concat(아래.reverse()).map(점).join("L") + "Z";
  }
  const 원 = (x, y, r) => `M${수(x - r)} ${수(y)}a${수(r)} ${수(r)} 0 1 0 ${수(2 * r)} 0a${수(r)} ${수(r)} 0 1 0 ${수(-2 * r)} 0z`;
  /* 물방울 잎: 뿌리에서 끝으로, 배가 부르다 */
  function 잎(x, y, 각, 길이, 폭, 휨 = 0) {
    const c = Math.cos(각), s = Math.sin(각), 돌 = (u, v) => 점([x + u * c - v * s, y + u * s + v * c]);
    return `M${돌(0, 0)}C${돌(길이 * .2, -폭 + 휨)} ${돌(길이 * .75, -폭 * .7 + 휨)} ${돌(길이, 휨 * 1.6)}C${돌(길이 * .7, 폭 * .8 + 휨)} ${돌(길이 * .25, 폭 + 휨 * .4)} ${돌(0, 0)}Z`;
  }

  /* 당초문 한 줄. 줄기가 동그라미를 위로 아래로 번갈아 넘어가고, 넘을 때마다 가지 하나가 안으로
   * 감긴다. 가운데를 기준으로 마주 보게 반쪽만 만들고, 쓰는 쪽에서 뒤집어 붙인다. */
  function 당초(길이, 두께) {
    const m = 두께 / 2, R0 = m - 두께 * .1, 반 = 길이 / 2, 시작 = R0 * 1.12;
    const n = Math.max(1, Math.round((반 - 시작) / (R0 * 2)));
    const 칸 = (반 - 시작) / n, R = Math.min(R0, 칸 / 2 * 1.06);
    let d = "";
    for (let k = 0; k < n; k++) {
      const cx = 시작 + 칸 * (k + .5), 위 = k % 2 ? 1 : -1, 줄기 = [], 가지 = [];
      for (let i = 0; i <= 14; i++) { const a = Math.PI * (1 - i / 14); 줄기.push([cx + 칸 / 2 * Math.cos(a), m + 위 * R * Math.sin(a)]); }
      d += 붓(줄기, (t) => 두께 * (.05 + .05 * Math.sin(Math.PI * t)));
      for (let i = 0; i <= 34; i++) {
        const t = i / 34, a = 위 * 1.42 * 2 * Math.PI * t, r = 1 - t * .8;
        가지.push([cx + 칸 / 2 * r * Math.cos(a) * (1 - .06 * t), m - R * r * Math.sin(a)]);
      }
      d += 붓(가지, (t) => 두께 * (.085 - .035 * t));
      const 끝 = 가지[가지.length - 1], 옆 = cx + 칸 / 2 - 두께 * .02;
      d += 원(끝[0], 끝[1], 두께 * .062);
      // 줄기와 테두리 사이 세모난 빈틈을 잎으로 채운다
      d += 잎(옆, m + 위 * R * .5, 위 * (Math.PI * .5 - .5), 두께 * .34, 두께 * .075, 위 * 두께 * .03);
      d += 잎(옆, m - 위 * R * .48, -위 * (Math.PI * .5 + .42), 두께 * .3, 두께 * .07, 위 * 두께 * .03);
    }
    // 가운데는 연꽃 한 송이. 판(안쪽)에서 바깥으로 핀다.
    const T = 두께, p = (x, y) => 점([반 + x * T, y * T]);
    const 꽃 = `M${p(0, .86)}C${p(-.2, .62)} ${p(-.2, .36)} ${p(0, .1)}C${p(.2, .36)} ${p(.2, .62)} ${p(0, .86)}Z` +
      [1, -1].map((s) =>
        `M${p(s * .07, .88)}C${p(s * .24, .7)} ${p(s * .24, .46)} ${p(s * .33, .24)}C${p(s * .5, .52)} ${p(s * .4, .82)} ${p(s * .07, .88)}Z` +
        `M${p(s * .16, .92)}C${p(s * .4, .86)} ${p(s * .5, .72)} ${p(s * .6, .5)}C${p(s * .68, .8)} ${p(s * .46, .96)} ${p(s * .16, .92)}Z`).join("");
    return { 반쪽: d, 꽃, 반 };
  }

  /* 십자수. 무늬는 글자 그림으로 적고, 사분의 일만 적은 것은 접어서 편다. */
  function 도안(줄들, 접기 = "") {
    let g = 줄들.trim().split("\n").map((s) => s.trim().split(""));
    if (접기.includes("가로")) g = g.map((r) => r.concat(r.slice(0, -1).reverse()));
    if (접기.includes("세로")) g = g.concat(g.slice(0, -1).reverse().map((r) => r.slice()));
    return g;
  }
  const 엑스 = (x, y, 칸) => { const 틈 = 칸 * .16, l = 수(칸 - 2 * 틈); return `M${수(x + 틈)} ${수(y + 틈)}l${l} ${l}m0-${l}l-${l} ${l}`; };
  function 십자길(g, 칸, x0 = 0, y0 = 0) {
    let d = "";
    g.forEach((r, y) => r.forEach((c, x) => { if (c === "#") d += 엑스(x0 + x * 칸, y0 + y * 칸, 칸); }));
    return d;
  }
  const 별 = 도안(`
...##..
...###.
...###.
###.##.
####.#.
.####..
......#`, "가로세로");
  /* 참고한 붉은 십자수처럼 하트 소용돌이 둘 사이에 별을 둔 세로 도안 */
  const 하트 = 도안(`
..........#
.........##
........###
.........##
...####...#
.##....#...
##......#..
#...##...#.
#..#..#...#
#..#...#..#
#...#..#..#
##....##.#.
.######.#..
...##..#...
......##...
.......##..
........###
.........##
..........#`, "가로");

  /* 망점: 끝이 둥근 점선 한 줄이 점 한 줄이다. 줄마다 굵기를 달리해 잉크가 스러지게 한다. */
  function 망점(x, y, w, 줄수, 간격, 방향, 색) {
    let s = "";
    for (let i = 0; i < 줄수; i++) {
      const t = (i + .5) / 줄수, 굵 = 간격 * 1.38 * Math.sqrt(1 - t), Y = y + 방향 * (i + .5) * 간격 * .866;
      s += `<path d="M${수(x - 간격 + (i % 2 ? 간격 / 2 : 0))} ${수(Y)}H${수(x + w + 간격)}" stroke="${색}" stroke-width="${수(굵)}" stroke-dasharray="0 ${간격}" stroke-linecap="round" fill="none"/>`;
    }
    return s;
  }

  /* 두 잉크: 위는 천간의 색, 아래는 지지의 색. 가운데는 두 잉크의 망점이 겹쳐 셋째 색이 된다. */
  const 두잉크 = (w, h, 가운데, 위색, 아래색, 줄수, 간격) => {
    const 겹 = 줄수 * 간격 * .866, 위끝 = 가운데 - 겹 * .22, 아래끝 = 가운데 + 겹 * .22;
    return `<g style="isolation:isolate"><rect width="${w}" height="${수(위끝)}" fill="${위색}"/>${망점(0, 위끝, w, 줄수, 간격, 1, 위색)}` +
      `<g class="겹잉크"><rect y="${수(아래끝)}" width="${w}" height="${수(h - 아래끝)}" fill="${아래색}"/>${망점(0, 아래끝, w, 줄수, 간격, -1, 아래색)}</g></g>`;
  };

  let 번호 = 0;
  const 네모 = (x, y, w, h) => `M${수(x)} ${수(y)}h${수(w)}v${수(h)}h${수(-w)}z`;
  const 세로글 = (글, x, y, 크기, 간 = 1.18) => [...글].map((c, i) => (c === " " ? "" : `<text x="${수(x)}" y="${수(y + i * 크기 * 간)}">${c}</text>`)).join("");

  /* 오늘의 상표. 색은 CSS 변수 이름(목·화·토·금·수)으로 받는다.
   *   o: { 간, 지, 간색, 지색, 왼글, 오른글:[위,아래], W, H } */
  function 상표(o) {
    const W = o.W ?? 343, H = o.H ?? 420, T = o.T ?? 38, id = "s" + ++번호, 안 = T + 9;
    const a = `var(--${o.간색})`, b = `var(--${o.지색})`, 판W = W - 2 * 안, 판H = H - 2 * 안;
    const 가 = 당초(W - 2 * T, T), 세 = 당초(H - 2 * T, T);
    const 띠 = (d, 변환) => `<g transform="${변환}"><path d="${d.반쪽}" transform="translate(${수(d.반)} 0)"/><path d="${d.반쪽}" transform="translate(${수(d.반)} 0) scale(-1 1)"/><path d="${d.꽃}"/></g>`;
    const 별칸 = (T - 7) / 별.length, 별길 = 십자길(별, 별칸);
    const 글 = Math.min(판H * .5, 판W * .66);
    const 자 = (c, y) => `<text x="${W / 2}" y="${수(y)}">${c}</text>`;
    return `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">
<defs><clipPath id="${id}"><path clip-rule="evenodd" d="${네모(0, 0, W, H)}${네모(T, T, W - 2 * T, H - 2 * T)}"/><path d="${네모(안, 안, 판W, 판H)}"/></clipPath></defs>
<g clip-path="url(#${id})">${두잉크(W, H, H / 2, a, b, 12, 5)}</g>
<g fill="var(--종이)">${띠(가, `translate(${T} 0)`)}${띠(가, `translate(${T} ${H}) scale(1 -1)`)}${띠(세, `matrix(0 1 1 0 0 ${T})`)}${띠(세, `matrix(0 1 -1 0 ${W} ${T})`)}</g>
<g fill="none" stroke="var(--종이)" stroke-width="1.2" stroke-linecap="round">${[[0, 0], [W - T, 0], [0, H - T], [W - T, H - T]].map(([x, y]) => `<path transform="translate(${x + 3.5} ${y + 3.5})" d="${별길}"/>`).join("")}</g>
<g fill="none" stroke="var(--종이)" stroke-width="1.5"><path d="M${T} 0V${H}M${W - T} 0V${H}M0 ${T}H${W}M0 ${H - T}H${W}"/><rect x="3" y="3" width="${W - 6}" height="${H - 6}" stroke-width=".9"/></g>
<g class="붓글" font-size="${수(글)}" stroke-width="${수(글 * .034)}">${자(o.간, 안 + 판H * .25 + 글 * .335)}${자(o.지, 안 + 판H * .745 + 글 * .335)}</g>
<g class="새김">${o.왼글 ? 세로글(o.왼글, 안 + 17, 안 + 26, 14.5) : ""}${o.오른글 ? 세로글(o.오른글[0], W - 안 - 17, 안 + 26, 14.5) + 세로글(o.오른글[1], W - 안 - 17, H - 안 - 14 - (o.오른글[1].length - 1) * 14.5 * 1.18, 14.5) : ""}</g>
</svg>`;
  }

  /* 작은 딱지. 테두리 없이 두 잉크와 두 글자만. */
  function 딱지(간, 지, 간색, 지색, W = 48, H = 68) {
    const 글 = Math.min(H * .47, W * .74);
    return `<svg class="딱지" viewBox="0 0 ${W} ${H}" aria-hidden="true">${두잉크(W, H, H / 2, `var(--${간색})`, `var(--${지색})`, 4, 3.2)}<rect x="2.2" y="2.2" width="${수(W - 4.4)}" height="${수(H - 4.4)}" fill="none" stroke="var(--종이)" stroke-width="1"/><g class="붓글" font-size="${수(글)}" stroke-width="${수(글 * .03)}"><text x="${W / 2}" y="${수(H * .26 + 글 * .335)}">${간}</text><text x="${W / 2}" y="${수(H * .735 + 글 * .335)}">${지}</text></g></svg>`;
  }

  /* 도장 글자. 상표의 붉은 도장처럼 모난 획으로만 쓴다. 자리는 36×36. */
  const 획 = {
    大吉: "M2 5.5H34M18 .5V5.5M18 5.5L5 14.5M18 5.5L31 14.5M4 19.5H32M18 16.5V24M9.5 24H26.5M7 28.5H29V35.5H7Z",
    吉: "M2 5H34M18 .5V15M8 15H28M6 21.5H30V34.5H6Z",
    平: "M2 4H34M9.5 9.5V15.5M26.5 9.5V15.5M2 21H34M18 4V35.5",
    凶: "M4 9V34H32V9M10 3.5L26 25M26 3.5L10 25",
    大凶: "M2 5.5H34M18 .5V5.5M18 5.5L5 14.5M18 5.5L31 14.5M4 20V35H32V20M10.5 18L25.5 29.5M25.5 18L10.5 29.5",
    宜: "M18 .5V5M3 11.5V5.5H33V11.5M9.5 32V13H26.5V32M9.5 19.5H26.5M9.5 26H26.5M2 33.5H34",
    忌: "M6 3H30V10.5H7.5V18.5H31M4.5 24.5V33M11.5 22V34H26V29.5M18.5 21.5V26M31.5 23.5V30",
  };
  const 등급글 = ["大凶", "凶", "平", "吉", "大吉"];
  /* 모서리를 두 번 꺾은 아(亞)자 틀. 꽉=true면 잉크를 채우고 글자를 비운다. */
  function 도장(글, 꽉 = false) {
    return `<svg class="도장${꽉 ? " 꽉" : ""}" viewBox="0 0 64 64" aria-hidden="true"><path class="도장틀" d="M18 3.5H46V9.5H54.5V18H60.5V46H54.5V54.5H46V60.5H18V54.5H9.5V46H3.5V18H9.5V9.5H18Z"/><path class="도장획" transform="translate(14 14)" d="${획[글]}"/></svg>`;
  }

  /* 회문 띠: 네모난 소용돌이를 잇는다. 상표 아래 붉은 띠에서 왔다. 칸 수만큼 CSS로 되풀이한다. */
  const 회문칸 = "M1 1H23V15H5V6H18V10.5H10";

  /* 잉크가 덜 묻은 티끌. 한 번만 만들어 CSS 변수로 걸고, 종이색을 이 구멍으로 비춰 보인다. */
  function 티끌(크기 = 220) {
    const c = document.createElement("canvas");
    c.width = c.height = 크기;
    const g = c.getContext("2d");
    let s = 20260;
    const r = () => (s = (s * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 크기 * 크기 * .016; i++) {
      g.fillStyle = `rgba(0,0,0,${(.25 + r() * .6).toFixed(2)})`;
      const 굵 = r() < .93 ? .5 + r() * .7 : 1.2 + r() * 1.6;
      g.beginPath();
      g.arc(r() * 크기, r() * 크기, 굵 / 2, 0, 7);
      g.fill();
    }
    return c.toDataURL("image/png");
  }

  root.Orn = { 붓, 원, 잎, 당초, 도안, 엑스, 십자길, 별, 하트, 망점, 두잉크, 상표, 딱지, 획, 등급글, 도장, 회문칸, 티끌, 수 };
})(typeof window !== "undefined" ? window : globalThis);
