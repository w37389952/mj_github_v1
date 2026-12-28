/* 오피스 그림 창고: 방마다 붙는 성냥갑 라벨과 직원 얼굴.
   전부 여기서 직접 그린 SVG다(남의 그림·사진 없음). 일본어(가나·한자)는 넣지 않는다(MJ 요청).
   index.html이 쓰는 것: MJ_LABELS.label(방, 이모지) 라벨, .face(방) 직원 얼굴, .flame 불꽃, .defs 무늬.
   새 방을 만들면 그림이 없어도 이모지 성냥 라벨과 기본 얼굴이 나온다. 그림을 그려 주려면 ART·ROOM·LOOK에 더한다. */
(() => {
  // ── 잉크 ── 다섯 색뿐이다(MJ 요청). MJ가 준 빈티지 성냥갑 그림에서 골랐다. 다른 색도, 옅게 섞은 색도 쓰지 않는다.
  // 이웃한 모양이 같은 색이면 먹선으로 나눈다. 주홍은 작은 포인트로만 쓴다: 넓게 칠하면 미션·마감이 묻힌다.
  const C = { ink: "#1d1e1a", cream: "#ece1c8", red: "#c9431f", green: "#1f5c4d", mus: "#e2ac4c" };
  const FIRE = { out: C.red, mid: C.mus, in: C.cream };
  const n1 = v => Math.round(v * 10) / 10;

  // ── 그리기 도구 ──
  const path = (d, fill = "none", x = "") => `<path d="${d}" fill="${fill}" ${x}/>`;
  const ln = (d, w = 2, col = C.ink, x = "") => `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${x}/>`;
  const circ = (x, y, r, fill, e = "") => `<circle cx="${n1(x)}" cy="${n1(y)}" r="${r}" fill="${fill}" ${e}/>`;
  const oval = (x, y, rx, ry, fill, e = "") => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}" ${e}/>`;
  const rect = (x, y, w, h, fill, rx = 0, e = "") => `<rect x="${n1(x)}" y="${n1(y)}" width="${n1(w)}" height="${n1(h)}" rx="${rx}" fill="${fill}" ${e}/>`;
  const g = (inner, t = "", x = "") => `<g ${t ? `transform="${t}"` : ""} ${x}>${inner}</g>`;
  const st = (w = 2.5, col = C.ink) => `stroke="${col}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;
  const poly = (pts, fill, x = "") => `<polygon points="${pts.map(p => `${n1(p[0])},${n1(p[1])}`).join(" ")}" fill="${fill}" ${x}/>`;
  const burst = (cx, cy, r1, r2, n, fill, rot = 0, x = "") => poly(Array.from({ length: n * 2 }, (_, i) => {
    const a = (rot + i * 180 / n - 90) * Math.PI / 180, r = i % 2 ? r2 : r1;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  }), fill, x);
  const star = (cx, cy, r, fill, x = "") => burst(cx, cy, r, r * .42, 5, fill, 0, x);
  const spark = (cx, cy, r, fill) => path(`M${cx},${cy - r}Q${cx},${cy} ${cx + r},${cy}Q${cx},${cy} ${cx},${cy + r}Q${cx},${cy} ${cx - r},${cy}Q${cx},${cy} ${cx},${cy - r}Z`, fill);

  // ── 글씨 ── 한글은 한 자에 0.78em쯤. 칸보다 길면 textLength로 줄인다.
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const FONT = { ko: "var(--f-sign)", en: "var(--f-slab)" };
  const EM = { ko: [.78, .52], en: [.9, .68] };      // 한글 한 자, 영문 한 자의 폭
  const wide = (s, font, sp) => [...s].reduce((a, c) => a + (/[ㄱ-힣]/.test(c) ? EM[font][0] : c === " " ? .3 : EM[font][1]) + sp, 0);
  function tx(s, x, y, size, fill, { font = "ko", anchor = "middle", max = 0, sp = 0, extra = "" } = {}) {
    const w = wide(s, font, sp) * size;
    const fit = max && w > max ? `textLength="${max}" lengthAdjust="spacingAndGlyphs"` : "";
    return `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" text-anchor="${anchor}" style="font-family:${FONT[font]};letter-spacing:${sp}em" ${fit} ${extra}>${esc(s)}</text>`;
  }
  // 세로 글씨: y는 첫 글자의 밑줄 자리. 길면 간격과 크기를 같이 줄여 칸 안에 넣는다.
  function vt(s, x, y, size, step, fill, { font = "ko", max = 0, extra = "" } = {}) {
    const cs = [...s];
    let ys = [], at = y;
    const need = cs.reduce((a, c) => a + (c === " " ? step * .45 : step), 0);
    const k = max && need > max ? max / need : 1;
    cs.forEach(c => { if (c === " ") at += step * .45 * k; else { ys.push(n1(at)); at += step * k; } });
    const body = cs.filter(c => c !== " ").join("");
    return `<text x="${ys.map(() => x).join(" ")}" y="${ys.join(" ")}" font-size="${n1(size * k)}" fill="${fill}" text-anchor="middle" style="font-family:${FONT[font]}" ${extra}>${esc(body)}</text>`;
  }
  // 옆으로 누운 영문(오른쪽 가장자리용)
  const side = (s, x, y, size, fill, { font = "en", max = 0, dir = 90, sp = .06 } = {}) => g(tx(s, 0, 0, size, fill, { font, max, sp }), `translate(${x} ${y}) rotate(${dir})`);
  // 휘어진 글씨. id는 방마다 달라야 한다.
  const curved = (id, d, s, size, fill, { font = "en", sp = .06 } = {}) => `<path id="${id}" d="${d}" fill="none"/><text font-size="${size}" fill="${fill}" text-anchor="middle" style="font-family:${FONT[font]};letter-spacing:${sp}em"><textPath href="#${id}" startOffset="50%">${esc(s)}</textPath></text>`;

  // ── 자주 쓰는 모양 ──
  const ribbon = (x, y, w, h, fill, edge = C.ink, tail = 13) => {
    const b = y + h, d = 7;
    return poly([[x - tail, y + d], [x + 10, y + d], [x + 10, b + d], [x - tail, b + d], [x - tail + 8, y + h / 2 + d]], fill, st(2, edge))
      + poly([[x + w + tail, y + d], [x + w - 10, y + d], [x + w - 10, b + d], [x + w + tail, b + d], [x + w + tail - 8, y + h / 2 + d]], fill, st(2, edge))
      + poly([[x, b], [x + 10, b], [x + 10, b + d]], edge) + poly([[x + w, b], [x + w - 10, b], [x + w - 10, b + d]], edge)
      + rect(x, y, w, h, fill, 0, st(2, edge));
  };
  const pine = (x, y, s, col = C.ink) => g(
    path("M0,-46L7,-34L4,-34L13,-20L8,-20L19,-3L3,-3L3,6L-3,6L-3,-3L-19,-3L-8,-20L-13,-20L-4,-34L-7,-34Z", col), `translate(${x} ${y}) scale(${s})`);
  const flame = (x, y, s, rot = 0, f = FIRE) => g(
    path("M0,-46C7,-30 22,-20 20,-1C19,13 10,20 0,20C-10,20 -20,13 -20,-1C-20,-12 -12,-17 -10,-28C-6,-24 -4,-20 -4,-17C0,-24 2,-34 0,-46Z", f.out, st(2.4)) +
    path("M1,-24C5,-14 12,-9 11,2C10,11 5,15 0,15C-6,15 -11,11 -11,3C-11,-4 -6,-7 -5,-13C-3,-11 -2,-9 -1,-8C1,-13 2,-18 1,-24Z", f.mid) +
    path("M0,-5C3,0 6,3 5,8C4,12 2,13 0,13C-3,13 -5,11 -5,8C-5,4 -1,2 0,-5Z", f.in), `translate(${x} ${y}) rotate(${rot}) scale(${s})`);
  const note = (x, y, s, fill, two) => g(two
    ? path("M-14,-26L16,-32V8A9,7 -15 1 1 10,1V-18L-8,-14V14A9,7 -15 1 1 -14,7Z", fill)
    : path("M-2,-30C4,-20 16,-20 14,-4C10,-12 4,-12 3,-12V10A10,8 -15 1 1 -2,3Z", fill), `translate(${x} ${y}) scale(${s})`);
  const heart = (x, y, s, fill, x2 = "") => g(path("M0,16C-18,2 -18,-14 -8,-15C-3,-15 0,-11 0,-8C0,-11 3,-15 8,-15C18,-14 18,2 0,16Z", fill, x2), `translate(${x} ${y}) scale(${s})`);
  const cloud = (x, y, s) => g(path("M-31,9H28A8.5,8.5 0 0 0 28,-8A12,12 0 0 0 6,-13A10,10 0 0 0 -11,-7A8,8 0 0 0 -24,-3A6.2,6.2 0 0 0 -31,9Z", C.cream, st(2.6)) + ln("M4,1a5.6,5.6 0 1 1 6,5M-17,3a4,4 0 1 1 4,3.4", 2.2, C.red), `translate(${x} ${y}) scale(${s})`);
  // 라벨 테두리
  const field = (fill, x = 8) => rect(x, x, 240 - x * 2, 300 - x * 2, fill, 3);
  const rule = (inset, col, w = 2, rx = 2) => rect(inset, inset, 240 - inset * 2, 300 - inset * 2, "none", rx, st(w, col));

  // ── 방마다 라벨 ── 이름(n)은 data.json에서 온 것을 그대로 쓴다. w는 낱말로 나눈 것.
  const ART = {
    // 밥상 치트키: 소반에 차린 고봉밥, 김치, 뚝배기. 숟가락은 열쇠
    bapsang: ({ n, en }) => field(C.green) + rule(14, C.ink, 2)
      + ln("M84,92c-8,-8 8,-14 0,-24M104,86c-8,-8 8,-14 0,-24M124,92c-8,-8 8,-14 0,-24", 4, C.cream)
      + [1, -1].map(d => g(path("M-66,204C-72,216 -58,226 -70,244H-55C-46,230 -56,220 -48,208Z", C.red, st(3)), `translate(104 0) scale(${d} 1)`)).join("") + path("M30,204C70,222 138,222 178,204L172,217C162,212 152,223 140,219C128,214 116,228 104,228C92,228 80,214 68,219C56,223 46,212 36,217Z", C.red, st(2.6))
      + oval(104, 201, 84, 18, C.red, st(3)) + oval(104, 197, 76, 13, C.red)
      + path("M65,152H143C143,180 135,196 122,199H86C73,196 65,180 65,152Z", C.mus, st(3)) + ln("M74,164C76,178 81,188 88,193", 4, C.cream) + path("M88,199H120L117,205H91Z", C.mus, st(2.6))
      + path("M67,152C62,122 82,100 104,100C126,100 146,122 141,152Z", C.cream, st(3)) + ln("M78,140l5,-4M90,146l6,-1M118,145l6,2M129,136l3,5M76,128l4,-3M126,126l4,3", 2, C.mus) + rect(59, 147, 90, 10, C.mus, 5, st(3))
      + g(path("M70,128C60,112 78,96 96,101C106,86 138,88 143,104C162,104 166,124 150,132C140,148 84,150 70,128Z", C.cream, st(3.4)) + circ(112, 118, 17, C.mus, st(3.4)) + ln("M104,113c2,-5 6,-6 9,-6", 3, C.cream), "translate(22 27) scale(.73)")
      + path("M26,186H64C62,196 56,200 45,200C34,200 28,196 26,186Z", C.cream, st(2.6)) + path("M29,186C28,178 34,177 37,179C38,171 47,171 49,177C54,172 62,177 60,186Z", C.red, st(2.4)) + ln("M37,185l3,-5M46,185l1,-7M53,185l3,-4", 2, C.cream) + ln("M34,193H56", 1.8, C.green)
      + path("M144,176H184C184,192 178,200 170,201H158C150,200 144,192 144,176Z", C.ink) + rect(140, 171, 48, 8, C.ink, 4) + path("M146,172C147,162 153,164 156,166C158,158 168,158 170,165C175,161 182,164 182,172Z", C.red, st(2.4)) + rect(150, 164.5, 9, 7.5, C.cream, 1, st(1.8)) + ln("M165,168h6M174,169l4,-2", 2.4, C.cream) + ln("M150,186C152,192 156,196 160,197", 2, C.mus)
      + g(oval(0, 0, 15, 21, C.mus, st(3)) + oval(-3, -3, 7, 12, C.cream) + rect(-3.5, 20, 7, 116, C.mus, 1, st(3)) + path("M3,104h12v7h-6v7h9v8H3Z", C.mus, st(3)) + rect(-2, 100, 4, 28, C.mus), "translate(208 98) rotate(4)")
      + ribbon(30, 24, 180, 32, C.cream) + tx(n, 120, 49, 27, C.ink, { max: 168 })
      + rect(14, 254, 212, 32, C.ink) + tx(en, 120, 277, 18, C.cream, { font: "en", max: 196, sp: .04 }),

    // 티스토리: 공책으로 지은 집, 굴뚝은 연필
    noteHouse: ({ w }) => field(C.mus) + rect(8, 8, 224, 284, "url(#lb-ht-paper)", 3)
      + ln("M171,49c-3,-13 -21,-12 -19,-2c2,8 14,3 11,-7c-3,-13 -24,-10 -22,1c2,8 14,3 11,-7c-3,-12 -24,-9 -22,2c1,7 11,4 10,-4", 3.2, C.cream)
      + rect(161, 74, 20, 60, C.red, 0, st(3)) + rect(167.5, 74, 7, 60, C.cream) + path("M161,75L171,50L181,75Z", C.cream, st(3)) + path("M167.6,58.5L171,50L174.4,58.5Z", C.ink)
      + path("M78,252V150L138,96L198,150V252Z", C.cream, st(3.2))
      + ln("M106,170H190M106,184H190M106,198H190M106,212H190M106,226H190M106,240H190", 1.4, C.mus)
      + ln("M101,132V250", 1.6, C.red)
      + path("M150,252V210A15,15 0 0 1 180,210V252Z", C.green, st(3)) + circ(174, 232, 2.4, C.red)
      + circ(138, 140, 14, C.mus, st(3)) + ln("M138,127V153M125,140H151", 2.2)
      + ln("M108,177l4,5l8,-10M108,205l4,5l8,-10M108,233l4,5l8,-10", 3.6, C.red)
      + ln("M125,180H142M125,208H141M125,236H141", 3, C.ink)
      + path("M138,86L212,152L203,162L138,104L73,162L64,152Z", C.red, st(3.2))
      + [162, 177, 192, 207, 222, 237].map(y => oval(78, y, 8, 3.4, "none", st(2.6))).join("")
      + vt(w[0] || "", 38, 74, 37, 39, C.ink, { max: 176 })
      + tx(w.slice(1).join(" "), 120, 281, 25, C.ink, { max: 198, sp: .03 }),

    // 수노: 카드처럼 놓인 레코드판
    record: ({ n, en }) => rect(8, 8, 224, 284, C.ink, 14) + rect(12, 11, 213, 278, C.cream, 11)
      + rect(43, 22, 152, 256, "none", 7, st(2.4, C.cream))
      + circ(119, 120, 66, C.ink) + [58, 50, 42, 34].map(r => circ(119, 120, r, "none", `stroke="${C.cream}" stroke-width=".7"`)).join("")
      + path("M119,120L160,72A63,63 0 0 1 174,90Z", C.cream) + path("M119,120L78,168A63,63 0 0 1 64,150Z", C.cream)
      + circ(119, 120, 25, C.red) + circ(119, 120, 16, "none", `stroke="${C.cream}" stroke-width="1.6"`) + circ(119, 120, 4, C.cream)
      + circ(181, 44, 9, C.cream, st(2.6)) + circ(181, 44, 3, C.ink) + ln("M181,52L179,116L160,142", 5, C.ink) + ln("M181,52L179,116L160,142", 2, C.cream)
      + g(rect(-6, -4, 12, 20, C.red, 2, st(2.4)), "translate(158 144) rotate(36)")
      + note(82, 236, .95, C.red) + note(120, 240, .95, C.red, 1) + note(158, 236, .95, C.red)
      + note(57, 42, .42, C.red) + g(note(0, 0, .42, C.red), "translate(181 262) rotate(180)")
      + vt(n, 27, 42, 23, 25, C.ink, { max: 246 })
      + side(en, 206, 150, 17, C.ink, { max: 250 }),

    // HARPH STUDIO: 막이 오른 무대와 마이크
    stage: ({ n, en }) => field(C.mus) + rule(12, C.cream, 5)
      + path("M15,15H84C84,86 62,140 34,168C40,206 38,250 38,285H15Z", C.green, st(2.4)) + path("M225,15H156C156,86 178,140 206,168C200,206 202,250 202,285H225Z", C.green, st(2.4))
      + ln("M34,20C34,80 28,130 22,160M54,20C54,80 42,130 30,160M206,20C206,80 212,130 218,160M186,20C186,80 198,130 210,160M27,176V280M213,176V280", 2, C.ink)
      + rect(18, 162, 20, 9, C.mus, 4, st(2.2)) + rect(202, 162, 20, 9, C.mus, 4, st(2.2))
      + path("M15,15H225V36A21,17 0 0 1 183,36A21,17 0 0 1 141,36A21,17 0 0 1 99,36A21,17 0 0 1 57,36A21,17 0 0 1 15,36Z", C.green, st(2.4))
      + ln("M15,38A21,17 0 0 0 57,38A21,17 0 0 0 99,38A21,17 0 0 0 141,38A21,17 0 0 0 183,38A21,17 0 0 0 225,38", 2.6, C.mus, 'transform="translate(0 3)"')
      + star(120, 84, 19, C.cream, st(2.4)) + spark(80, 108, 9, C.cream) + spark(162, 112, 9, C.cream) + spark(92, 150, 6, C.cream) + spark(152, 156, 6, C.cream)
      + rect(116, 196, 8, 24, C.ink) + rect(104, 192, 32, 9, C.mus, 3, st(2.6))
      + rect(91, 108, 58, 86, C.cream, 27, st(3.2)) + ln("M98,126H142M94,136H146M94,160H146M94,170H146M98,180H142", 3) + rect(91, 143, 58, 10, C.green, 0, st(2.6)) + ln("M120,110V142M120,154V192", 3)
      + ln("M103,122V140M137,122V140M103,157V182M137,157V182", 2)
      + ribbon(32, 214, 176, 36, C.cream) + tx(n, 120, 240, 21, C.ink, { font: /[ㄱ-힣]/.test(n) ? "ko" : "en", max: 162 })
      + tx(en, 120, 279, 11.5, C.ink, { font: "en", max: 130, sp: .12 }),

    // 인플루언서: 한복에 댕기머리를 하고 궁궐 처마 아래에서 셀카를 찍는다. 손가락 하트, 색동
    hanbok: ({ n, en }) => {
      const saek = [C.red, C.mus, C.green, C.cream, C.red, C.mus], cut = (pts, fill) => poly(pts, fill, st(2));
      const eave = Array.from({ length: 15 }, (_, i) => { const t = i / 14; return [n1(66 + 170 * t), n1((1 - t) ** 2 * 32 + 2 * t * (1 - t) * 42 + t * t * 16)]; }), low = eave.map(([x, y]) => `${x},${y}`).join("L");
      return field(C.mus)
        // 처마: 기와, 막새, 단청 칠한 서까래
        + ln(`M${low}`, 34, C.ink) + ln(`M${low}`, 29, C.red) + eave.map(([x, y]) => circ(x, y + 9.5, 4.5, C.green, st(1.6)) + circ(x, y + 9.5, 1.5, C.cream)).join("")
        + path(`M62,8H240V${eave[14][1]}L${eave.slice().reverse().map(([x, y]) => `${x},${y}`).join("L")}L62,${eave[0][1]}Z`, C.ink, st(2.4)) + ln(eave.map(([x, y]) => `M${x},${y}V8`).join(""), 1.4, C.cream) + eave.map(([x, y]) => circ(x, y, 5.2, C.cream, st(1.8))).join("")
        // 치마, 목, 저고리
        + path("M92,230C84,250 76,272 72,300H240V256C216,258 200,246 184,230Z", C.red, st(2.8)) + ln("M104,248C98,262 95,278 94,292M122,250C118,264 117,280 117,292M150,251V292M194,250C200,264 204,280 206,292", 2, C.ink)
        + path("M125,158H151V184C151,194 125,194 125,184Z", C.cream, st(2.6)) + path("M126.4,168C131,180 145,180 149.6,168V164H126.4Z", C.mus)
        + path("M112,186C98,190 84,204 78,224C74,240 82,252 96,248C108,242 114,226 116,212Z", C.green, st(2.8))
        + path("M124,178C110,183 98,190 90,206L94,236C116,245 160,245 184,234C198,250 216,260 240,262V212C212,196 180,184 152,178L138,204Z", C.green, st(2.8)) + ln("M184,234C180,222 178,206 181,190", 1.8)
        + cut([[126, 177], [114, 182], [127, 210], [137, 200]], C.red) + cut([[130, 176], [125, 178], [135, 201], [139, 195]], C.cream)
        + cut([[151, 177], [163, 182], [135, 224], [121, 216]], C.red) + cut([[146, 176], [151, 178], [126, 213], [121, 209]], C.cream)
        + cut([[124, 224], [116, 272], [129, 276], [134, 224]], C.red) + cut([[130, 222], [139, 254], [150, 249], [138, 220]], C.red) + path("M131,219C141,208 157,210 160,218C156,227 141,228 131,223Z", C.red, st(2)) + rect(123, 213, 11, 13, C.red, 2, st(2))
        // 댕기머리: 뒤로 땋아 어깨 앞으로 내린다
        + path("M158,150C172,160 183,174 183,192V240H163V200C163,186 158,176 150,168Z", C.ink) + ln("M164,190l9,7l9,-7M164,201l9,7l9,-7M164,212l9,7l9,-7M164,223l9,7l9,-7M164,234l9,6l9,-6M160,179l10,6l8,-9", 1.8, C.cream)
        + path("M163,240H183L188,282L173,273L158,282Z", C.red, st(2.2)) + rect(160, 236, 26, 8, C.mus, 2, st(2)) + circ(173, 253, 2.2, C.mus) + circ(173, 262, 2.2, C.mus)
        // 얼굴
        + path("M98,120C92,80 112,54 138,54C164,54 184,80 178,120C178,134 172,146 164,150H112C104,146 98,134 98,120Z", C.ink)
        + path("M106,122C96,117 91,130 96,139C99,144 105,143 107,139Z", C.cream, st(2.2))
        + path("M104,110C104,146 118,172 138,172C158,172 172,146 172,110C160,106 146,94 138,76C130,94 116,106 104,110Z", C.cream, st(2.4))
        + ln("M138,78V64", 1.8, C.cream) + ln("M129,66C115,72 105,86 101,104M147,66C161,72 171,86 175,104", 3.4, C.red) + oval(138, 64, 10, 7, C.mus, st(2)) + circ(138, 64, 3.4, C.red)
        + ln("M111,119c6,-5 14,-5 19,-2", 2) + ln("M112,133c3,-6 13,-6 16,0", 3) + ln("M139,132l-3,11h5", 1.8) + circ(114, 147, 8.5, C.red)
        + path("M126,152C134,156 143,156 150,152C148,164 128,164 126,152Z", C.red, st(1.8)) + path("M129,154.4C135,156.6 141,156.6 147,154.4L146,157C140,158.6 135,158.6 130,157Z", C.cream)
        // 폰을 든 손
        + path("M196,92C212,86 222,94 226,110L240,150V190L204,176C200,160 196,150 194,140Z", C.cream, st(2.6))
        + g(rect(-27, -41, 54, 82, C.ink, 8, st(3)) + rect(-22, -36, 25, 25, C.red, 6) + circ(-15.5, -29.5, 4.6, C.cream, st(1.5)) + circ(-4.5, -18.5, 4.6, C.cream, st(1.5)) + circ(-4.5, -29.5, 2.2, C.cream), "translate(172 106) rotate(6)")
        + [[187, 90, 3], [182, 104, 2], [183, 118, 0], [188, 131, -4]].map(([x, y, r]) => g(rect(0, -6.5, 32, 13, C.cream, 6.5, st(2.3)) + rect(1.4, -4.3, 9, 8.6, C.mus, 4.3), `translate(${x} ${y}) rotate(${r})`)).join("") + path("M210,84C221,86 227,101 225,120C223,135 218,141 212,140Z", C.cream)
        + path("M198,164L240,150V264C214,264 200,244 194,214C192,196 194,178 198,164Z", C.green, st(2.8)) + cut([[198, 164], [240, 150], [240, 163], [195.5, 178]], C.red) + cut([[199.5, 158], [240, 144.5], [240, 151], [198, 165]], C.cream)
        // 손가락 하트
        + path("M80,199C75,187 78,177 86,175H96C103,177 105,187 100,198Z", C.cream, st(2.4)) + g(rect(-3.8, -17, 7.6, 20, C.cream, 3.8, st(2)), "translate(87 178) rotate(26)") + g(rect(-3.8, -17, 7.6, 20, C.cream, 3.8, st(2)), "translate(96 178) rotate(-26)") + ln("M86,186h11M86,191h10", 1.5)
        + path("M76,205L102,201C106,219 106,235 100,247C92,257 78,253 74,239C70,227 72,215 76,205Z", C.green, st(2.8)) + cut([[76, 205], [102, 201], [103.5, 212], [73.5, 216]], C.red) + cut([[77, 199], [101, 195.5], [102, 201], [76, 205]], C.cream)
        + heart(82, 144, .74, C.red, st(2.4))
        // 이름과 색동
        + rect(8, 8, 42, 284, C.green) + Array.from({ length: 24 }, (_, i) => rect(50, 8 + i * 12, 12, 12, saek[i % 6])).join("") + ln("M50,8V292M62,8V292", 2)
        + rule(8, C.ink, 3, 3) + vt(n, 29, 48, 29, 33, C.cream, { max: 180 }) + side(en, 25.5, 246, 9, C.mus, { max: 78 });
    },

    // 애니 밴드: 기타 머리에 붙은 불
    guitar: ({ n, en }) => field(C.green) + burst(168, 68, 84, 60, 22, C.mus) + burst(168, 68, 57, 42, 22, C.cream, 8)
      + path("M34,54l22,-8l-6,20l16,-4l-30,40l6,-24l-16,4Z", C.cream, st(2.4)) + path("M190,176l18,-7l-5,16l13,-3l-25,33l5,-20l-13,3Z", C.cream, st(2.4))
      + g(rect(-7, -92, 14, 116, C.ink, 0, st(3)) + ln("M-7,-78H7M-7,-64H7M-7,-50H7M-7,-37H7M-7,-25H7M-7,-14H7M-7,-4H7", 1.6, C.cream)
        + path("M-28,20C-50,10 -54,40 -38,56C-56,72 -52,116 2,116C54,116 58,76 38,58C52,42 48,12 26,22C16,27 -14,27 -28,20Z", C.red, st(3.4))
        + path("M-8,30C6,34 20,30 28,34C32,44 26,54 30,66C38,82 28,98 16,100C22,80 -2,66 -6,56Z", C.cream, st(2)) + rect(-15, 44, 30, 9, C.ink, 3) + rect(-15, 66, 30, 9, C.ink, 3) + rect(-13, 86, 26, 7, C.mus, 2, st(2)) + circ(30, 88, 4, C.ink) + circ(27, 101, 4, C.ink)
        + ln("M-3,-92V88M0,-92V88M3,-92V88", .8, C.cream)
        + path("M-9,-92L-13,-122H11L9,-92Z", C.ink) + flame(0, -122, 1.05, 0, { out: C.red, mid: C.mus, in: C.cream }), "translate(104 163) rotate(33)")
      + rule(13, C.cream, 2) + rect(8, 236, 224, 56, C.ink) + tx(en, 120, 253, 9.5, C.mus, { font: "en", max: 150, sp: .16 }) + tx(n, 120, 281, 27, C.cream, { max: 206 }),

    // 남장여자 로맨스: 뒤집으면 다른 사람이 되는 카드
    card: ({ w, en }) => rect(8, 8, 224, 284, C.green, 14) + rect(42, 16, 156, 268, C.cream, 8) + rect(47, 21, 146, 258, "none", 5, st(1.6))
      + g(cardMan(), "") + g(cardLady(), "rotate(180 120 150)")
      + poly([[42, 172], [198, 120], [198, 128], [42, 180]], C.cream, st(2.2)) + ln("M46,176L194,126", 1.4, C.red, 'stroke-dasharray="2 5"')
      + heart(62, 40, .72, C.red) + g(heart(0, 0, .72, C.red), "translate(178 260) rotate(180)")
      + vt(w[0] || "", 25, 66, 26, 31, C.cream, { max: 220 }) + vt(w.slice(1).join(" "), 215, 168, 26, 31, C.cream, { max: 190 })
      + side(en, 215, 74, 9.5, C.cream, { max: 100 }),

    // 공포 쇼츠: 꺼진 촛불 연기가 된 유령
    ghost: ({ n, en }) => field(C.ink) + circ(150, 100, 60, C.mus) + circ(150, 100, 60, "url(#lb-ht-ink)")
      + [[34, 40], [58, 28], [212, 44], [30, 214], [214, 196], [198, 230], [56, 250]].map(([x, y]) => spark(x, y, 5, C.cream)).join("")
      + path("M134,224C138,208 108,204 106,166C104,120 116,66 152,66C190,66 198,118 192,156C190,180 184,184 176,178C172,190 162,192 156,184C152,198 140,196 142,208C143,216 138,220 134,224Z", C.cream, st(3, C.ink))
      + path("M106,150C92,146 84,154 82,166C92,162 98,168 108,170Z", C.cream, st(3, C.ink)) + path("M192,140C204,134 212,140 216,150C206,148 200,156 191,160Z", C.cream, st(3, C.ink)) + rect(106, 146, 8, 22, C.cream) + rect(184, 138, 8, 20, C.cream)
      + oval(139, 108, 7, 11, C.ink, 'transform="rotate(-8 139 108)"') + oval(165, 108, 7, 11, C.ink, 'transform="rotate(8 165 108)"') + oval(152, 134, 8, 12, C.ink) + oval(152, 139, 5, 5, C.red)
      + circ(126, 124, 5, C.mus) + circ(178, 124, 5, C.mus)
      + ln("M134,226V234", 3, C.cream) + path("M118,284V240C118,232 150,232 150,240V284Z", C.red, st(2.4, C.cream)) + path("M118,240C118,232 150,232 150,240C150,250 146,250 146,258C146,264 140,264 140,256C140,250 134,250 134,260C134,270 127,270 127,260C127,250 118,254 118,240Z", C.cream)
      + rule(14, C.mus, 2)
      + vt(n, 52, 82, 44, 47, C.red, { max: 200, extra: `stroke="${C.cream}" stroke-width="1.2" paint-order="stroke"` })
      + tx(en, 74, 276, 11, C.mus, { font: "en", max: 78, sp: .06 }),

    // 공모전: 필름을 두른 우승컵
    trophy: ({ n, en, uid }) => field(C.green) + rule(14, C.cream, 2) + rule(18, C.cream, 1)
      + path("M20,196C48,164 78,230 118,196C160,160 190,226 220,186V214C190,252 160,190 118,226C78,258 48,196 20,226Z", C.ink)
      + [[30, 197], [46, 193], [62, 199], [78, 207], [94, 206], [110, 199], [126, 190], [142, 184], [158, 187], [174, 195], [190, 199], [206, 194]].map(([x, y]) => rect(x - 3, y, 7, 5, C.cream) + rect(x - 3, y + 21, 7, 5, C.cream)).join("")
      + ln("M56,150C34,130 32,96 52,72M184,150C206,130 208,96 188,72", 3, C.cream)
      + [[50, 78, -30], [40, 94, -62], [38, 112, -84], [42, 130, -108], [52, 146, -130]].map(([x, y, r]) => g(path("M0,0C5,-7 16,-8 22,-1C15,6 5,6 0,0Z", C.mus, st(1.8)) + path("M0,0C-3,-9 -13,-13 -20,-9C-17,-1 -7,4 0,0Z", C.mus, st(1.8)), `translate(${x} ${y}) rotate(${r})`) + g(path("M0,0C5,-7 16,-8 22,-1C15,6 5,6 0,0Z", C.mus, st(1.8)) + path("M0,0C-3,-9 -13,-13 -20,-9C-17,-1 -7,4 0,0Z", C.mus, st(1.8)), `translate(${240 - x} ${y}) scale(-1 1) rotate(${r})`)).join("")
      + ln("M84,92C58,88 62,132 98,138M156,92C182,88 178,132 142,138", 8, C.ink) + ln("M84,92C58,88 62,132 98,138M156,92C182,88 178,132 142,138", 4, C.mus)
      + rect(113, 160, 14, 36, C.mus, 0, st(3)) + path("M82,76H158C160,128 144,162 120,164C96,162 80,128 82,76Z", C.mus, st(3.2)) + path("M92,82H104C102,118 108,142 114,152C98,142 92,116 92,82Z", C.cream)
      + rect(76, 68, 88, 12, C.cream, 5, st(3)) + star(124, 110, 17, C.cream, st(2.2))
      + path("M98,194H142L150,212H90Z", C.mus, st(3)) + rect(80, 210, 80, 19, C.cream, 2, st(3))
      + curved(uid, "M44,70Q120,8 196,70", en, 15, C.cream)
      + ribbon(32, 240, 176, 34, C.cream) + tx(n, 120, 265, 25, C.ink, { max: 164 }),

    // 서울 신상 레이더: 남산타워에서 퍼지는 전파
    tower: ({ n, en }) => field(C.mus) + rect(8, 150, 224, 70, C.cream) + rect(8, 150, 224, 70, "url(#lb-ht-leaf)")
      + [64, 50, 36, 22].map((r, i) => circ(132, 76, r, "none", `stroke="${C.cream}" stroke-width="${3.4 - i * .4}" stroke-dasharray="${i % 2 ? "9 5" : ""}"`)).join("")
      + cloud(52, 128, .95) + cloud(186, 146, .72)
      + ln("M132,26V66", 4) + ln("M132,30V46", 2, C.red) + rect(126, 60, 12, 12, C.cream, 0, st(2.4)) + path("M116,72H148L152,82H112Z", C.cream, st(2.6)) + rect(106, 82, 52, 13, C.cream, 3, st(2.8)) + ln("M114,88.5H150", 3.4, C.green) + path("M112,95H152L143,107H121Z", C.cream, st(2.6)) + path("M124,107H140L143,196H121Z", C.cream, st(2.8)) + ln("M134,112L137,190", 3, C.mus)
      + path("M8,212C42,176 84,170 128,180C170,168 206,186 232,204V292H8Z", C.green, st(2.6)) + path("M8,232C52,204 90,214 122,222C164,202 200,214 232,226V292H8Z", C.green, st(2.6))
      + ln("M20,226c10,-8 20,-13 30,-16M150,206c14,-5 26,-4 38,-1", 2, C.cream)
      + [[178, 226, 13, 26], [192, 218, 15, 34], [208, 228, 13, 24], [150, 232, 14, 20], [165, 224, 11, 28]].map(([x, y, w2, h]) => rect(x, y, w2, h, C.cream, 0, st(1.8)) + rect(x + 3, y + 5, 3, 4, C.mus) + rect(x + 8, y + 5, 3, 4, C.mus) + rect(x + 3, y + 13, 3, 4, C.mus) + rect(x + 8, y + 13, 3, 4, C.mus)).join("")
      + pine(40, 250, 1.7) + pine(70, 250, 1.15) + pine(22, 252, 1.05)
      + g(path("M0,26C-14,6 -19,-2 -19,-13A19,19 0 0 1 19,-13C19,-2 14,6 0,26Z", C.red, st(2.8)) + path("M-10,-14H10C10,-5 5,-2 0,-2C-5,-2 -10,-5 -10,-14Z", C.cream) + ln("M-4,-18c-2,-3 2,-4 0,-7M4,-18c-2,-3 2,-4 0,-7", 1.8, C.cream), "translate(202 98) rotate(8)")
      + rect(8, 252, 224, 40, C.ink) + tx(n, 120, 280, 26, C.cream, { max: 206 })
      + side(en, 22, 74, 10, C.ink, { max: 104, dir: -90 }),

    // 일진일기: 일월오봉도(해와 달, 다섯 봉우리, 소나무, 물결)
    peaks: ({ n, en }) => field(C.cream) + rule(13, C.ink, 2)
      + circ(178, 58, 21, C.red, st(2.6)) + circ(62, 58, 21, C.cream, st(2.6))
      + ln("M14,96c14,-8 22,5 36,-2s18,3 26,0M160,98c14,-8 22,5 36,-2s20,3 30,0", 2.2, C.red)
      + [[52, 172, 34, 62, C.green], [188, 172, 34, 62, C.green], [86, 150, 34, 96, C.mus], [154, 150, 34, 96, C.mus], [120, 124, 40, 126, C.green]].map(([x, y, hw, h, col]) =>
        path(`M${x - hw},${y + h}C${x - hw + 4},${y + h * .4} ${x - 12},${y + 14} ${x},${y - 18}C${x + 12},${y + 14} ${x + hw - 4},${y + h * .4} ${x + hw},${y + h}Z`, col, st(2.8))
        + ln(`M${x - 6},${y + 8}C${x - 12},${y + 26} ${x - 18},${y + h * .5} ${x - 20},${y + h - 14}M${x + 5},${y + 10}C${x + 9},${y + 26} ${x + 13},${y + h * .5} ${x + 14},${y + h - 18}`, 2, C.cream)).join("")
      + ln("M103,196v34M108,192v38M137,196v34M132,192v38", 2.4, C.cream)
      + path("M14,226H226V286H14Z", C.mus, st(2.4))
      + ln("M15,236q9,-7 18,0t18,0t18,0t18,0t18,0t18,0t18,0t18,0t18,0t18,0t18,0t12,-2M15,246q9,-7 18,0t18,0", 2.2, C.cream) + ln("M190,246q9,-7 18,0t17,0", 2.2, C.cream)
      + [[62, 226], [71, 222], [80, 226], [160, 226], [169, 222], [178, 226], [112, 226], [120, 221], [128, 226]].map(([x, y]) => circ(x, y, 4.6, C.cream, st(1.8))).join("")
      + [[34, 1], [206, -1]].map(([x, d]) => ln(`M${x},232C${x + 6 * d},206 ${x - 6 * d},190 ${x + 2 * d},160`, 6, C.ink) + ln(`M${x},232C${x + 6 * d},206 ${x - 6 * d},190 ${x + 2 * d},160`, 3.4, C.mus) + [[-8, 158, 15], [10, 150, 14], [2, 138, 13], [14, 172, 11], [-11, 178, 10]].map(([dx, y, r]) => oval(x + dx * d, y, r, r * .56, C.green, st(2))).join("")).join("")
      + ribbon(38, 248, 164, 32, C.cream) + tx(n, 120, 272, 26, C.ink, { max: 150, sp: .1 })
      + tx(en, 120, 32, 10.5, C.ink, { font: "en", max: 120, sp: .1 }),

    // 단톡 정리함: 다이얼 전화기
    phone: ({ n, en }) => field(C.mus) + rule(14, C.ink, 2)
      + path("M38,40H112A8,8 0 0 1 120,48V74A8,8 0 0 1 112,82H74L58,98V82H38A8,8 0 0 1 30,74V48A8,8 0 0 1 38,40Z", C.red, st(2.8)) + circ(56, 61, 5, C.cream) + circ(75, 61, 5, C.cream) + circ(94, 61, 5, C.cream)
      + path("M138,56H202A8,8 0 0 1 210,64V88A8,8 0 0 1 202,96H192V110L176,96H138A8,8 0 0 1 130,88V64A8,8 0 0 1 138,56Z", C.cream, st(2.8)) + ln("M142,70H198M142,82H180", 3.4)
      + path("M44,226C48,186 74,168 88,160H152C166,168 192,186 196,226C197,236 190,240 180,240H60C50,240 43,236 44,226Z", C.ink) + ln("M58,222C62,196 80,180 92,172", 3, C.cream)
      + rect(86, 144, 14, 22, C.ink, 3) + rect(140, 144, 14, 22, C.ink, 3)
      + path("M36,150C34,122 78,112 120,112C162,112 206,122 204,150C203,164 192,166 180,164C170,162 168,154 166,146C152,138 88,138 74,146C72,154 70,162 60,164C48,166 37,164 36,150Z", C.ink) + ln("M52,136C70,124 100,121 124,121", 3, C.cream)
      + circ(120, 200, 33, C.cream) + circ(120, 200, 33, "none", st(2.4)) + Array.from({ length: 10 }, (_, i) => { const a = (i * 30 - 150) * Math.PI / 180; return circ(120 + 23.5 * Math.cos(a), 200 + 23.5 * Math.sin(a), 5, C.ink); }).join("") + circ(120, 200, 11, C.red, st(2)) + ln("M137,221l7,5", 3.4, C.red)
      + rect(14, 250, 212, 36, C.ink) + tx(n, 120, 277, 27, C.cream, { max: 196 })
      + tx(en, 120, 32, 10.5, C.ink, { font: "en", max: 150, sp: .12 }),

    // 클로드 스킬: 날마다 다른 도구가 나오는 주머니칼
    knife: ({ n, en, uid }) => field(C.mus) + rect(8, 8, 224, 284, "url(#lb-grid)", 3)
      + curved(uid, "M36,98Q120,-14 204,98", en, 15, C.ink)
      + g(g(path("M-7,0L-9,-70C-9,-92 4,-104 13,-110C14,-80 10,-40 7,0Z", C.cream, st(2.8)) + ln("M-2,-66C-1,-80 4,-88 8,-94", 2, C.mus), "translate(76 192) rotate(-45)")
      + g(rect(-5, -78, 10, 78, C.cream, 1, st(2.8)) + path("M-7,-78H7L4,-92H-4Z", C.cream, st(2.8)) + ln("M0,-70V-20", 2, C.mus), "translate(92 186) rotate(-26)")
      + g(ln("M0,0V-30", 5) + ln("M0,-30c11,-3 11,-12 0,-12s-11,-11 0,-13s11,-11 0,-13s-10,-10 0,-13s7,-7 3,-13", 4.4) + ln("M0,-30c11,-3 11,-12 0,-12s-11,-11 0,-13s11,-11 0,-13s-10,-10 0,-13s7,-7 3,-13", 1.4, C.cream), "translate(118 184) rotate(-3)")
      + g(rect(-4.5, -58, 9, 58, C.cream, 1, st(2.8)) + circ(0, -74, 17, C.mus, st(2.8)) + circ(0, -74, 11, C.cream, st(2.4)) + ln("M-5,-79c2,-3 5,-3 7,-3", 2, C.cream), "translate(144 186) rotate(24)")
      + g(path("M-6,0V-52L-12,-66H12L6,-52V0Z", C.cream, st(2.8)) + path("M-12,-66C-14,-84 -4,-94 4,-98L4,-84L12,-78V-66Z", C.cream, st(2.8)), "translate(164 194) rotate(47)")
      + g(rect(-78, -23, 156, 46, C.red, 23, st(3.4)) + ln("M-60,-13H50", 3, C.mus) + circ(-58, 6, 5, C.cream, st(2.2)) + circ(58, 6, 5, C.cream, st(2.2)) + spark(0, 2, 15, C.cream), "translate(120 206) rotate(-5)"), "translate(12 17) scale(.9)")
      + rule(12, C.ink, 2) + tx(n, 120, 273, 34, C.ink, { max: 200 }),

    // 그림이 없는 새 방: 성냥 한 개비와 이모지
    match: ({ n, en, emoji, col }) => field(col || C.cream) + rule(14, C.ink, 2) + burst(120, 128, 78, 56, 20, C.mus) + circ(120, 128, 46, C.cream, st(2.6))
      + rect(116, 170, 8, 76, C.cream, 0, st(2.4))
      + `<text x="120" y="146" font-size="50" text-anchor="middle">${esc(emoji || "")}</text>`
      + rect(14, 244, 212, 42, C.ink) + tx(n, 120, 274, 27, C.cream, { max: 194 })
      + tx(en || "", 120, 34, 10.5, C.ink, { font: "en", max: 150, sp: .1 })
  };

  // 카드 그림의 두 사람
  function cardMan() {
    return path("M58,172V150C60,128 86,118 104,114H136C152,117 170,121 180,131Z", C.green, st(2.8)) + path("M104,112L120,140L136,112L130,108H110Z", C.cream, st(2.4)) + ln("M106,128L96,156M134,128L138,142", 2, C.cream)
      + path("M93,66C92,98 104,120 120,120C136,120 148,98 147,66Z", C.cream, st(2.6)) + path("M93,66H99C98,80 97,88 97,94C94,86 92,76 93,66Z", C.ink) + path("M147,66H141C142,80 143,88 143,94C146,86 148,76 147,66Z", C.ink)
      + ln("M103,79c4,-3 8,-3 11,-1M126,78c4,-2 8,-2 11,1", 2.4) + ln("M104,88c3,3 7,3 10,0M126,88c3,3 7,3 10,0", 2.4) + ln("M121,90l-3,9h4", 1.6) + path("M114,107c3,-2 5,-1 6,0c1,-1 3,-2 6,0c-3,4 -9,4 -12,0Z", C.red)
      + path("M100,60C101,42 102,34 105,28H135C138,34 139,42 140,60Z", C.ink) + ln("M104,54H136", 3, C.red) + ln("M110,33V50M118,32V50M126,32V50M132,34V50", 1, C.cream)
      + oval(120, 62, 58, 8.5, C.ink) + ln("M72,60C90,55 150,55 168,60", 1.2, C.cream)
      + [[80, 74], [82, 84], [86, 94], [91, 103], [160, 74], [158, 84], [154, 94], [149, 103]].map(([x, y], i) => circ(x, y, 2.8, i % 2 ? C.mus : C.red)).join("");
  }
  function cardLady() {
    return path("M58,172V150C60,128 86,118 104,114H136C152,117 170,121 180,131Z", C.red, st(2.8)) + path("M102,112L120,140L138,112L132,108H108Z", C.cream, st(2.4)) + path("M117,136L110,154L120,151L125,141Z", C.green, st(2))
      + path("M84,72C80,30 160,30 156,72C158,92 152,104 147,110L93,110C88,104 82,92 84,72Z", C.ink)
      + path("M93,70C94,100 104,120 120,120C136,120 146,100 147,70C138,66 126,58 120,46C114,58 102,66 93,70Z", C.cream, st(2.2))
      + ln("M103,80c4,-3 8,-3 11,-1M126,79c4,-2 8,-2 11,1", 2) + ln("M103,88c3,4 8,4 11,0M126,88c3,4 8,4 11,0M102,87l-4,-2M138,87l4,-2", 2.4) + ln("M121,90l-3,9h4", 1.6) + path("M114,107c3,-2 5,-1 6,0c1,-1 3,-2 6,0c-3,4 -9,4 -12,0Z", C.red)
      + circ(103, 99, 6, C.red) + circ(137, 99, 6, C.red)
      + ln("M88,100c-10,10 6,16 -4,26s4,14 -4,22", 9) + ln("M85,108l6,4M82,118l8,2M82,130l7,2", 1.6, C.cream) + path("M74,146l14,4l-4,18l-14,-4Z", C.red, st(2))
      + [0, 72, 144, 216, 288].map(a => g(oval(0, -9, 6.4, 8.4, C.red, st(1.8)), `translate(152 54) rotate(${a})`)).join("") + circ(152, 54, 5, C.cream, st(1.6)) + path("M166,62c10,-2 14,6 14,10c-8,2 -14,-2 -14,-10Z", C.green, st(1.8));
  }

  // ── 직원 얼굴 ── 100×100 상반신. 라벨과 같은 잉크, 같은 볼터치.
  const F = {
    body: (col, x = "") => path("M8,106C9,86 28,79 41,76H59C72,79 91,86 92,106Z", col, st(2.8)) + x,
    neck: sk => path("M42,62V77C45,83 55,83 58,77V62Z", sk, st(2.4)),
    head: sk => path("M29,34H71V52C71,67 61,74 50,74C39,74 29,67 29,52Z", sk, st(2.6)),
    cheek: (col = C.red) => circ(35.5, 59, 5, col) + circ(64.5, 59, 5, col),
    dot: () => circ(41.5, 50, 2.7, C.ink) + circ(58.5, 50, 2.7, C.ink),
    happy: () => ln("M37,51c2,-5 7,-5 9,0M54,51c2,-5 7,-5 9,0", 2.6),
    shut: () => ln("M37,49c2,4 7,4 9,0M54,49c2,4 7,4 9,0", 2.6),
    lash: () => ln("M37,49c2,4 7,4 9,0M54,49c2,4 7,4 9,0M36.6,49l-2.6,-1.6M63.4,49l2.6,-1.6", 2.4),
    wink: () => circ(41.5, 50, 2.7, C.ink) + ln("M54,51c2,-5 7,-5 9,0", 2.6),
    brow: () => ln("M37,43h8M55,43h8", 2.2),
    smile: () => ln("M44,63c3,4 9,4 12,0", 2.6),
    open: () => path("M43,61.5H57C57,70 43,70 43,61.5Z", C.red, st(2.2)),
    lips: () => path("M43.5,64C46,60.6 48.4,60.8 50,62.4C51.6,60.8 54,60.6 56.5,64C53,68.6 47,68.6 43.5,64Z", C.red),
    // 한복 깃과 동정, 가운데 가르마를 탄 얼굴
    collar: col => poly([[41, 75], [34, 78.5], [45, 95], [52, 88]], col, st(2)) + poly([[43.6, 74], [40.6, 75.4], [49, 88.6], [51.6, 85]], C.cream, st(1.6)) + poly([[59, 75], [66, 78.5], [49, 101], [41, 97]], col, st(2)) + poly([[56.4, 74], [59.6, 75.6], [45, 95.4], [41.8, 92.6]], C.cream, st(1.6)),
    part: sk => path("M29,46C29,64 39,74 50,74C61,74 71,64 71,46C63,43 55,37 50,27C45,37 37,43 29,46Z", sk, st(2.4)) + ln("M50,27V18", 1.6, sk)
  };
  const LOOK = {
    food: () => rect(0, 0, 100, 100, C.mus) + F.body(C.cream, ln("M50,88V100", 2) + circ(44, 94, 1.6, C.ink)) + F.neck(C.cream)
      + path("M27,58V34H73V58L69,54V38H31V54Z", C.ink, st(2.4)) + F.head(C.cream) + path("M28,42V32H72V42C64,38 36,38 28,42Z", C.ink)
      + path("M31,30C15,28 15,9 32,10C37,-1 63,-1 68,10C85,9 85,28 69,30Z", C.cream, st(2.6)) + rect(29, 26, 42, 10, C.cream, 2, st(2.6)) + ln("M42,24V15M50,24V12M58,24V15", 1.8, C.mus)
      + F.cheek() + F.happy() + F.open() + path("M38,77L50,90L62,77L57,74H43Z", C.red, st(2.4)) + path("M50,86l-6,10l6,-2l6,2Z", C.red, st(2)),
    tistory: () => rect(0, 0, 100, 100, C.green) + path("M22,92V40C22,20 34,11 50,11C66,11 78,20 78,40V92Z", C.ink, st(2.6)) + F.body(C.mus, ln("M20,96l4,-6M30,96l4,-8M70,96l-4,-8M80,96l-4,-6", 1.8, C.red)) + F.neck(C.cream) + path("M39,77C43,86 57,86 61,77L58,73C54,79 46,79 42,73Z", C.mus, st(2.4)) + F.head(C.cream)
      + path("M27,46C27,28 36,20 52,20C66,20 73,30 73,46C63,43 55,36 51,30C46,38 38,44 27,46Z", C.ink, st(2.4)) + F.cheek() + F.dot()
      + circ(41, 50, 8, "none", st(2.6)) + circ(59, 50, 8, "none", st(2.6)) + ln("M49,49c1,-1 1,-1 2,0", 2.6) + F.smile()
      + g(rect(-3, -16, 6, 26, C.mus, 0, st(2)) + path("M-3,-16L0,-23L3,-16Z", C.cream, st(2)), "translate(76 38) rotate(28)"),
    suno: () => rect(0, 0, 100, 100, C.mus) + F.body(C.green, ln("M44,84V96M56,84V96", 2.4, C.cream)) + F.neck(C.cream) + path("M35,79C39,92 61,92 65,79L59,74C55,81 45,81 41,74Z", C.green, st(2.6)) + F.head(C.cream)
      + path("M26,54C20,28 32,13 51,13C70,13 80,28 74,54H70V42C60,43 50,39 44,31C41,38 36,42 30,43V54Z", C.ink, st(2.6)) + F.cheek() + F.shut() + F.smile()
      + ln("M23,48C19,2 81,2 77,48", 6.6, C.ink) + ln("M23,48C19,2 81,2 77,48", 2.6, C.red) + rect(15, 41, 14, 23, C.red, 6, st(2.6)) + rect(71, 41, 14, 23, C.red, 6, st(2.6)) + note(88, 26, .5, C.ink),
    enter: () => rect(0, 0, 100, 100, C.mus) + burst(50, 46, 48, 38, 16, C.cream) + F.body(C.green, path("M40,77L50,100L60,77L56,74H44Z", C.cream, st(2.4)) + path("M41,77L33,84L42,98M59,77L67,84L58,98", C.ink, "") + star(74, 90, 6, C.mus)) + F.neck(C.cream) + path("M50,83L39,77V90ZM50,83L61,77V90Z", C.red, st(2.2)) + circ(50, 83.5, 3, C.red, st(2)) + F.head(C.cream)
      + path("M27,50C21,22 36,9 56,9C76,10 81,26 73,50L70,46C72,36 67,28 60,25C52,33 40,34 32,34C29,40 30,45 30,50Z", C.ink, st(2.4)) + ln("M40,22C48,17 58,16 64,20", 2, C.cream)
      + path("M31,45H48V50C48,60 33,60 32,50ZM52,45H69L68,50C67,60 52,60 52,50Z", C.ink) + ln("M47,47h6", 3) + ln("M35,49l4,-1M56,49l4,-1", 2, C.cream) + ln("M44,65c4,3 9,2 12,-2", 2.6),
    influencer: () => rect(0, 0, 100, 100, C.mus) + path("M25,58C20,28 32,11 50,11C68,11 80,28 75,58C75,66 70,71 66,71H34C30,71 25,66 25,58Z", C.ink) + F.body(C.green) + F.neck(C.cream) + F.collar(C.red)
      + path("M62,66C73,68 79,76 79,86V106H67V90C67,82 64,78 58,75Z", C.ink) + ln("M68,86l5,4.4l5,-4.4M68,94l5,4.4l5,-4.4M66,77l6,3.4l4,-5", 1.7, C.cream) + F.part(C.cream) + ln("M45,20C35,24 29,33 27,46M55,20C65,24 71,33 73,46", 3, C.red) + oval(50, 19, 7, 5, C.mus, st(1.9)) + circ(50, 19, 2.3, C.red)
      + F.cheek() + F.happy() + F.open(),
    band: () => rect(0, 0, 100, 100, C.green) + F.body(C.mus, ln("M50,84V100", 2.4) + ln("M20,84L70,104", 6, C.red)) + F.neck(C.cream) + path("M39,76L30,86L46,92L50,82L54,92L70,86L61,76Z", C.mus, st(2.4)) + path("M24,70C18,50 20,24 34,14C48,5 70,8 77,24C83,40 81,56 77,70L68,62V40H32V62Z", C.ink, st(2.6)) + F.head(C.cream)
      + path("M27,52C24,34 30,19 48,17C66,16 77,28 73,52C70,46 68,42 66,37C62,42 56,44 50,43C54,40 56,37 57,33C48,42 36,42 31,41C29,44 28,48 27,52Z", C.ink, st(2.4)) + ln("M34,27C39,21 46,19 53,20", 2, C.green) + F.cheek() + F.wink() + F.open() + path("M76,58l5,-2l-1.4,5l4,-.6l-8,10l1.6,-6l-4,.6Z", C.mus, st(1.6)),
    romance: () => rect(0, 0, 100, 100, C.mus) + F.body(C.green, path("M40,76L50,96L60,76L55,73H45Z", C.cream, st(2.4)) + path("M48,94L40,106H49L55,97Z", C.red, st(2))) + F.neck(C.cream) + F.head(C.cream) + path("M28,34H36C35,44 33,52 32,60C29,54 28,44 28,34ZM72,34H64C65,44 67,52 68,60C71,54 72,44 72,34Z", C.ink)
      + F.cheek() + F.lash() + F.lips() + [[22, 42], [23, 51], [26, 60], [31, 68], [78, 42], [77, 51], [74, 60], [69, 68]].map(([x, y], i) => circ(x, y, 2.7, i % 2 ? C.mus : C.red)).join("")
      + path("M34,30C35,16 36,9 38,5H62C64,9 65,16 66,30Z", C.ink) + rect(35, 23, 30, 4, C.red) + oval(50, 31, 44, 6.6, C.ink) + ln("M12,30C28,26 72,26 88,30", 1.4, C.cream) + [0, 72, 144, 216, 288].map(a => g(oval(0, -5, 3.6, 4.8, C.red, st(1.4)), `translate(71 23) rotate(${a})`)).join("") + circ(71, 23, 2.8, C.cream),
    shorts: () => rect(0, 0, 100, 100, C.mus) + circ(50, 44, 42, C.ink) + path("M16,106V42C16,18 32,7 50,7C68,7 84,18 84,42V106Z", C.ink) + F.body(C.cream) + path("M42,62V77C45,83 55,83 58,77V62Z", C.cream, st(2.4)) + F.collar(C.cream) + path("M29,34H71V52C71,67 61,74 50,74C39,74 29,67 29,52Z", C.cream, st(2.4))
      + path("M16,106V44C18,24 30,16 50,16C70,16 82,24 84,44V106H72C70,86 72,64 70,46C66,38 60,30 54,24C52,44 44,66 38,72C32,82 32,92 32,106Z", C.ink) + circ(61, 50, 5.4, C.cream, st(2.4)) + circ(61, 50, 2, C.ink) + ln("M56,59c3,2 7,2 10,0", 1.6, C.mus) + ln("M51,67l3,-2l3,2l3,-2l3,2", 2) + ln("M24,40C27,30 33,25 40,23", 2, C.mus),
    contest: () => rect(0, 0, 100, 100, C.green) + F.body(C.cream, ln("M50,90V100", 2)) + F.neck(C.cream) + path("M36,75C40,84 60,84 64,75L66,84C60,92 40,92 34,84Z", C.mus, st(2.4)) + path("M58,86L70,104H60L53,88Z", C.mus, st(2.4)) + path("M26,60V34H74V60C74,64 70,64 69,60V40H31V60C30,64 26,64 26,60Z", C.ink, st(2.4)) + F.head(C.cream) + path("M28,43V32H72V43C66,41 62,38 60,35C52,41 38,42 28,43Z", C.ink)
      + path("M20,32C16,16 36,5 58,7C80,9 88,22 78,33C64,25 42,26 27,37C23,38 21,36 20,32Z", C.red, st(2.6)) + ln("M56,7l3,-6", 3.4) + ln("M32,24C38,18 46,15 54,15", 2.2, C.ink) + F.cheek() + F.dot() + F.brow() + F.smile(),
    radar: () => rect(0, 0, 100, 100, C.cream) + F.body(C.green, ln("M50,84V100", 2.6, C.cream) + path("M39,77L34,88L47,86L50,82L53,86L66,88L61,77Z", C.green, st(2.4))) + F.neck(C.cream) + path("M72,46C82,48 88,56 86,68C80,68 74,64 70,58Z", C.ink, st(2.4)) + path("M27,58V36H73V58L69,54V40H31V54Z", C.ink, st(2.2)) + F.head(C.cream)
      + path("M28,38C28,18 37,9 50,9C63,9 72,18 72,38Z", C.red, st(2.6)) + path("M27,37H78C88,37 90,46 82,46C64,42 42,42 27,46Z", C.red, st(2.6)) + ln("M50,9V20", 2, C.ink) + path("M50,34C44,28 42,25 42,22A8,8 0 0 1 58,22C58,25 56,28 50,34Z", C.cream, st(2)) + circ(50, 22, 2.8, C.green)
      + F.cheek() + F.dot() + F.open() + circ(33, 65, 1, C.ink) + circ(67, 65, 1, C.ink),
    iljin: () => rect(0, 0, 100, 100, C.green) + rect(14, 62, 72, 6.4, C.mus, 3, st(2.2)) + circ(84, 65, 6, C.red, st(2.2)) + path("M25,58C20,28 32,11 50,11C68,11 80,28 75,58C76,70 70,76 62,76H38C30,76 24,70 25,58Z", C.ink, st(2.4)) + F.body(C.cream) + F.neck(C.cream) + F.collar(C.red) + F.part(C.cream)
      + F.cheek() + F.lash() + F.smile() + path("M74,10A12,12 0 1 0 85,27A10,10 0 1 1 74,10Z", C.mus, st(2.2)) + spark(17, 22, 6, C.red),
    talk: () => rect(0, 0, 100, 100, C.mus) + F.body(C.green, path("M39,76L32,87L48,92L50,84L52,92L68,87L61,76L57,73H43Z", C.cream, st(2.4))) + F.neck(C.cream) + path("M26,56V34H74V56L69,52V40H31V52Z", C.ink, st(2.2)) + F.head(C.cream) + path("M27,46C22,24 34,12 52,12C70,12 78,24 73,46C71,38 67,34 62,32C52,37 40,36 33,33C29,37 28,42 27,46Z", C.ink, st(2.6))
      + F.cheek() + F.dot() + F.open() + ln("M25,46C22,6 78,6 75,46", 5.6, C.ink) + rect(18, 42, 12, 20, C.red, 5, st(2.6)) + ln("M24,62C24,74 32,76 38,72", 3, C.ink) + rect(35, 67.5, 9, 6.4, C.ink, 3.2),
    tools: () => rect(0, 0, 100, 100, C.green) + F.body(C.cream, path("M30,106V80L36,77V92H64V77L70,80V106Z", C.mus, st(2.4)) + circ(36, 92, 2.4, C.mus, st(1.4)) + circ(64, 92, 2.4, C.mus, st(1.4))) + F.neck(C.cream) + circ(29, 16, 10, C.ink) + circ(71, 16, 10, C.ink) + path("M26,56V34H74V56L69,52V40H31V52Z", C.ink) + F.head(C.cream)
      + path("M27,46C22,24 34,12 50,12C66,12 78,24 73,46C67,44 63,40 60,36C52,42 38,42 27,46Z", C.ink, st(2.4)) + rect(25, 24, 50, 7, C.red, 2, st(2)) + circ(39, 27.5, 9.6, C.mus, st(2.4)) + circ(39, 27.5, 5.8, C.cream, st(2)) + circ(61, 27.5, 9.6, C.mus, st(2.4)) + circ(61, 27.5, 5.8, C.cream, st(2)) + ln("M36,26c1,-2 2,-2 3,-2M58,26c1,-2 2,-2 3,-2", 1.8, C.cream)
      + F.cheek() + F.happy() + F.smile() + ln("M66,66l5,-2", 2, C.green)
  };
  // 그림이 없는 새 직원: 방 id로 머리·옷 색을 정한다
  const HAIRS = [C.red, C.green, C.ink, C.mus], CLO = [C.cream, C.cream, C.cream, C.mus, C.cream];
  const newLook = (id, bgs) => {
    const h = hash(id), hc = HAIRS[h % 4], bg = bgs[(h >> 3) % bgs.length], cl = CLO[(h >> 6) % 5], long = (h >> 9) % 2;
    return rect(0, 0, 100, 100, bg) + (long ? path("M20,96V42C20,20 34,10 50,10C66,10 80,20 80,42V96Z", hc, st(2.6)) : "") + F.body(cl) + F.neck(C.cream) + F.head(C.cream)
      + path("M26,54C20,28 32,13 51,13C70,13 80,28 74,54H70V42C60,43 50,39 44,31C41,38 36,42 30,43V54Z", hc, st(2.6)) + F.cheek() + [F.dot, F.happy, F.shut][(h >> 11) % 3]() + [F.smile, F.open][(h >> 13) % 2]();
  };
  const face = p => `<svg class="lb-face" viewBox="0 0 100 100" aria-hidden="true">${(LOOK[p.id] || (() => newLook(p.id, groundOf(p))))()}</svg>`;

  // 방 id마다 어떤 그림을 붙일지. data.json 프로젝트의 label { art, en }로 바꿀 수 있다.
  const ROOM = {
    food: { art: "bapsang", en: "BAPSANG CHEATKEY" }, tistory: { art: "noteHouse", en: "" }, suno: { art: "record", en: "MILLE PLAYLIST" },
    enter: { art: "stage", en: "ENTERTAINMENT" }, influencer: { art: "hanbok", en: "CARAMEL DAILY" }, band: { art: "guitar", en: "ANIME BAND" },
    romance: { art: "card", en: "ROMANCE" }, shorts: { art: "ghost", en: "NIGHT SHORTS" }, contest: { art: "trophy", en: "GRAND PRIX" },
    radar: { art: "tower", en: "SEOUL RADAR" }, iljin: { art: "peaks", en: "DAILY FORTUNE" }, talk: { art: "phone", en: "TALK ARCHIVE" }, tools: { art: "knife", en: "TOOLS FOR EVERY JOB" }
  };
  // 새 방의 바탕색: 층 갈래에서 고른다
  const GROUND = { SNS: [C.mus, C.mus, C.mus, C.cream], 영상: [C.mus, C.cream, C.green], 코드: [C.cream, C.cream, C.cream] };
  const groundOf = p => p.group === "코드" ? GROUND.코드 : GROUND[p.floor] || GROUND.SNS;
  const pick = (list, id) => list[hash(id) % list.length];
  let seq = 0;
  const hash = s => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };

  function label(p, emoji) {
    const set = { ...(ROOM[p.id] || {}), ...(p.label || {}) };
    const n = String(p.name || p.id), art = ART[set.art] || ART.match;
    const inner = art({ n, w: n.split(/\s+/), en: set.en || "", emoji, uid: "lb" + (++seq), col: pick(groundOf(p), p.id) });
    return `<svg class="lb-art" viewBox="0 0 240 300" aria-hidden="true"><svg x="8" y="8" width="224" height="284" viewBox="8 8 224 284">${inner}</svg></svg>`;
  }

  // 이모지와 로고를 밝기에 따라 우리 잉크로 바꾸는 필터. index.html의 .emo와 .ico가 쓴다.
  const toInk = (id, cols, type) => `<filter id="${id}" color-interpolation-filters="sRGB"><feColorMatrix values=".3 .59 .11 0 0 .3 .59 .11 0 0 .3 .59 .11 0 0 0 0 0 1 0"/><feComponentTransfer>${["R", "G", "B"].map((ch, i) => `<feFunc${ch} type="${type}" tableValues="${cols.map(c => (parseInt(c.slice(1 + i * 2, 3 + i * 2), 16) / 255).toFixed(3)).join(" ")}"/>`).join("")}</feComponentTransfer></filter>`;

  // 무늬(망점·모눈). 페이지에 한 번만 넣는다.
  const defs = `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <pattern id="lb-ht-ink" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="2.5" cy="2.5" r=".7" fill="${C.ink}"/></pattern>
    <pattern id="lb-ht-paper" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="2.5" cy="2.5" r=".7" fill="${C.cream}"/></pattern>
    <pattern id="lb-ht-leaf" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="2.5" cy="2.5" r=".8" fill="${C.green}"/></pattern>
    <pattern id="lb-grid" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M0,0H8M0,0V8" stroke="${C.cream}" stroke-width=".6"/></pattern>
    ${toInk("lb-emo", [C.ink, C.green, C.mus, C.cream], "discrete")}
    ${toInk("lb-mono", [C.ink, C.cream], "table")}
  </defs></svg>`;

  const flameSvg = `<svg class="fl" viewBox="-24 -48 48 70" aria-hidden="true">${flame(0, 0, 1)}</svg>`;

  window.MJ_LABELS = { label, face, flame: flameSvg, defs };
})();
