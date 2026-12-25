// 배움 — 기록을 보고 이 사람에게 맞는 쪽으로 예측을 조금씩 옮긴다. 그리고 그 예측이 우연보다
// 나은지를 숨김없이 잰다.
//
// 예전에는 해석법 열한 개를 기록과 견줘 가장 잘 맞는 것으로 갈아탔다. 그런데 아무 뜻도 없는
// 점수를 넣고 400번 돌려 보니, 기록 23개쯤에서 66%가 갈아탔고 그때마다 "61%나 맞는다"고
// 나왔다. 열한 개 가운데 가장 나은 것을 고르면 우연도 그럴듯해 보인다. 게다가 그 비율은 다섯
// 단계에서 한 칸 차이까지 맞다고 쳐서, 아무렇게나 찍어도 절반은 맞는다.
//
// 그래서 셋을 바꿨다.
//   1. 갈아타지 않고 기운다. 기록이 없으면 종합 그대로고, 쌓일수록 기록이 가리키는 쪽으로 간다.
//   2. 어떤 날의 예측이 맞았는지 볼 때는 그날의 기록을 빼고 배운 값으로 본다. 답을 보고 맞힌 것을
//      맞았다고 세지 않는다.
//   3. '찍으면 이만큼은 맞는다'를 늘 나란히 놓고, 점수를 뒤섞은 가짜 기록 육백 벌과 견줘 우연으로도
//      이만큼 나올 수 있는지 센다.
//
// 성과와 마음이 갈리는 쪽도 같은 식으로 배운다. 둘을 따로 답한 날에는 '성과에서 마음을 뺀 것'을 점수
// 삼아, 종합 자리에 갈림(pan.js)을 놓고 시작한다.
//
// 식은 가우스 과정 회귀다. 점수 = 종합의 예측 + 학파마다의 기울기 + 글자마다의 버릇 + 그 시기의
// 기복 + 요일 + 설명 못 하는 나머지. 뒤의 셋은 사주와 상관없이 하루를 흔드는 것이라 따로 떼어
// 놓아야 그것을 일진 탓으로 돌리지 않는다.

(() => {
const M = typeof window !== "undefined" ? window.Manse : require("./manse.js");
const P = typeof window !== "undefined" ? window.Pan : require("./pan.js");

const 배우는학파 = ["순환", "억부", "합충", "격국", "조후", "중화", "궁통", "병약", "고정", "십신", "운성", "신살", "택일"];
const 믿음 = .25;          // 바탕(종합이나 갈림)을 처음에 얼마나 믿는가. 점수 흔들림의 4분의 1만 일진이 정한다고 본다
// 기록이 종합과 다른 말을 할 때 얼마나 따라갈지. 네 가지를 다 풀어 그럴듯한 만큼 섞는다. 기록이
// 적으면 어느 것이 그럴듯한지 가릴 수 없으므로 '아직 안 따라간다'에 처음 무게를 더 둔다.
// 무작위 기록으로 여러 값을 견줘 골랐다. 이 값은 기록 23개일 때 우연에 덜 휘둘리고, 60개가 되면
// 더 날랜 값과 거의 똑같이 진짜 신호를 따라간다.
const 세기들 = [[0, .5], [.1, .3], [.4, .13], [1.5, .07]];
const 분산 = { 바탕: .02, 학파: .01, 간행: .02, 지행: .02, 간: .008, 지: .008 };
const 시기 = .06, 시기폭 = 25, 요일 = .02, 주말 = .02, 나머지 = .75;
const 불확실 = { 정확: 1, 며칠: 1.7, 무렵: 2.6 };

const 날수 = (y, m, d) => M.toJDN(y, m, d);
const 읽기 = (날짜) => 날짜.split("-").map(Number);

// 대칭 양정치 행렬의 역행렬과 로그행렬식(촐레스키)
function 역행렬(A) {
  const n = A.length, L = Array.from({ length: n }, () => new Float64Array(n));
  let 로그 = 0;
  for (let i = 0; i < n; i++) for (let j = 0; j <= i; j++) {
    let s = A[i][j];
    for (let k = 0; k < j; k++) s -= L[i][k] * L[j][k];
    if (i === j) { L[i][i] = Math.sqrt(Math.max(s, 1e-9)); 로그 += 2 * Math.log(L[i][i]); } else L[i][j] = s / L[j][j];
  }
  const Li = Array.from({ length: n }, () => new Float64Array(n));
  for (let c = 0; c < n; c++) for (let i = c; i < n; i++) {
    let s = i === c ? 1 : 0;
    for (let k = c; k < i; k++) s -= L[i][k] * Li[k][c];
    Li[i][c] = s / L[i][i];
  }
  const C = Array.from({ length: n }, () => new Float64Array(n));
  for (let i = 0; i < n; i++) for (let j = 0; j <= i; j++) {
    let s = 0;
    for (let k = i; k < n; k++) s += Li[k][i] * Li[k][j];
    C[i][j] = C[j][i] = s;
  }
  return { C, 로그 };
}

// 하루의 특징. 일진 말고 다른 것은 들어가지 않는다. 무엇은 배우는 것의 바탕이 되는 값의 이름이다.
const 특징 = (s, 무엇) => ({ 바탕: s.z[무엇], z: 배우는학파.map((k) => s.z[k]), gan: s.gan, ji: s.ji, go: P.간행[s.gan], jo: P.지행[s.ji] });
function 닮음(a, b) {
  let t = 분산.바탕 * a.바탕 * b.바탕;
  for (let i = 0; i < a.z.length; i++) t += 분산.학파 * a.z[i] * b.z[i];
  if (a.go === b.go) t += 분산.간행;
  if (a.jo === b.jo) t += 분산.지행;
  if (a.gan === b.gan) t += 분산.간;
  if (a.ji === b.ji) t += 분산.지;
  return t;
}

// 기록을 받아 배운 모델을 돌려준다.
//   기록들: [{ 날짜:"YYYY-MM-DD", 점수, 확실성, 소급 }]
//   무엇: 하루 점수를 배우면 "종합", 성과와 마음이 갈리는 쪽을 배우면 "갈림"
function 배우기(c, 기록들, 무엇 = "종합") {
  const R = 기록들.filter((r) => Number.isFinite(r.점수)).map((r) => {
    const [y, m, d] = 읽기(r.날짜);
    return { r, y, m, d, jdn: 날수(y, m, d), f: 특징(P.하루(c, y, m, d), 무엇), 점: r.점수 };
  });
  const n = R.length;
  const { 평균, 퍼짐 } = n ? P.통계(R.map((x) => x.점)) : { 평균: 50, 퍼짐: 20 };
  const 폭 = Math.max(퍼짐, 8), v = R.map((x) => (x.점 - 평균) / 폭);
  const Kf = R.map((a) => R.map((b) => 닮음(a.f, b.f)));
  const 주 = (j) => (j + 1) % 7, 쉬는 = (j) => (주(j) === 0 || 주(j) === 6);   // 율리우스일로 요일을 얻는다. 0이 일요일
  const 바깥 = (a, b) => 1 + 시기 * Math.exp(-(((a.jdn - b.jdn) / 시기폭) ** 2) / 2) + (주(a.jdn) === 주(b.jdn) ? 요일 : 0) + (쉬는(a.jdn) === 쉬는(b.jdn) ? 주말 : 0);

  const 풀이들 = n ? 세기들.map(([세, 처음]) => {
    const A = R.map((a, i) => R.map((b, j) => 세 * Kf[i][j] + 바깥(a, b) + (i === j ? 나머지 * (불확실[a.r.확실성] ?? 1) * (a.r.소급 ? 1.2 : 1) : 0)));
    const { C, 로그 } = 역행렬(A);
    return { 세, C, 로그: 로그 - 2 * Math.log(처음) };
  }) : [];

  // 점수 벡터 하나를 풀어 '그날을 빼고 본 예측'과, 앞날을 예측할 때 쓸 계수를 얻는다. 가짜 기록과
  // 견줄 때 천 번 부르므로 역행렬은 한 번만 구해 두고 돌려 쓴다.
  const 풀기 = (v, 계수도) => {
    const 뺀 = new Float64Array(n), 계수 = 계수도 ? new Float64Array(n) : null;
    const 각 = 풀이들.map(({ 세, C, 로그 }) => {
      const e = v.map((x, i) => x - 믿음 * R[i].f.바탕), a = new Float64Array(n);
      let 맞 = 0;
      for (let i = 0; i < n; i++) { let s = 0; const Ci = C[i]; for (let j = 0; j < n; j++) s += Ci[j] * e[j]; a[i] = s; 맞 += s * e[i]; }
      return { 세, C, a, 그럴듯: -.5 * 맞 - .5 * 로그 };
    });
    const 큰 = Math.max(...각.map((x) => x.그럴듯)), w = 각.map((x) => Math.exp(x.그럴듯 - 큰)), W = w.reduce((p, q) => p + q, 0);
    각.forEach(({ 세, C, a }, k) => {
      const u = w[k] / W;
      if (계수도) for (let i = 0; i < n; i++) 계수[i] += u * 세 * a[i];
      if (!세 || u < 1e-4) return;
      for (let i = 0; i < n; i++) {
        const 비 = a[i] / C[i][i], Ci = C[i], Ki = Kf[i];
        let s = 0;
        for (let j = 0; j < n; j++) if (j !== i) s += Ki[j] * (a[j] - Ci[j] * 비);
        뺀[i] += u * 세 * s;
      }
    });
    for (let i = 0; i < n; i++) 뺀[i] += 믿음 * R[i].f.바탕;
    return { 뺀, 계수, 섞음: w.map((x) => x / W) };
  };
  const 답 = n ? 풀기(v, true) : { 뺀: [], 계수: [], 섞음: 세기들.map(([, w]) => w) };

  // 앞날의 예측. 배운 값을 그해 365일 안에서 줄을 세워 점수와 순위로 바꾼다.
  const 배운값 = (f) => { let s = 0; for (let i = 0; i < n; i++) if (답.계수[i]) s += 답.계수[i] * 닮음(R[i].f, f); return s; };
  const 해들 = new Map();
  function 해(y) {
    if (해들.has(y)) return 해들.get(y);
    const h = P.한해(c, y), 값 = new Map(), 모두 = [];
    for (const s of h.성분) { const 몫 = 배운값(특징(s, 무엇)), t = 믿음 * s.z[무엇] + 몫; 값.set(s.md, { t, 몫 }); 모두.push(t); }
    const st = P.통계(모두), 몫평균 = P.통계([...값.values()].map((x) => x.몫)).평균;
    const o = { 값, 평균: st.평균, 퍼짐: st.퍼짐 || 1, 몫평균, 정렬: [...모두].sort((a, b) => a - b) };
    해들.set(y, o);
    return o;
  }
  const 자리 = new Map(R.map((x, i) => [x.r.날짜, i]));
  const 키 = (y, m, d) => `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

  // 어느 날의 예측. 이미 기록한 날은 그날 기록을 빼고 배운 값으로 답한다.
  function 예측(y, m, d, 시각) {
    const o = 해(y), i = 자리.get(키(y, m, d)), 그 = o.값.get(m * 100 + d);
    const t = i === undefined ? 그.t : 답.뺀[i], z = (t - o.평균) / o.퍼짐;
    return {
      z, 점수: P.점수로(z + (시각 ? P.시운몫(c, y, m, d, 시각) : 0)), 백분위: P.백분위(o.정렬, t),
      바탕비중: 믿음 / o.퍼짐,                                   // 바탕의 z 한 단위가 이 예측에서 갖는 무게
      기록몫: z - 믿음 * P.하루(c, y, m, d).z[무엇] / o.퍼짐,    // 나머지는 기록에서 배운 것
    };
  }

  // 기록 덕분에 올해 예측의 다섯 단계가 달라진 날이 며칠인지. 얼마나 배웠는지를 가장 알기 쉽게 말해 준다.
  function 달라진날(y) {
    const o = 해(y), h = P.한해(c, y);
    let k = 0;
    for (const s of h.성분) if (등급(P.백분위(o.정렬, o.값.get(s.md).t)) !== 등급(P.백분위(h.정렬.종합, s.z.종합))) k++;
    return { 날: k, 모두: h.성분.length };
  }

  return { c, n, R, v, 평균, 폭, 풀기, 뺀: 답.뺀, 섞음: 답.섞음, 예측, 해, 키, 달라진날 };
}

// ── 맞았는가 ──────────────────────────────────────────────
// 예측과 내 점수를 다섯 단계로 견준다. 한 칸 차이까지는 맞은 것으로 친다.
const 등급이름 = ["아주 나쁨", "나쁨", "보통", "좋음", "아주 좋음"];
const 등급 = (백분위) => Math.max(0, Math.min(4, Math.floor(백분위 * 5)));
// 내 점수의 단계는 매길 때 보이던 말 그대로 20점마다 한 칸이다. 후하게 매기는 사람에게는 박한 잣대지만,
// '찍으면 이만큼은 맞는다'도 똑같은 잣대로 세므로 어느 쪽으로도 유리해지지 않는다.
const 내등급들 = (점들) => 점들.map((x) => 등급(Math.min(x, 99) / 100));
const 상관 = (a, b) => {
  const n = a.length; if (n < 3) return 0;
  let ma = 0, mb = 0; for (let i = 0; i < n; i++) { ma += a[i]; mb += b[i]; } ma /= n; mb /= n;
  let x = 0, y = 0, z = 0; for (let i = 0; i < n; i++) { const p = a[i] - ma, q = b[i] - mb; x += p * q; y += p * p; z += q * q; }
  return y > 0 && z > 0 ? x / Math.sqrt(y * z) : 0;
};
// 씨앗을 고정한 난수. 같은 기록이면 늘 같은 답이 나와야 새로 고칠 때마다 판정이 흔들리지 않는다.
const 난수 = (씨) => () => { 씨 = (씨 * 1664525 + 1013904223) >>> 0; return 씨 / 4294967296; };
function 섞기(v, 난) { const a = [...v]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(난() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }

const 판정최소 = 15;
const 말로 = (r, p) => (r < -.05 && p > .9 ? "거꾸로" : p < .05 ? "뚜렷" : p < .2 ? "기움" : "모름");

// 예측과 내 점수를 견준 성적표. 가짜는 점수를 뒤섞은 기록이다.
function 채점(모델, 가짜수 = 600) {
  const { R, n, 뺀, c } = 모델;
  const 점들 = R.map((x) => x.점), 내 = 내등급들(점들);
  const 세기 = (예) => { const t = [0, 0, 0]; 예.forEach((g, i) => { const 차 = Math.abs(g - 내[i]); t[차 <= 1 ? 0 : 차 === 2 ? 1 : 2]++; }); return { 맞음: t[0], 엇나감: t[1], 정반대: t[2] }; };
  // 찍어도 맞는 비율: 예측들과 내 등급들을 아무렇게나 짝지었을 때
  const 찍기 = (예) => { let k = 0, t = 0; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (i !== j) { t++; if (Math.abs(예[i] - 내[j]) <= 1) k++; } return t ? k / t : 0; };

  const 난 = 난수(n * 7919 + Math.round(점들.reduce((a, b) => a + b, 0)));
  const 법들 = P.해석법들.map((x) => ({ id: x.id, z: R.map((q) => P.하루(c, q.y, q.m, q.d).z[x.id]) }));
  const 맞r = 상관(뺀, 모델.v), r들 = 법들.map((x) => 상관(x.z, 모델.v));
  let 맞이김 = 0; const 이김 = r들.map(() => 0), 최고이김 = r들.map(() => 0);
  const 가짜 = n >= 8 ? 가짜수 : 0;
  for (let k = 0; k < 가짜; k++) {
    const w = 섞기(모델.v, 난);
    if (상관(모델.풀기(w).뺀, w) >= 맞r) 맞이김++;
    let 최고 = -1;
    const rr = 법들.map((x) => { const q = 상관(x.z, w); if (q > 최고) 최고 = q; return q; });
    rr.forEach((q, i) => { if (q >= r들[i]) 이김[i]++; if (최고 >= r들[i]) 최고이김[i]++; });
  }
  const p = (이) => (가짜 ? (이 + 1) / (가짜 + 1) : 1);
  const 꾸미기 = (예등급, r, pv, p최고) => ({ ...세기(예등급), 찍기: 찍기(예등급), r, p: pv, p최고, 말: n < 판정최소 ? "모자람" : 말로(r, pv) });
  const 맞춤 = 꾸미기(R.map((x) => 등급(모델.예측(x.y, x.m, x.d).백분위)), 맞r, p(맞이김));
  const 법 = Object.fromEntries(법들.map((x, i) => [x.id, 꾸미기(R.map((q) => 등급(P.재다(c, x.id, q.y, q.m, q.d).백분위)), r들[i], p(이김[i]), p(최고이김[i]))]));
  // 지금만큼 맞는 것이 진짜라면 며칠쯤 적어야 우연과 갈리는지
  const 필요 = 맞r > .08 ? Math.min(999, Math.ceil(6.2 / (맞r * 맞r))) : null;
  return { n, 내, 맞춤, 법, 필요 };
}

// ── 성과와 마음, 따로 ─────────────────────────────────────
// 앱의 예측과 이론들이 성과의 답과 마음의 답 가운데 어느 쪽과 같이 움직였는지 잰다. 답을 뒤섞은 것과
// 견줘 우연인지 가린다. 이론 다섯을 한꺼번에 보면 하나쯤은 우연히 맞아 보이므로, 이론은 '다섯 가운데
// 제일 나은 것'이 우연으로 그만큼 나올 확률로 따진다. 한쪽만 답한 날도 그쪽을 잴 때는 센다.
// 아무 뜻 없는 답을 넣고 돌려 보면 '뚜렷'은 스무 번에 한 번, '기움'은 일곱 번에 한 번쯤 나온다. 상관이
// 0.4인 진짜 신호는 서른 날이면 절반, 일흔 날이면 열에 여덟이 '뚜렷'으로 잡힌다.
//   줄들: [{ y, m, d, 점수, 답: [성과, 마음], 예: [성과 z, 마음 z] }]   답은 1에서 5까지, 없으면 null
const 견줄이론 = ["억부", "격국", "순환", "조후", "합충"];
const 축말로 = (위, 밑) => (위 < .05 ? "뚜렷" : 위 < .2 ? "기움" : 밑 < .05 ? "거꾸로" : "모름");
function 축채점(c, 줄들, 가짜수 = 800) {
  const 축 = [0, 1].map((i) => {
    const R = 줄들.filter((x) => x.답[i]), n = R.length, 모자람 = n < 판정최소, 난 = 난수(n * 6007 + i * 101 + 17);
    const 답 = R.map((x) => x.답[i]), 예 = R.map((x) => x.예[i]), z들 = 견줄이론.map((k) => R.map((x) => P.하루(c, x.y, x.m, x.d).z[k]));
    const r = 상관(예, 답), r들 = z들.map((z) => 상관(z, 답)), 위 = r들.map(() => 0), 밑 = r들.map(() => 0);
    let 이김 = 0, 짐 = 0;
    if (!모자람) for (let k = 0; k < 가짜수; k++) {
      const w = 섞기(답, 난), q = z들.map((z) => 상관(z, w)), 최고 = Math.max(...q), 최저 = Math.min(...q);
      const 짝 = 상관(예, w);
      if (짝 >= r) 이김++;
      if (짝 <= r) 짐++;
      r들.forEach((v, j) => { if (최고 >= v) 위[j]++; if (최저 <= v) 밑[j]++; });
    }
    const p = (이) => (이 + 1) / (가짜수 + 1);
    return {
      n, r, 말: 모자람 ? "모자람" : 축말로(p(이김), p(짐)), 하루와: 상관(R.map((x) => x.점수), 답),
      이론: 견줄이론.map((id, j) => ({ id, r: r들[j], 말: 모자람 ? "모자람" : 축말로(p(위[j]), p(밑[j])) })),
    };
  });
  const 둘다 = 줄들.filter((x) => x.답[0] && x.답[1]);
  return { 축, 둘다: 둘다.length, 갈린날: 둘다.filter((x) => Math.abs(x.답[0] - x.답[1]) >= 2).length };
}

// ── 네 기록이 말하는 반가운 기운 ──────────────────────────
// 오행마다 그 기운이 든 날의 내 점수 평균. 식이 아니라 기록을 그대로 센 것이라 눈으로 따라갈 수 있다.
function 기운별(모델) {
  const { R, 평균 } = 모델;
  return P.오행.map((이름, o) => {
    const 든 = R.filter((x) => x.f.go === o || x.f.jo === o);
    const 합 = 든.reduce((a, x) => a + x.점, 0);
    // 적은 수로는 크게 튀므로 평균 쪽으로 당긴다. 다섯 날을 전체 평균으로 채워 넣은 셈이다.
    return { 이름, 날: 든.length, 평균: 든.length ? 합 / 든.length : null, 당긴: (합 + 5 * 평균) / (든.length + 5) - 평균 };
  });
}

// ── 사건과 십성 ───────────────────────────────────────────
// '돈 일이 있던 날에 정말 재성이 들었나'를 센다. 무리는 태그 앞의 이름(재성·관성…)이다.
const 무리거리 = { 비겁: 0, 식상: 1, 재성: 2, 관성: 3, 인성: 4 };
function 사건별(모델) {
  const { R, c } = 모델;
  const 역마 = (x) => P.신살(c, x.f.gan, x.f.ji).some((s) => s.이름 === "역마");
  const 든 = (x, 무리) => (무리 === "역마" ? 역마(x) : [x.f.go, x.f.jo].includes((c.나행 + 무리거리[무리]) % 5));
  return [...Object.keys(무리거리), "역마"].map((무리) => {
    const 있 = R.filter((x) => (x.r.영역 ?? []).some((t) => t.split(":")[0] === 무리));
    const 모든 = R.filter((x) => 든(x, 무리)).length;
    return { 무리, 날: 있.length, 든: 있.filter((x) => 든(x, 무리)).length, 우연: R.length ? 있.length * 모든 / R.length : 0 };
  });
}

const Learn = { 배우기, 채점, 축채점, 견줄이론, 기운별, 사건별, 내등급들, 등급, 등급이름, 상관, 배우는학파, 판정최소, 믿음 };
if (typeof window !== "undefined") window.Learn = Learn;
if (typeof module !== "undefined") module.exports = Learn;
})();
