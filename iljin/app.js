/* 일진일기 화면 — 오늘, 기록, 달력, 맞나, 내 사주. 탭 다섯 개를 그린다.
 *
 * 만세력은 manse.js, 음력은 lunar.js, 해석은 pan.js, 기록에서 배우는 일은 learn.js, 무늬는 orn.js,
 * 로그인·일기 잠금·백업은 sync.js가 맡는다. 여기서는 그 답을 받아 사람이 읽을 말과 그림으로 옮긴다. */
(() => {
"use strict";
const M = window.Manse, P = window.Pan, L = window.Learn, O = window.Orn, 음력표 = window.Lunar;
const $ = (id) => document.getElementById(id);
const 모두 = (고르개, 안 = document) => [...안.querySelectorAll(고르개)];

// ── 저장 ──────────────────────────────────────────────────
// 전부 이 브라우저에 남는다. 로그인한 사람만 sync.js가 서버에도 올린다.
const KEY_기록 = "iljin:records", KEY_나 = "iljin:me", KEY_적용 = "iljin:method", KEY_초안 = "iljin:draft";
const 읽기 = (k, 기본) => { try { return JSON.parse(localStorage.getItem(k)) ?? 기본; } catch { return 기본; } };
const 쓰기 = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

// 생년월일시는 코드에 박아 두지 않는다. 공개된 페이지의 소스에 누군가의 생시가 남으면 그것부터가
// 개인정보다. 값은 쓰는 사람의 브라우저에만 생긴다.
const 기본나 = { y: null, m: null, d: null, hour: 12, minute: 0, 시모름: false, 성별: "여", 쌍둥이: false, 순서: "첫째" };
let 나 = { ...기본나, ...읽기(KEY_나, {}) };
const 나있음 = () => [나.y, 나.m, 나.d].every(Number.isInteger);
// 성과와 마음의 답(1에서 5까지)은 서버의 태그 칸에 '성과=4'처럼 얹혀 다닌다. 표를 새로 만들지 않아도 되고,
// 이걸 모르는 옛 화면이 받아도 잃어버리지 않는다. 이 기기에서는 떼어서 따로 둔다.
const 축이름 = P.축들;
const 답떼기 = (태그들) => {
  const 답 = Object.fromEntries(축이름.map((k) => [k, null])), 영역 = [];
  for (const t of 태그들 ?? []) { const m = /^(성과|마음)=([1-5])$/.exec(t); m ? (답[m[1]] = +m[2]) : 영역.push(t); }
  return { 영역, ...답 };
};
const 답얹기 = (r) => [...(r.영역 ?? []), ...축이름.filter((k) => r[k] >= 1 && r[k] <= 5).map((k) => `${k}=${r[k]}`)];
const 기록 = 읽기(KEY_기록, {});
for (const r of Object.values(기록)) if (Array.isArray(r?.영역) && r.영역.some((t) => /^(성과|마음)=/.test(t))) Object.assign(r, 답떼기(r.영역));
// 자동이면 '맞춤'. 종합에서 시작해 기록이 쌓일수록 이 사람 쪽으로 기운다. 손으로 고르면 그 이론 하나로만 잰다.
let 적용 = { 자동: true, 고른: "종합", ...읽기(KEY_적용, {}) };
적용.고른 = P.해석법(적용.고른).id;
const 모델번호 = 5;   // 점수 식이 바뀌면 올린다. 기록마다 어느 식으로 매긴 예측인지 남긴다.
// 식이 바뀌면 예전에 손으로 고른 해석법은 이어받지 않는다. 이름이 같아도 셈이 달라서, 따라가면
// 고른 적 없는 것으로 재게 된다.
if (적용.본모델 !== 모델번호) { 적용.자동 = true; 적용.고른 = "종합"; }

// ── 날짜 ──────────────────────────────────────────────────
const 둘 = (n) => String(n).padStart(2, "0");
const 키로 = (y, m, d) => `${y}-${둘(m)}-${둘(d)}`;
const 날로 = (키) => { const [y, m, d] = 키.split("-").map(Number); return { y, m, d, 키, 요일: new Date(y, m - 1, d).getDay() }; };
const 옮긴날 = (키, n) => { const { y, m, d } = 날로(키), t = new Date(y, m - 1, d + n); return 날로(키로(t.getFullYear(), t.getMonth() + 1, t.getDate())); };
const 요일글 = "일월화수목금토";
const 켠때 = new Date();
const 오늘 = 날로(키로(켠때.getFullYear(), 켠때.getMonth() + 1, 켠때.getDate()));
const 날말 = (날, 해도 = 날.y !== 오늘.y) => `${해도 ? 날.y + "년 " : ""}${날.m}월 ${날.d}일`;
const 음력말 = (y, m, d) => { const 음 = 음력표.음력(y, m, d); return 음 ? `음력 ${음.윤 ? "윤" : ""}${음.월}월 ${음.일}일` : ""; };

// ── 글자와 말 ─────────────────────────────────────────────
const 이스케이프 = (s) => String(s ?? "").replace(/[<>&"]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" }[c]));
// 천간과 지지를 따로 찾는다. 천간 신(辛)과 지지 신(申)은 한글로 똑같이 '신'이라 한 표에 두면 뒤의
// 것이 앞의 것을 덮어, 신해일이 申亥처럼 잘못 찍혔다. 간지는 늘 천간·지지 순서로 두 글자씩이다.
const 간지 = (이름) => { const gan = M.GAN.indexOf(이름[0]), ji = M.JI.indexOf(이름[1]); return { gan, ji, 간: P.간자[gan], 지: P.지자[ji], 간색: M.GAN_OHAENG[gan], 지색: M.JI_OHAENG[ji], 이름 }; };
const 딱지로 = (g) => O.딱지(g.간, g.지, g.간색, g.지색);
const 색한자 = (이름) => { const g = 간지(이름); return `<span class="hj"><span style="color:var(--${g.간색}글)">${g.간}</span><span style="color:var(--${g.지색}글)">${g.지}</span></span>`; };
// 오행 이름 다섯 가운데 화·토·수는 받침이 없다. 조사를 붙박이로 두면 '수이 많다'처럼 어긋난다.
const 받침 = (s) => (s.charCodeAt(s.length - 1) - 0xac00) % 28 > 0;
const 이가 = (s) => s + (받침(s) ? "이" : "가"), 을를 = (s) => s + (받침(s) ? "을" : "를"), 은는 = (s) => s + (받침(s) ? "은" : "는");
const 와과 = (들) => 들.map((s, i) => (i < 들.length - 1 ? s + (받침(s) ? "과 " : "와 ") : s)).join("");
const 부호 = (v) => (v >= .05 ? "+" : v <= -.05 ? "−" : "") + Math.abs(v).toFixed(1);
const 시각말 = (h, mi) => `${h === 0 ? "밤" : h === 12 ? "낮" : h < 12 ? "오전" : "오후"} ${h % 12 === 0 ? 12 : h % 12}시${mi ? ` ${mi}분` : ""}`;
const 시각쌍 = (글) => { const t = /^(\d{1,2}):(\d{2})$/.exec(글 || ""); return t ? [+t[1], +t[2]] : null; };

// 저장 같은 일이 끝났을 때 화면 아래에 잠깐 띄웠다 거둔다. 잘못된 입력 같은 안내는 고칠 칸 바로
// 곁에 남겨야 하므로 이걸 쓰지 않는다.
let 알림타이머 = null;
function 알림(글) {
  const el = $("toast");
  el.textContent = 글;
  el.hidden = false;
  clearTimeout(알림타이머);
  알림타이머 = setTimeout(() => { el.hidden = true; }, 2600);
}

// ── 막대 ──────────────────────────────────────────────────
// 얼마나인지는 모두 막대로 보인다. 예전에는 십자수 땀으로 보였는데, 땀은 저도 모르게 하나씩 세게 되어서
// 개수로 읽혔다. 땀은 정말로 세는 것, 곧 하루가 한 칸인 수틀에만 쓴다.
const 막대 = (v, 색, 표 = "") => `<span class="bar ${표}" style="--v:${v};--c:${색}" aria-hidden="true"><i></i></span>`;
// 가운데에서 갈라지는 막대. 오른쪽은 보탬, 왼쪽은 부담이다. v는 -1에서 1까지.
const 갈래막대 = (v, 색) => 막대(Math.round(Math.min(1, Math.abs(v)) * 100), 색, v < 0 ? "mid 왼" : "mid");
const 길흉색 = (v, 틈) => (v >= 틈 ? "var(--길)" : v <= -틈 ? "var(--흉)" : "var(--먹2)");

// ── 태그 ──────────────────────────────────────────────────
// 태그는 십성이 가리키는 삶의 영역 그대로다. 사람이 아니라 사건의 성격으로 받는다. 코드는 '십성:이름'
// 꼴이라 앞부분만 보면 어느 십성의 일인지 곧바로 셀 수 있다. 예전 여섯 칸의 코드(비겁, 식상 …)도
// 그대로 읽어 이미 쌓인 기록이 깨지지 않는다.
const 태그무리 = [
  // 가족은 남녀 똑같이 본다. 엄마는 나를 낳은 인성, 아빠는 그 인성을 극하는 재성, 형제자매는 나와
  // 나란한 비겁이다. 다툰 날은 가족 태그와 '사고·다툼'을 같이 고른다.
  ["비겁", "나란한 사람", [["친구·동료", "비겁:친구"], ["형제자매", "비겁:형제"], ["경쟁·승부", "비겁:경쟁"], ["돈이 샘", "비겁:손재"]]],
  // 반려동물은 내가 기르고 보살피는 대상이라 성별과 상관없이 식상이다. 자녀와 한 칸으로 묶지 않는
  // 것은, 남자에게 자녀는 관성이라 한 칸에 두 십성이 섞이기 때문이다.
  ["식상", "드러내는 것", [["먹고 놀기", "식상:여가"], ["창작·표현", "식상:창작"], ["말·말실수", "식상:말"], ["반려동물·돌봄", "식상:돌봄"]]],
  // 뜻밖에 들어온 돈은 편재의 일이라 재성, 남이 베풀어 준 선물·서비스는 받는 기운인 인성에 둔다.
  ["재성", "다루는 것", [["수입·성과", "재성:수입"], ["횡재·뜻밖의 돈", "재성:횡재"], ["지출·쇼핑", "재성:지출"], ["투자·큰돈", "재성:투자"], ["아빠", "재성:아빠"]]],
  ["관성", "누르는 것", [["직장·규칙", "관성:직장"], ["압박·질책", "관성:압박"], ["사고·다툼", "관성:사고"], ["인정·승진", "관성:인정"]]],
  ["인성", "받쳐 주는 것", [["공부·자격증", "인성:공부"], ["문서·계약", "인성:문서"], ["도움·조언", "인성:도움"], ["선물·서비스 받음", "인성:혜택"], ["엄마", "인성:엄마"]]],
  ["몸", "", [["컨디션 좋음", "일간:좋음"], ["아픔·피로", "일간:아픔"]]],
  ["그 밖", "", [["이동·여행", "역마:이동"]]],   // 이동은 십성이 아니라 역마로 센다
];
// 연애와 자녀는 성별에 따라 십성이 갈린다. 여자에게 이성은 관성, 자녀는 식상이고, 남자에게 이성은
// 재성, 자녀는 관성이다. 그래서 코드에는 십성을 박지 않고 그때의 성별로 정한다.
const 성별태그 = { 연애: ["연애·이성", { 여: "관성", 남: "재성" }], 자녀: ["자녀", { 여: "식상", 남: "관성" }] };
const 태그이름 = {
  비겁: "동료·경쟁", 식상: "표현·창작", 재성: "돈·성과", 관성: "압박·질책", 인성: "배움·도움", 일간: "몸·컨디션",
  ...Object.fromEntries(태그무리.flatMap(([, , 태그들]) => 태그들.map(([n, c]) => [c, n]))),
  ...Object.fromEntries(Object.entries(성별태그).map(([c, [n]]) => [c, n])),
};
const 성별로 = () => (나.성별 === "남" ? "남" : "여");
const 태그십성 = (t) => (성별태그[t] ? 성별태그[t][1][성별로()] : t.split(":")[0]);

// ── 원국과 배움 ───────────────────────────────────────────
let 원국 = null, 판 = null;       // 판은 pan.js가 쓰는 문맥(원국·격·대운)
const 빈배움 = () => ({ 서명: null, 모델: null, 갈: null, 성적: null, 축성적: null, 축들: new Map() });
let 배움 = 빈배움();
function 원국계산() {
  원국 = M.saju(나.y, 나.m, 나.d, 나.시모름 ? 12 : 나.hour, 나.시모름 ? 0 : 나.minute, { 시모름: 나.시모름, 쌍둥이둘째: 나.쌍둥이 && 나.순서 === "둘째" });
  판 = P.문맥(원국, 나.성별);
  배움 = 빈배움();
  $("meMeta").textContent = [원국.연주, 원국.월주, 원국.일주, 원국.시주 ?? "시주 모름"].join(" ");
}
const 기록키들 = () => Object.keys(기록).filter((k) => /^\d{4}-\d\d-\d\d$/.test(k) && Number.isFinite(기록[k].점수)).sort();
const 배울것 = (키들) => 키들.map((k) => ({ 날짜: k, 점수: 기록[k].점수, 확실성: 기록[k].확실성, 소급: 기록[k].소급, 영역: (기록[k].영역 ?? []).map(태그십성) }));
const 축답 = (r) => 축이름.map((k) => (r?.[k] >= 1 && r[k] <= 5 ? r[k] : null));
function 모델() {
  const 키들 = 기록키들(), 서명 = 키들.map((k) => [k, 기록[k].점수, 기록[k].확실성, 기록[k].소급, 기록[k].영역, ...축답(기록[k])].join()).join("|");
  if (배움.서명 !== 서명) {
    // 둘을 다 답한 날에서는 '성과에서 마음을 뺀 것'도 배운다. 한 칸 차이를 열 점으로 친다.
    const 갈린 = 배울것(키들.filter((k) => 축답(기록[k]).every(Boolean))).map((x) => ({ ...x, 점수: 50 + 10 * (기록[x.날짜].성과 - 기록[x.날짜].마음) }));
    배움 = { ...빈배움(), 서명, 모델: L.배우기(판, 배울것(키들)), 갈: L.배우기(판, 갈린, "갈림") };
  }
  return 배움.모델;
}
const 성적 = () => { const m = 모델(); return (배움.성적 ??= L.채점(m)); };

// 점수는 '올해 365일을 줄 세웠을 때의 자리'다. 99가 제일 좋은 날, 1이 제일 힘든 날. 예전에는 점수와
// 순위를 따로 보여서 '60점인데 상위 10%' 같은 말이 됐다. 자리로 보이면 스무 점마다 한 단계라 좋음·
// 나쁨이라는 말과 숫자가 늘 맞는다.
const 자리점수 = (p) => Math.max(1, Math.min(99, Math.floor(p * 100 + 1e-9)));
const 등급이름 = L.등급이름;
const 내등급 = (점) => L.등급(Math.min(점, 99) / 100);

// 어느 날의 예측. 더할은 시운처럼 하루 값에 얹을 몫이다.
function 예측하기(y, m, d, 시각 = null, 더할 = 0) {
  const 몫 = 더할 + (시각 ? P.시운몫(판, y, m, d, 시각) : 0);
  let z, p, n;
  if (적용.자동) {
    const 모 = 모델(), 해 = 모.해(y), q = 모.예측(y, m, d);
    n = 해.정렬.length; z = q.z + 몫;
    p = 몫 ? P.백분위(해.정렬, z * 해.퍼짐 + 해.평균) : q.백분위;
  } else {
    const q = P.재다(판, 적용.고른, y, m, d), 정렬 = q.해.정렬[적용.고른];
    n = 정렬.length; z = q.z + 몫;
    p = 몫 ? P.백분위(정렬, z) : q.백분위;
  }
  const 아래 = Math.round(p * n);
  return { z, p, 점수: 자리점수(p), 등급: L.등급(p), 순위: n - 아래, 끝순위: 아래 + 1, 날수: n };
}

// ── 성과와 마음 ───────────────────────────────────────────
// 하루 전체의 값에서 갈림만큼 올리면 성과, 내리면 마음이다. 그래서 하루 점수는 대개 둘 사이에 있다. 점수는
// 하루 점수와 똑같이 '올해 안에서의 자리'다. 이론 하나만 골라 볼 때는 그 이론에 두 쪽이 없으므로 여러
// 이론을 합친 종합으로 가른다.
function 축해(y) {
  모델();
  const 키 = `${y}${적용.자동}`;
  if (배움.축들.has(키)) return 배움.축들.get(키);
  const h = P.한해(판, y), 해 = 배움.모델.해(y), 갈 = 배움.갈.해(y), 정렬 = [[], []];
  for (const s of h.성분) {
    const z = 적용.자동 ? (해.값.get(s.md).t - 해.평균) / 해.퍼짐 : s.z.종합, g = (갈.값.get(s.md).t - 갈.평균) / 갈.퍼짐 * h.갈퍼짐;
    정렬[0].push(z + g); 정렬[1].push(z - g);
  }
  정렬.forEach((a) => a.sort((p, q) => p - q));
  배움.축들.set(키, 정렬);
  return 정렬;
}
function 축보기(y, m, d, 시각 = null) {
  const 정렬 = 축해(y), 몫 = 시각 ? P.시운몫(판, y, m, d, 시각) : 0;
  const z = (적용.자동 ? 배움.모델.예측(y, m, d).z : P.하루(판, y, m, d).z.종합) + 몫, g = 배움.갈.예측(y, m, d).z * P.한해(판, y).갈퍼짐;
  return 축이름.map((이름, i) => { const v = i ? z - g : z + g, p = P.백분위(정렬[i], v); return { 이름, z: v, p, 점수: 자리점수(p), 등급: L.등급(p) }; });
}
const 순위말 = (예) => (예.p >= .5 ? `올해 ${예.날수}일 가운데 ${예.순위}번째로 좋은 날` : `올해 ${예.날수}일 가운데 ${예.끝순위}번째로 힘든 날`);

// 점수가 어디서 왔는지. 맞춤으로 볼 때는 종합의 몫을 줄이고 기록에서 배운 몫을 한 줄 더한다.
function 점수근거(y, m, d, 풀) {
  let 비중 = 1, 배운 = 0;
  if (적용.자동 && 모델().n) { const q = 모델().예측(y, m, d); 비중 = q.바탕비중; 배운 = q.기록몫 * 15; }
  const 줄 = 풀.칸.map((k) => ({ ...k, 점: k.점 * 비중 }));
  if (Math.abs(배운) >= .05) 줄.push({ 이름: "네 기록", 점: 배운, 말: `기록 ${모델().n}일에서 배운 몫이야. 비슷한 기운이 든 날에 네가 매긴 점수를 따라 옮겼어.` });
  return 줄.sort((a, b) => Math.abs(b.점) - Math.abs(a.점));
}

// ── 하루를 말로 ───────────────────────────────────────────
// 첫 줄은 점수를 가장 많이 움직인 까닭에서 고른다. 어느 날이나 할 수 있는 말을 하지 않으려는 것이다.
const 제목들 = {
  순환: ["막힌 데 없이 흘러가는 날이야", "흐름이 자꾸 걸리는 날이야"],
  합충: ["흩어진 것이 손을 잡는 날이야", "부딪치고 흔들리기 쉬운 날이야"],
  격국: ["네 방식이 잘 먹히는 날이야", "네 방식이 잘 안 통하는 날이야"],
  조후: ["몸도 마음도 온도가 맞는 날이야", "몸도 마음도 온도가 안 맞는 날이야"],
  이달: ["이번 달 바람이 등을 밀어 주는 날이야", "이번 달 무게가 어깨에 얹히는 날이야"],
  "네 기록": ["지난 기록으로 보면 잘 풀리던 날이야", "지난 기록으로 보면 힘들던 날이야"],
};
const 억부제목 = (힘) => (힘 < .41 ? ["힘이 차오르는 날이야", "힘이 빠져나가는 날이야"] : ["쌓인 힘을 제대로 쓰는 날이야", "힘이 넘쳐서 부딪치기 쉬운 날이야"]);
const 조언들 = ["새로 벌이지 말고 지키는 쪽으로 가.", "중요한 일은 하루 미뤄도 늦지 않아.", "욕심내지 말고 하던 대로 해.", "하려던 일을 그대로 밀고 가도 돼.", "미뤄 둔 일이 있으면 오늘 꺼내."];
// 영역마다 [하면 좋은 일 둘, 피할 일 둘]
const 할말 = {
  돈: [["받을 돈 챙기기", "값 흥정하기"], ["큰돈 쓰기", "보증이나 돈 빌려주기"]],
  일: [["윗사람에게 보고하고 부탁하기", "맡은 일 매듭짓기"], ["윗사람과 맞서기", "무리한 약속"]],
  공부: [["공부와 시험 준비", "서류 챙기기"], ["서명 서두르기", "벼락치기"]],
  표현: [["글쓰기나 발표", "하고 싶던 말 꺼내기"], ["욱해서 답장하기", "말로 이기려 들기"]],
  사람: [["사람 만나기", "같이할 사람 찾기"], ["친구와 돈거래", "경쟁에 뛰어들기"]],
  연애: [["먼저 연락하기", "마음 전하기"], ["서운한 말 꺼내기", "떠보기"]],
  몸: [["운동하고 걷기", "밀린 집안일"], ["밤샘과 과음", "무리한 운동"]],
};
function 하루글(y, m, d) {
  const 예 = 예측하기(y, m, d), 풀 = P.풀이(판, y, m, d), 근거 = 점수근거(y, m, d, 풀), g = 예.등급;
  const 순 = [...근거].sort((a, b) => b.점 - a.점), 말 = (x, 쪽) => (x.이름 === "억부" ? 억부제목(풀.힘) : 제목들[x.이름])[쪽];
  const 제목 = g >= 3 ? 말(순[0], 0) : g <= 1 ? 말(순[순.length - 1], 1) : "크게 좋지도 나쁘지도 않은 날이야";
  const 영역 = P.영역별(판, y, m, d), 짝 = M.dayPillars(y, m, d).day.gan % 2;
  const 할일 = [...영역].sort((a, b) => b.백분위 - a.백분위).filter((x) => x.백분위 >= .6).slice(0, 3).map((x) => 할말[x.이름][0][짝]);
  const 피할일 = [...영역].sort((a, b) => a.백분위 - b.백분위).filter((x) => x.백분위 <= .4).slice(0, 3).map((x) => 할말[x.이름][1][짝]);
  return { 예, 풀, 근거, 제목, 조언: 조언들[g], 영역, 할일: 할일.length ? 할일 : ["무리하지 않고 쉬기"], 피할일: 피할일.length ? 피할일 : ["딱히 없어. 하던 대로 해"] };
}
// 성과와 마음을 한마디로. 둘의 차이는 열다섯 점을 넘을 때만 말한다. 그보다 작으면 느끼기 어렵다.
const 벌어짐 = 15;
function 축말([성, 맘]) {
  const a = 성.등급, b = 맘.등급, 차 = 성.점수 - 맘.점수, 벌 = Math.abs(차) >= 벌어짐, 나은 = 차 > 0 ? "일" : "마음";
  if (a >= 3 && b >= 3) return "일도 풀리고 마음도 편한 날이야." + (벌 ? ` 둘 가운데는 ${나은} 쪽이 더 좋아.` : "");
  if (a <= 1 && b <= 1) return "일도 더디고 마음도 무거운 날이야." + (벌 ? ` 그래도 ${나은} 쪽이 덜 힘들어.` : "");
  if (a >= 3 && b <= 1) return "일은 되는데 마음은 눌리는 날이야. 해내더라도 쉬어 가면서 해.";
  if (a <= 1 && b >= 3) return "일은 더뎌도 마음은 편한 날이야. 결과를 재촉하지만 않으면 돼.";
  if (a === 2 && b === 2) return "일도 마음도 보통인 날이야." + (벌 ? ` 굳이 고르면 ${나은} 쪽이 나아.` : "");
  if (b === 2) return a >= 3 ? "일은 풀리고 마음은 보통인 날이야." : "일은 더디고 마음은 보통인 날이야.";
  return b >= 3 ? "마음은 편하고 일은 보통인 날이야." : "일은 보통인데 마음이 눌리는 날이야.";
}
// 왜 벌어졌는지. 기록에서 배운 것이 이론을 뒤집었으면 이론의 까닭을 대지 않는다.
function 축까닭(y, m, d, [성, 맘], 언제) {
  const 차 = 성.점수 - 맘.점수, 쪽 = Math.sign(차);
  if (Math.abs(차) < 벌어짐) return "";
  if (Math.sign(P.하루(판, y, m, d).갈) === 쪽) return `${언제} 글자가 ${P.갈림까닭(판, y, m, d, 쪽)}`;
  return 배움.갈.n ? `네가 답한 것으로 보면, 이런 기운이 든 날에는 ${쪽 > 0 ? "일" : "마음"} 쪽이 나았어.` : "";
}
const 축뜻 = { 성과: "하려던 일이 풀리는 정도", 마음: "속이 편한 정도" };
const 이론점 = (id, y, m, d) => 자리점수(P.재다(판, id, y, m, d).백분위);
function 축판(y, m, d, 언제) {
  const 축 = 축보기(y, m, d), 까닭 = 축까닭(y, m, d, 축, 언제);
  const 이론 = (id) => { const 점 = 이론점(id, y, m, d), g = 내등급(점); return `<li class="g${g}"><span class="n">${P.해석법(id).이름}</span>${막대(점, "var(--도)")}<span class="v"><b>${점}</b>${등급이름[g]}</span></li>`; };
  const n = 적용.자동 ? 모델().n : 0;   // 기록이 이론을 뒤집은 날에는 아래 막대들과 어긋나 보인다. 까닭을 적는다.
  const 출발 = n ? `이 다섯을 합친 뒤 네 기록 ${n}일에 맞춰 고친 하루 점수에서 출발해. 그래서 막대들과 어긋나 보이는 날도 있어.` : "이 다섯을 합친 하루 점수에서 출발해.";
  return `<div class="axes">${축.map((x) => `<div class="axis g${x.등급}"><p class="h"><b>${x.이름}</b><small>${축뜻[x.이름]}</small><span class="v"><b>${x.점수}</b>${등급이름[x.등급]}</span></p>${막대(x.점수, "var(--도)")}</div>`).join("")}</div>
    <p class="say">${축말(축)}</p>${까닭 ? `<p>${까닭}</p>` : ""}
    <details class="fold thin"><summary>${언제}을 이론마다 따로 보면</summary><div class="fold-body">
      <h4>성과를 보는 이론</h4><ul class="gauge">${P.쪽이론.성과.map(이론).join("")}</ul>
      <h4>마음을 보는 이론</h4><ul class="gauge">${P.쪽이론.마음.map(이론).join("")}</ul>
      <h4>둘 다에 똑같이 들어가는 것</h4><ul class="gauge">${이론("합충")}</ul>
      <p class="small">성과도 마음도 ${출발} 거기서 성과는 억부 쪽으로, 마음은 순환 쪽으로 옮겨서 매겼어. 격국과 조후 쪽으로는 조금만 옮겼어. 옛 사례로 시험해 보니 순환은 마음 쪽을 뚜렷이 더 잘 맞혔는데, 격국이 성과를 보고 조후가 마음을 본다는 말은 확인되지 않았거든.${적용.자동 ? "" : ` 지금은 '${P.해석법(적용.고른).이름}' 하나로 보고 있지만, 성과와 마음은 여러 이론을 합쳐서 갈라.`}</p></div></details>`;
}
const 의기 = (글) => {
  const 머리 = (글자, 말) => `<h3><svg viewBox="0 0 36 36" aria-hidden="true"><path d="${O.획[글자]}"/></svg>${말}</h3>`;
  const 줄 = (들) => `<ul>${들.map((x) => `<li>${x}</li>`).join("")}</ul>`;
  return `<div class="yiji"><div>${머리("宜", "하면 좋은 일")}${줄(글.할일)}</div><div>${머리("忌", "피할 일")}${줄(글.피할일)}</div></div>`;
};
const 옛달력 = (택, 언제) => `<p class="almanac">옛 달력으로 ${언제}은 ${택.이름}일(${택.한자}日). 권하는 일은 ${택.좋은일}, 말리는 일은 ${택.피할일}.${택.충띠 || 택.충일 ? ` 네 ${택.충띠 ? "띠" : "일지"}와 부딪치는 날이라 큰일은 피하라고 해.` : ""}</p>`;

// 왜 이 점수인지. 까닭마다 점수를 올린 만큼은 오른쪽으로, 깎은 만큼은 왼쪽으로 막대를 긋는다.
function 근거판(글) {
  const { 예, 풀, 근거 } = 글, 합 = 근거.reduce((a, x) => a + x.점, 0);
  const 손 = 적용.자동 ? "" : `<p class="slip">지금은 '${P.해석법(적용.고른).이름}' 하나로만 점수를 매기고 있어. 아래 풀이는 여러 이론을 합친 '종합'으로 읽은 거야.</p>`;
  return `${손}<ul class="why">${근거.map((x) => `<li><div class="h"><span>${x.이름}</span>${갈래막대(x.점 / 16, 길흉색(x.점, .05))}<b class="${x.점 >= .05 ? "good" : x.점 <= -.05 ? "bad" : ""}">${부호(x.점)}</b></div><p>${x.말}</p></li>`).join("")}</ul>
    <p class="small">가운데 줄에서 오른쪽은 점수를 올린 만큼, 왼쪽은 깎은 만큼이야.</p>
    ${적용.자동 ? `<p class="sum">다 더하면 ${부호(합)}. ${순위말(예)}이라서 ${예.점수}점이야.</p>` : ""}
    ${풀.사건.length > 2 ? `<h3 class="sub" style="margin-top:22px">오늘 글자가 일으킨 일 전부</h3><div class="names">${풀.사건.map((x) => `<p>${x.말}</p>`).join("")}</div>` : ""}
    <h3 class="sub" style="margin-top:22px">신살과 12운성</h3>
    <div class="names"><p><b>12운성</b>${풀.운성}</p>${풀.신살.map((x) => `<p><b>${x.이름}</b>${x.뜻}</p>`).join("")}</div>
    <p class="small" style="margin-top:8px">점수에는 넣지 않았어. 옛 명리서의 사례 857개로 시험해 보니 맞힌 비율이 동전 던지기와 같았거든.</p>`;
}

// 그날의 여덟 글자. 대운은 따로 떼고 연·월·일·시를 한 뭉치로 둔다. 십성은 내 일간에서 본 것이다.
function 여덟글자(y, m, d, 시각) {
  const s = M.saju(y, m, d, 시각 ? 시각[0] : 12, 시각 ? 시각[1] : 0, { 시모름: !시각 }), 일간 = 원국.raw.day.gan;
  const 운 = M.fortune(원국, 나.성별, y, m, d), 바탕 = P.바탕(판, y, m, d), 바탕말 = Object.fromEntries(바탕.map((x) => [x.이름, x.말]));
  const 칸 = (이름, gz, 말 = "", 빈 = "모름") => {
    if (!gz) return `<div class="p ${이름}"><div class="k">${이름}</div><div>&nbsp;</div><div class="none">${빈}</div><div>&nbsp;</div></div>`;
    const g = 간지(gz), 십 = M.sipseongOf(일간, g);
    return `<div class="p ${이름}"><div class="k">${이름}</div><div>${십.천간}</div>${딱지로(g)}<div>${십.지지}</div><div class="r">${gz}</div><div class="m">${말}</div></div>`;
  };
  const 수 = [0, 0, 0, 0, 0], 글자들 = [s.연주, s.월주, s.일주, s.시주].filter(Boolean);
  글자들.forEach((x) => { const g = 간지(x); 수[P.오행.indexOf(g.간색)]++; 수[P.오행.indexOf(g.지색)]++; });
  const 많 = P.오행.filter((_, i) => 수[i] >= 3), 없 = P.오행.filter((_, i) => !수[i]);
  const 띠 = `<div class="ink">${P.오행.map((o, i) => `<span class="${수[i] ? "" : "zero"}" style="flex:${수[i] || .6};background:var(--${o})">${o}${수[i] || ""}</span>`).join("")}</div>`;
  return `<div class="eight">${칸("대운", 운.대운전 ? null : 운.대운.이름, 바탕말.대운, "대운 전")}${칸("연", s.연주, 바탕말.세운)}${칸("월", s.월주, 바탕말.월운)}${칸("일", s.일주)}${칸("시", s.시주, "", "모름")}</div>
    ${띠}<p class="small" style="margin-top:8px">${[많.length ? `${이가(와과(많))} 몰려 있어` : "", 없.length ? `${이가(없.join(", "))} 없어` : ""].filter(Boolean).join(". ") || "고르게 퍼져 있어"}. 십성은 네 일간 ${P.간자[일간]}(${원국.일간})에서 본 이름이야.
    ${운.대운전 ? "" : `지금 대운은 ${운.대운.시작.y}년 ${운.대운.시작.m}월에 들어왔어.`} 대운, 연, 월 밑에 적은 말은 그 운이 네 사주에 어떤지야. 그 기간 내내 똑같이 깔리는 값이라 하루 점수에는 바탕으로만 들어가.</p>`;
}

// ── 오늘 한 장 ────────────────────────────────────────────
let 찍었음 = false, 그린시진 = -1;
function 앞면그리기() {
  const { y, m, d, 요일 } = 오늘, g = 간지(M.iljin(y, m, d).이름), 있 = 나있음();
  const 넓 = window.innerWidth >= 1000, W = 넓 ? 384 : Math.min(400, Math.max(280, document.documentElement.clientWidth - 32));
  const H = Math.round(넓 ? Math.min(470, Math.max(380, window.innerHeight * .52)) : Math.min(420, Math.max(300, window.innerHeight * .45)));
  const p = M.dayPillars(y, m, d), 이름 = (x) => M.GAN[x.gan] + M.JI[x.ji];
  const 십 = 있 ? M.sipseongOf(원국.raw.day.gan, p.day) : null, 글 = 있 ? 하루글(y, m, d) : null;
  const 처음 = !찍었음; 찍었음 = true;
  $("front").innerHTML = `
    <h1 class="front-date">${m}월 ${d}일 <small>${요일글[요일]}요일</small></h1>
    <p class="front-sub">${g.이름}일, ${음력말(y, m, d)}${십 ? `<span class="sr">. 천간은 ${십.천간}, 지지는 ${십.지지}</span>` : ""}</p>
    <div class="label${처음 ? " 찍는중" : ""}" style="max-width:${W}px">${O.상표({ 간: g.간, 지: g.지, 간색: g.간색, 지색: g.지색, W, H, 왼글: `${이름(p.year)}년 ${이름(p.month)}월`, 오른글: 십 ? [십.천간, 십.지지] : null })}<div class="티"></div></div>
    ${글 ? `<div class="front-foot g${글.예.등급}${처음 ? " 찍는중" : ""}"><p class="num">${글.예.점수}<small>점</small></p>${O.도장(O.등급글[글.예.등급])}<p class="word">${등급이름[글.예.등급]}</p></div>
    <p class="headline">${글.제목}. ${글.조언}</p>
    <p class="rank">${순위말(글.예)}</p>` : ""}`;
  return 글;
}

// 시진마다의 벽시계. 해가 서울 하늘에 있는 자리로 재므로 표준시보다 30분쯤 늦다.
const 시진말 = (j) => { const s = (j * 2 + 23) % 24; return `${둘(s)}:30~${둘((s + 2) % 24)}:30`; };
const 지금시진 = () => { const t = new Date(); return P.시기둥(M.dayPillars(오늘.y, 오늘.m, 오늘.d).day, t.getHours(), t.getMinutes()).ji; };

// 하루를 열두 조각으로 나눈 둥근 판. 바깥 고리가 시진, 안쪽 고리가 그때의 운이다.
function 시간판(y, m, d, 지금 = -1) {
  const 가감 = P.열두시진(판, y, m, d), 순 = 가감.map((v, j) => [v, j]).sort((a, b) => b[0] - a[0]).map(([, j]) => j);
  const 좋은 = 순.slice(0, 3), 나쁜 = 순.slice(-3), C = 172, 하루점 = 예측하기(y, m, d).점수;
  const 점 = (r, 도) => { const a = (도 - 90) * Math.PI / 180; return `${(C + r * Math.cos(a)).toFixed(1)} ${(C + r * Math.sin(a)).toFixed(1)}`; };
  const 부채 = (r1, r2, a, b) => `M${점(r1, a)}A${r1} ${r1} 0 0 1 ${점(r1, b)}L${점(r2, b)}A${r2} ${r2} 0 0 0 ${점(r2, a)}Z`;
  const 칸 = 가감.map((v, j) => {
    const a = j * 30 - 15, b = a + 30, [x, yy] = 점(148, j * 30).split(" ").map(Number), 예 = 예측하기(y, m, d, null, v);
    const 색 = 좋은.includes(j) ? "var(--길)" : 나쁜.includes(j) ? "var(--흉)" : "url(#망)";
    return `<g class="hour${j === 지금 ? " 지금" : ""}" data-j="${j}" data-s="${예.점수}" data-d="${예.점수 - 하루점}" role="button" tabindex="0" aria-pressed="false" aria-label="${M.JI[j]}시 ${시진말(j)}, ${예.점수}점">
      ${j === 지금 ? `<circle class="now" cx="${x}" cy="${yy}" r="17"/>` : ""}<text class="ji" x="${x}" y="${yy + 9}">${P.지자[j]}</text>
      <path class="살" d="${부채(126, 98, a, b)}" fill="${색}"/><path class="bed" d="${부채(166, 98, a + 1, b - 1)}"/></g>`;
  }).join("");
  let 회문 = "";
  for (let i = 0; i < 24; i++) 회문 += `<path transform="rotate(${i * 15} ${C} ${C}) translate(${C - 9.6} ${C - 94})" d="M0 0H18V11H4V4H13V7.5H8"/>`;
  return {
    html: `<svg class="dial" viewBox="0 0 344 344" role="group" aria-label="열두 시진의 운">
      <defs><pattern id="망" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="1.8" cy="1.8" r="1.25" fill="var(--먹)"/><circle cx="5.3" cy="5.3" r="1.25" fill="var(--먹)"/></pattern></defs>
      <path class="ring" fill-rule="evenodd" d="M${C - 170} ${C}a170 170 0 1 0 340 0a170 170 0 1 0 -340 0ZM${C - 127} ${C}a127 127 0 1 0 254 0a127 127 0 1 0 -254 0Z"/>
      ${칸}<g class="fret">${회문}</g><g id="dialMid"></g></svg>`,
    // 말로 권할 때는 묘시부터 해시까지, 깨어 있을 때 가운데서 고른다. 자는 동안이 제일 낫다는 말은 쓸모가 없다.
    나은: 순.find((j) => j >= 3), 처진: [...순].reverse().find((j) => j >= 3),
  };
}
function 시간고르기(칸, 말) {
  const j = +칸.dataset.j, 차 = +칸.dataset.d;
  모두(".dial .hour").forEach((x) => x.setAttribute("aria-pressed", String(x === 칸)));
  $("dialMid").innerHTML = `<text class="c1" x="172" y="142">${말 ? 말 + " " : ""}${M.JI[j]}시</text><text class="c2" x="172" y="164">${시진말(j)}</text><text class="c3" x="172" y="199">${칸.dataset.s}점</text><g class="g${차 > 0 ? 3 : 차 < 0 ? 1 : 2}"><text class="c4" x="172" y="221">${차 ? `하루보다 ${Math.abs(차)}점 ${차 > 0 ? "높아" : "낮아"}` : "하루 점수와 같아"}</text></g>`;
}

// 영역별 운. 하루 점수처럼 올해 안에서의 자리다.
const 영역줄 = (영역) => `<ul class="gauge">${[...영역].sort((a, b) => b.백분위 - a.백분위).map((x) => { const g = L.등급(x.백분위), 점 = 자리점수(x.백분위); return `<li class="g${g}"><span class="n">${x.이름}</span>${막대(점, "var(--도)")}<span class="v"><b>${점}</b>${등급이름[g]}</span></li>`; }).join("")}</ul>`;

// 예측과 내 점수를 한 줄에 겹쳐 찍는다. 둘이 맞을수록 보라가 길어진다.
const 겹쳐찍기 = (예점, 내점) => `<div class="over" aria-hidden="true"><i class="y" style="--v:${예점}"></i><i class="n" style="--v:${Math.max(1, 내점)}"></i></div>
  <p class="pairkey"><span><i style="background:var(--예측)"></i>예측 <b>${예점}</b> ${등급이름[내등급(예점)]}</span><span><i style="background:var(--내)"></i>내 점수 <b>${내점}</b> ${등급이름[내등급(내점)]}</span></p>`;
// 성과와 마음의 답은 다섯 칸이라 칸의 한가운데 점수로 놓고 겹쳐 찍는다.
const 축물음 = { 성과: ["하려던 일은 잘 풀렸어?", ["꽉 막힘", "더딤", "보통", "잘됨", "아주 잘됨"]], 마음: ["마음은 편했어?", ["힘듦", "눌림", "보통", "편함", "아주 편함"]] };
const 답점 = (a) => a * 20 - 10;
function 축겹쳐찍기(y, m, d, 시각, 답) {
  if (!답.some(Boolean)) return "";
  const 축 = 축보기(y, m, d, 시각);
  return `<ul class="twice">${축.map((x, i) => (답[i] ? `<li><b class="n">${x.이름}</b><div class="over s" aria-hidden="true"><i class="y" style="--v:${x.점수}"></i><i class="n" style="--v:${답점(답[i])}"></i></div><span class="v">예측 <b>${x.점수}</b>, 답 <b>${축물음[x.이름][1][답[i] - 1]}</b></span></li>` : "")).join("")}</ul>`;
}
// 그날의 답에 가장 가까운 점수를 준 이론. 하루만으로는 우연이기 쉬워서 '가까웠다'고만 말한다.
function 가까운이론(y, m, d, 답) {
  const 말 = 축이름.map((k, i) => {
    if (!답[i]) return null;
    const [첫] = L.견줄이론.map((id) => { const 점 = 이론점(id, y, m, d); return { id, 점, 차: Math.abs(점 - 답점(답[i])) }; }).sort((a, b) => a.차 - b.차);
    return 첫.차 <= 20 ? `${k}에 제일 가까웠던 이론은 ${P.해석법(첫.id).이름}(${첫.점}점)` : `${은는(k)} 어느 이론도 못 맞혔`;
  }).filter(Boolean);
  if (!말.length) return "";
  return 말.map((x, i) => x + (i < 말.length - 1 ? (/못 맞혔$/.test(x) ? "고, " : "이고, ") : /못 맞혔$/.test(x) ? "어." : "이야.")).join("");
}
const 판정말 = (예등급, 내점) => { const 차 = Math.abs(예등급 - 내등급(내점)); return 차 <= 1 ? "맞았어" : 차 === 2 ? "엇나갔어" : "정반대였어"; };

const 도장단추들 = (고른 = null, 고르는칸 = true) => 등급이름.map((말, g) => `<button type="button" class="g${g}" data-g="${g}"${고르는칸 ? ` role="radio" aria-checked="${고른 === g}"` : ""}>${O.도장(O.등급글[g], 고른 === g)}${말}</button>`).join("");

function 오늘탭() {
  const { y, m, d } = 오늘, 글 = 하루글(y, m, d), 시 = 시간판(y, m, d, 지금시진()), 어제 = 옮긴날(오늘.키, -1);
  const 어제기록 = 기록[어제.키], 오늘기록 = 기록[오늘.키];
  const 어제쪽 = 어제기록
    ? (() => { const 예 = 예측하기(어제.y, 어제.m, 어제.d); return `<div class="slip"><p class="strong">어제 예측은 ${판정말(예.등급, 어제기록.점수)}</p>${겹쳐찍기(예.점수, 어제기록.점수)}</div>`; })()
    : 기록키들().length ? `<div class="slip"><p>어제 ${어제.m}월 ${어제.d}일이 비어 있어. 아직 기억날 때 적어 둬. <button type="button" class="link" data-write="${어제.키}">어제 적기</button></p></div>` : "";
  const 적기 = `<section class="sec" id="askToday"><h2 class="title">${오늘기록 ? "오늘은 적어 뒀어" : "오늘 하루 어땠어?"}</h2>
    ${오늘기록 ? `${겹쳐찍기(글.예.점수, 오늘기록.점수)}<button type="button" class="btn line" data-write="${오늘.키}">고쳐 적기</button>`
      : `<p>도장을 누르면 기록으로 넘어가.</p><div class="seals" id="quickSeals">${도장단추들(null, false)}</div>`}</section>`;
  const 이레 = Array.from({ length: 7 }, (_, i) => { const 날 = 옮긴날(오늘.키, i + 1), 예 = 예측하기(날.y, 날.m, 날.d); return `<button type="button" class="g${예.등급}" data-day="${날.키}" aria-label="${날말(날)}, ${예.점수}점 ${등급이름[예.등급]}"><span class="d">${요일글[날.요일]}<small>${날.d}</small></span>${딱지로(간지(M.iljin(날.y, 날.m, 날.d).이름))}<span class="s">${예.점수}</span></button>`; }).join("");
  const 저녁 = 켠때.getHours() >= 17 || 켠때.getHours() < 6;
  $("todayPage").innerHTML = `
    <section class="split"><h2 class="title">성과와 마음을 나누면</h2>${축판(y, m, d, "오늘")}</section>
    ${의기(글)}${옛달력(글.풀.택일, "오늘")}
    ${어제쪽}
    ${저녁 ? 적기 : ""}
    <section class="sec"><h2 class="title">하루 중 언제가 나아?</h2>
      <p>깨어 있을 때로 보면 ${M.JI[시.나은]}시(${시진말(시.나은)})가 제일 낫고, ${M.JI[시.처진]}시(${시진말(시.처진)})에는 조심해.</p>
      ${시.html}
      <p class="keys"><span><i style="background:var(--길)"></i>오늘 나은 때</span><span><i style="background:var(--흉)"></i>오늘 처지는 때</span></p>
    </section>
    <section class="sec"><h2 class="title">무엇이 풀리고 무엇이 막혀?</h2>${영역줄(글.영역)}</section>
    <section class="sec"><h2 class="title">앞으로 이레</h2><div class="week">${이레}</div></section>
    ${저녁 ? "" : 적기}
    <section class="sec"><h2 class="title">왜 ${글.예.점수}점이야?</h2>
      <details class="fold"><summary>점수를 만든 까닭<span>${글.근거[0].이름} ${부호(글.근거[0].점)}, ${글.근거[1].이름} ${부호(글.근거[1].점)} 차례로 크게 움직였어</span></summary><div class="fold-body">${근거판(글)}</div></details>
      <details class="fold"><summary>오늘의 여덟 글자<span>대운부터 지금 시각까지</span></summary><div class="fold-body">${여덟글자(y, m, d, [new Date().getHours(), new Date().getMinutes()])}</div></details>
    </section>`;
  그린시진 = 지금시진();
  const 지금칸 = document.querySelector(".dial .hour.지금");
  if (지금칸) 시간고르기(지금칸, "지금");
}

// ── 기록 ──────────────────────────────────────────────────
const 폼 = { 키: null, 점수: null, 답: {}, 태그: new Set(), 다른날: false, 고침: false };   // 답: 성과와 마음, 1에서 5까지
const 쓰던것 = new Map();                                    // 날짜를 오갈 때 쓰던 글이 날아가지 않게 한다
const 초안들 = 읽기(KEY_초안, {});                              // 아직 안 남긴 날에 쓰다 만 글. 화면을 닫아도 남는다.
const 초안두기 = (키, r) => { if (r) 초안들[키] = r; else delete 초안들[키]; 쓰기(KEY_초안, 초안들); };
const 그저께키 = 옮긴날(오늘.키, -2).키, 어제키 = 옮긴날(오늘.키, -1).키;
const 빠른날 = [["오늘", 오늘.키], ["어제", 어제키], ["그저께", 그저께키]];

function 날단추그리기() {
  $("writeDays").innerHTML = 빠른날.map(([이름, k]) => `<button type="button" data-k="${k}" aria-pressed="${!폼.다른날 && 폼.키 === k}">${이름}<small>${기록[k] ? "적었어" : M.iljin(...k.split("-").map(Number)).이름 + "일"}</small></button>`).join("")
    + `<button type="button" data-k="다른날" aria-pressed="${폼.다른날}">다른 날<small>골라서</small></button>`;
}
// 날짜를 다 고르는 즉시 그날이 무슨 날이었는지 보여준다. 적기 전에 먼저 알아야 '아 그래서 그랬나'
// 하는 생각이 드는데, 그 생각까지가 이 앱의 재미다. 예측 점수는 적고 난 다음에 견줘 보인다.
// 잠긴 글이 있는 날은 일기 칸이 비어 보인다. 지워진 것이 아니라고 알린다.
const 글잠김쪽지 = () => { $("noteLock").hidden = !(폼.키 && !기록[폼.키]?.글 && App.잠긴글?.(폼.키)); };
function 그날쪽지() {
  글잠김쪽지();
  const el = $("writeSlip");
  if (!폼.키 || !나있음()) { el.innerHTML = ""; return; }
  const 날 = 날로(폼.키), g = 간지(M.iljin(날.y, 날.m, 날.d).이름), 십 = M.sipseongOf(원국.raw.day.gan, g);
  const 시 = 폼.다른날 && $("wrKnowTime").checked ? 시각읽기($("wrTime").value) : null;
  el.innerHTML = `<div class="mini">${딱지로(g)}<div><h3>${날말(날)} ${요일글[날.요일]}요일</h3><p>${g.이름}일. 천간은 ${십.천간}, 지지는 ${십.지지}.</p></div></div>
    <details class="fold"><summary>그날의 여덟 글자</summary><div class="fold-body">${여덟글자(날.y, 날.m, 날.d, 시 ? [시.h, 시.mi] : null)}</div></details>`;
}
function 점수그리기() {
  const 없 = 폼.점수 === null;
  $("rate").classList.toggle("untouched", 없);
  $("rateNum").textContent = 없 ? "?" : 폼.점수;
  if (!없) $("rateRange").value = 폼.점수;
  $("rateSeals").innerHTML = 도장단추들(없 ? null : 내등급(폼.점수));
  $("rateHint").textContent = 없 ? "도장을 하나 누르거나 막대를 밀어 줘." : "막대를 밀면 더 잘게 매길 수 있어.";
}
// 성과와 마음. 안 골라도 되므로 고른 칸을 다시 누르면 풀린다.
function 축그리기() {
  $("axBox").innerHTML = 축이름.map((k) => `<div class="field"><span class="q" id="ax${k}">${축물음[k][0]}</span><div class="pick five" role="radiogroup" aria-labelledby="ax${k}" data-axis="${k}">${축물음[k][1].map((말, i) => `<button type="button" role="radio" data-v="${i + 1}" aria-checked="${폼.답[k] === i + 1}">${말}</button>`).join("")}</div></div>`).join("");
}
// 태그가 서른 개 가까이 되어 늘 펼쳐 두면 일기 칸이 저 아래로 밀린다. 자주 쓰는 것만 먼저 보인다.
function 태그그리기() {
  const 셈 = {};
  Object.values(기록).forEach((r) => (r.영역 ?? []).forEach((t) => { if (태그이름[t]) 셈[t] = (셈[t] ?? 0) + 1; }));
  const 자주 = Object.keys(셈).sort((a, b) => 셈[b] - 셈[a]).slice(0, 8), 앞 = [...new Set([...자주, ...폼.태그])].filter((t) => 태그이름[t]);
  const 단추 = (t) => `<button type="button" class="tag" data-code="${t}" aria-pressed="${폼.태그.has(t)}">${태그이름[t]}</button>`;
  const 줄들 = 태그무리.map(([무리, 뜻, 들]) => [무리, 뜻, 들.map(([, t]) => t)]);
  for (const t in 성별태그) 줄들.find(([무리]) => 무리 === 태그십성(t))[2].push(t);
  const 열림 = 자주.length < 4 || $("tagBox").querySelector("details")?.open;
  const 줄 = 줄들.map(([무리, 뜻, 들]) => `<div class="tag-row"><h4>${무리}${뜻 ? `<small>${뜻}</small>` : ""}</h4><div class="tags">${들.map(단추).join("")}</div></div>`).join("");
  $("tagBox").innerHTML = `${앞.length ? `<div class="tags">${앞.map(단추).join("")}</div>` : ""}<details class="fold"${열림 ? " open" : ""}><summary>${앞.length ? "다른 태그 고르기" : "태그 고르기"}</summary><div class="fold-body">${줄}</div></details>`;
}

// 하루 점수와 따로, 몇 시에 무슨 일이 있었는지를 덧붙인다. 그 시각의 시운과 견주려는 것이라 시각은
// 꼭 받는다. 느낌은 점수를 또 밀게 하면 번거로워서 셋 가운데 하나로만 받는다.
const 느낌들 = [["좋음", "좋았어"], ["보통", "그저 그래"], ["나쁨", "나빴어"]], 느낌말 = Object.fromEntries(느낌들);
function 순간줄(m = {}) {
  const el = document.createElement("div");
  el.className = "moment";
  el.innerHTML = `<div class="moment-head">
      <input type="text" class="m-time" data-kind="time" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="14:30" aria-label="몇 시" value="${이스케이프(m.시각)}">
      <div class="pick m-feel" role="radiogroup" aria-label="어땠어">${느낌들.map(([v, 말]) => `<button type="button" role="radio" data-v="${v}" aria-checked="${m.느낌 === v}">${말}</button>`).join("")}</div>
      <button type="button" class="m-del" aria-label="이 줄 지우기">×</button></div>
    <input type="text" class="m-text" autocomplete="off" placeholder="무슨 일이었어?" aria-label="무슨 일이었어" value="${이스케이프(m.글)}">`;
  $("momentList").appendChild(el);
  return el;
}
const 순간날것 = () => ($("momentOn").checked ? 모두(".moment", $("momentList")).map((el) => ({ 시각: el.querySelector(".m-time").value.trim(), 글: el.querySelector(".m-text").value.trim(), 느낌: el.querySelector('.m-feel [aria-checked="true"]')?.dataset.v ?? null })).filter((x) => x.시각 || x.글 || x.느낌) : []);
function 순간채우기(들) {
  $("momentList").innerHTML = "";
  $("momentOn").checked = Boolean(들?.length);
  $("moments").hidden = !들?.length;
  들?.forEach((m) => 순간줄(m));
}
// 적힌 줄을 읽는다. 내용은 있는데 시각이 없거나 틀리면 문제를 돌려준다.
function 순간읽기() {
  const 순간 = [];
  for (const x of 순간날것()) {
    const 시 = 시각읽기(x.시각);
    if (!시) return { 문제: x.시각 ? "시각을 14:30처럼 넣어줘. 오후 3시는 15:00이야." : "따로 적은 일에 몇 시였는지 넣어줘." };
    순간.push({ 시각: `${둘(시.h)}:${둘(시.mi)}`, 느낌: x.느낌, 글: x.글 });
  }
  return { 순간: 순간.sort((a, b) => a.시각.localeCompare(b.시각)) };
}

const 폼내용 = () => ({ 점수: 폼.점수, 성과: 폼.답.성과, 마음: 폼.답.마음, 영역: [...폼.태그], 글: $("note").value, 순간: 순간날것(), 시각: 폼.다른날 && $("wrKnowTime").checked ? $("wrTime").value : null, 확실성: $("wrSure").value });
const 빈내용 = (r) => r.점수 === null && !r.성과 && !r.마음 && !r.영역.length && !r.글.trim() && !r.순간.length;
function 쓰던것두기() {
  if (!폼.키 || !폼.고침) return;
  const r = 폼내용();
  쓰던것.set(폼.키, r);
  if (!기록[폼.키]) 초안두기(폼.키, 빈내용(r) ? null : r);
}
// 다른 날에 쓰다 만 글이 있으면 알려만 준다. 말없이 펴면 오늘인 줄 알고 그 날에 적게 된다.
const 남은초안 = () => Object.keys(초안들).filter((k) => k !== 폼.키 && !기록[k] && 날로(k).y && k <= 오늘.키).sort().pop();
function 초안쪽지() {
  const k = 남은초안();
  $("draftNote").hidden = !k;
  if (k) $("draftText").textContent = `${날말(날로(k))}에 쓰다 만 글이 있어.`;
}
function 폼채우기(r) {
  폼.점수 = r?.점수 ?? null;
  폼.답 = { 성과: r?.성과 ?? null, 마음: r?.마음 ?? null };
  폼.태그 = new Set(r?.영역 ?? []);
  $("note").value = r?.글 ?? "";
  $("rateRange").value = 폼.점수 ?? 50;
  $("wrKnowTime").checked = Boolean(r?.시각);
  $("wrTime").hidden = !r?.시각;
  $("wrTime").value = r?.시각 ?? "";
  $("wrSure").value = r?.확실성 ?? "정확";
  순간채우기(r?.순간);
  점수그리기(); 축그리기(); 태그그리기();
}
// 날짜를 고르면 쓰던 글, 저장된 기록, 쓰다 만 글 차례로 찾아 채운다.
function 폼열기(키, 다른날 = !빠른날.some(([, k]) => k === 키)) {
  쓰던것두기();
  폼.키 = 키; 폼.다른날 = 다른날; 폼.고침 = false;
  $("otherDay").hidden = !다른날;
  if (다른날) $("wrDate").value = 키 ?? "";
  const 되살림 = 키 && !쓰던것.has(키) && !기록[키] && 초안들[키];
  폼채우기(키 ? 쓰던것.get(키) ?? 기록[키] ?? 초안들[키] : null);
  $("save").textContent = 키 && 기록[키] ? "고쳐서 다시 남기기" : "기록하기";
  $("writeMsg").textContent = 되살림 ? "쓰다 만 글이 있어서 되살렸어." : "";
  $("afterSave").innerHTML = "";
  날단추그리기(); 그날쪽지(); 초안쪽지();
}
// '다른 날'에서 날짜를 고쳐 쳤다. 아직 안 남긴 글은 새 날짜로 따라간다. 날짜 한 자를 고치느라 지우는
// 사이에 쓴 글이 사라지면 안 된다. 이미 남긴 날을 떠나거나 그런 날로 들어갈 때만 칸을 새로 채운다.
function 날짜고침(키) {
  if (키 === 폼.키) return;
  const 옛 = 폼.키, 글 = $("wrDate").value, 새글 = 폼.고침 && !(옛 && 기록[옛]) && !빈내용(폼내용());
  if (!새글 && ((옛 && 기록[옛]) || (키 && (기록[키] || 쓰던것.has(키) || 초안들[키])))) {
    폼열기(키, true);
    $("wrDate").value = 글;
    if (키 && 기록[키]) $("writeMsg").textContent = "이미 적은 날이라 그 기록을 불러왔어. 고친 뒤 다시 남기면 바뀌어.";
    return;
  }
  쓰던것두기();
  if (옛) { 쓰던것.delete(옛); 초안두기(옛, null); }
  폼.키 = 키;
  쓰던것두기();
  $("save").textContent = 키 && 기록[키] ? "고쳐서 다시 남기기" : "기록하기";
  $("writeMsg").innerHTML = 키 && 기록[키] ? `이미 적은 날이야. 이대로 남기면 지난 기록이 지금 쓴 것으로 바뀌어. <button type="button" class="link" id="loadOld">지난 기록 불러오기</button>` : "";
  그날쪽지(); 초안쪽지();
}
const 적으러 = (키, 점수 = null) => {
  탭으로("write");
  폼열기(키);
  if (점수 !== null) { 폼.점수 = 점수; 폼.고침 = true; 점수그리기(); }
  window.scrollTo(0, 0);   // 목록에서 '고치기'를 누르면 이미 같은 탭이라 저절로 올라가지 않는다
};

// 소급인지 그날 적은 것인지를 남긴다. 소급 기록은 기억나는 날만 남는 쏠림이 있어 따로 셀 수 있어야 한다.
function 담기(키, 점수, 태그들, 글, opts = {}) {
  const { y, m, d, 요일 } = 날로(키), 그날 = M.iljin(y, m, d), 운 = M.fortune(원국, 나.성별, y, m, d);
  const 예측 = 예측하기(y, m, d, 시각쌍(opts.시각)).점수;
  기록[키] = {
    점수, 성과: opts.성과 ?? null, 마음: opts.마음 ?? null, 영역: [...태그들], 글,
    일진: 그날.이름, 천간오행: 그날.천간오행, 지지오행: 그날.지지오행, 십성: 운.일운.십성,
    세운: 운.세운.이름, 월운: 운.월운.이름, 대운: 운.대운.이름,
    예측, 모델: 모델번호, 적용법: 적용.자동 ? "맞춤" : 적용.고른,
    요일, 소급: opts.소급 === true, 확실성: opts.확실성 ?? "정확", 시각: opts.시각 ?? null, 순간: opts.순간 ?? [],
    적은날: 기록[키]?.적은날 ?? 오늘.키,   // 고쳐도 처음 적은 날은 그대로 둔다
    ...(opts.열쇠없이 ? { 열쇠없이: true } : {}),
    수정시각: new Date().toISOString(),   // 같은 날이 이 기기와 서버에 다 있을 때 어느 쪽이 새것인지 가린다
  };
  쓰기(KEY_기록, 기록);
  App.서버로밀기?.(키);
}
function 저장하기() {
  const msg = $("writeMsg"), 막기 = (글, 칸) => { msg.textContent = 글; 칸?.focus(); };
  if (폼.다른날) {
    const 글 = $("wrDate").value, 날 = 날짜읽기(글);
    if (!글.trim()) return 막기("언제였는지 넣어줘.", $("wrDate"));
    if (!날) return 막기(/^\d{4}-\d\d-\d\d$/.test(글) ? "달력에 없는 날이야. 다시 봐줘." : "날짜를 2019-03-14처럼 넣어줘.", $("wrDate"));
    if (날.키 > 오늘.키) return 막기("아직 오지 않은 날이야.", $("wrDate"));
    if (날.키 !== 폼.키) { 날짜고침(날.키); if (기록[날.키]) return; }
  }
  const 옛 = 기록[폼.키];
  let 시각 = 폼.다른날 ? null : 옛?.시각 ?? null;   // 빠른 단추로 열면 시각 칸이 안 보인다. 말없이 지우지 않는다.
  if (폼.다른날 && $("wrKnowTime").checked) {
    const 글 = $("wrTime").value, 시 = 시각읽기(글);
    if (!글.trim()) return 막기("몇 시였는지 넣거나 '몇 시 일이었는지 알아'를 풀어줘.", $("wrTime"));
    if (!시) return 막기("시각을 09:30처럼 넣어줘. 오후 3시는 15:00이야.", $("wrTime"));
    시각 = `${둘(시.h)}:${둘(시.mi)}`;
  }
  if (폼.점수 === null) return 막기("어떤 하루였는지 도장을 하나 눌러줘.", $("rateSeals").querySelector("button"));
  const 읽 = 순간읽기();
  if (읽.문제) return 막기(읽.문제);

  // 어제·그저께를 적는 건 하루를 마치고 제때 적은 것이지, 기억을 되살려 적은 게 아니다. 소급으로
  // 치면 자정 넘어 적는 사람은 수틀이 영영 안 찬다. 제때 적은 기록을 나중에 고친 것도 소급이 아니다.
  const 키 = 폼.키, 소급 = 옛 ? 옛.소급 === true : 키 < 그저께키, 고침 = Boolean(옛);
  // 서버의 잠긴 글을 못 보고 쓴 글이면 표시해 둔다. 나중에 열쇠를 얻었을 때 sync.js가 덮지 않고 잇는다. 이미
  // 이 기기에 있던 글을 고친 것은 그 글을 보고 고친 것이라 표시하지 않는다.
  const 글 = $("note").value.trim(), 보던글 = Boolean(옛 && (옛.글 || 옛.순간?.length) && !옛.열쇠없이);
  const 열쇠없이 = Boolean(글 || 읽.순간.length) && !App.열쇠있어?.() && !보던글;
  담기(키, 폼.점수, 폼.태그, 글, { 소급, 확실성: 폼.다른날 ? $("wrSure").value : 옛?.확실성 ?? "정확", 시각, 순간: 읽.순간, 열쇠없이, ...폼.답 });
  쓰던것.delete(키);
  초안두기(키, null);
  폼.고침 = false;
  msg.textContent = "";
  $("save").textContent = "고쳐서 다시 남기기";
  낡게(); 앞면그리기(); 기록탭(); 초안쪽지();
  const 날 = 날로(키), 때 = 시각쌍(시각), 예 = 예측하기(날.y, 날.m, 날.d, 때), 칸 = 수틀칸(), 답 = 축답(기록[키]);
  const 답한날 = 기록키들().filter((k) => 축답(기록[k]).some(Boolean)).length;
  const 가른 = 답.some(Boolean) ? `<h4>성과와 마음을 나누면</h4>${축겹쳐찍기(날.y, 날.m, 날.d, 때, 답)}<p>${가까운이론(날.y, 날.m, 날.d, 답)}${답한날 < L.판정최소 ? ` 하루로는 우연일 수 있어. ${L.판정최소}일 모이면 맞나 탭에서 가려 줄게.` : ""}</p>`
    : `<p><button type="button" class="link" id="goAxes">성과와 마음도 답해 볼래?</button> 이날을 둘로 나눠서 맞혀 봐 줄게.</p>`;
  $("afterSave").innerHTML = `<div class="slip result 쾅"><p class="strong">${날말(날)} 기록을 남겼어</p>
    <div class="judge g${내등급(폼.점수)}">${O.도장(O.등급글[내등급(폼.점수)], true)}<p class="sub">예측은 ${판정말(예.등급, 폼.점수)}</p></div>
    ${겹쳐찍기(예.점수, 폼.점수)}${가른}<p>수틀 일흔 칸 가운데 ${칸.찬}칸이 찼어. <button type="button" class="link" data-tab="check">맞나 보러 가기</button></p></div>${기록[키].글 || 읽.순간.length ? App.잠금쪽지?.() ?? "" : ""}`;
  $("afterSave").scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  알림(`${날말(날)} ${고침 ? "고쳤어" : "기록했어"}, ${폼.점수}점`);
  setTimeout(배움알리기, 900);
}

// 적은 것들. 예측은 지금 해석으로 다시 잰다. 기록에 남은 예측은 그날 화면에 떴던 값이라 그대로 두고,
// 목록에서는 모든 날을 같은 잣대로 견준다. 그날 기록은 빼고 배운 값이라 답을 보고 맞힌 것이 아니다.
let 보일수 = 15;
const 펼친날 = new Set();
function 기록한줄(k, 간단 = false) {
  const r = 기록[k], 날 = 날로(k), 일진 = M.iljin(날.y, 날.m, 날.d).이름, 예 = 예측하기(날.y, 날.m, 날.d, 시각쌍(r.시각));
  const 끝 = 예.p >= .95 ? "올해 손꼽히게 좋은 날" : 예.p < .05 ? "올해 손꼽히게 힘든 날" : "";
  const 순간 = (r.순간 ?? []).map((x) => { const t = 시각쌍(x.시각); return `<p><b>${이스케이프(x.시각)}</b> ${x.느낌 ? 느낌말[x.느낌] + ". " : ""}${이스케이프(x.글)}${t ? ` <span class="small">그 시각 예측 ${예측하기(날.y, 날.m, 날.d, t).점수}점</span>` : ""}</p>`; }).join("");
  return `<div class="entry"${간단 ? ' style="border:0;padding-bottom:0"' : ""}>
    ${간단 ? "" : `<p class="when">${날말(날)} ${요일글[날.요일]}${시각쌍(r.시각) ? ` ${r.시각}` : ""}<span class="gz">${색한자(일진)} ${일진}</span>${r.소급 ? `<small>나중에 떠올려 적음${r.확실성 && r.확실성 !== "정확" ? `, ${r.확실성 === "며칠" ? "며칠 틀릴 수 있음" : "그 무렵"}` : ""}</small>` : ""}</p>`}
    ${겹쳐찍기(예.점수, r.점수)}
    <p class="verdict">예측은 ${판정말(예.등급, r.점수)}${끝 ? `<span class="small">. ${끝}이었어</span>` : ""}</p>
    ${축겹쳐찍기(날.y, 날.m, 날.d, 시각쌍(r.시각), 축답(r))}
    ${r.영역?.length ? `<p class="areas">${r.영역.map((t) => `<span>${이스케이프(태그이름[t] ?? t)}</span>`).join("")}</p>` : ""}
    ${r.글 ? `<p class="txt">${이스케이프(r.글)}</p>` : ""}${순간 ? `<div class="mo">${순간}</div>` : ""}
    ${!r.글 && !순간 && App.잠긴글?.(k) ? `<p class="small">잠긴 글이 있어. <button type="button" class="link" data-unlock>비밀번호 넣고 보기</button></p>` : ""}
    ${펼친날.has(k) && !간단 ? 여덟글자(날.y, 날.m, 날.d, 시각쌍(r.시각)) + 근거판(하루글(날.y, 날.m, 날.d)) : ""}
    <div class="do">${간단 ? "" : `<button type="button" class="link" data-unfold="${k}" aria-expanded="${펼친날.has(k)}">${펼친날.has(k) ? "그날 사주 접기" : "그날 사주 보기"}</button>`}<button type="button" class="link" data-write="${k}">고치기</button></div>
  </div>`;
}
function 목록그리기() {
  const 키들 = 기록키들().reverse();
  $("log").innerHTML = 키들.length
    ? `<p class="small">모두 ${키들.length}일</p>${키들.slice(0, 보일수).map((k) => 기록한줄(k)).join("")}${키들.length > 보일수 ? `<button type="button" class="btn line" id="logMore">${키들.length - 보일수}일 더 보기</button>` : ""}`
    : `<p>아직 적은 날이 없어. 오늘부터 시작해도 되고, 기억나는 지난 날을 '다른 날'로 먼저 넣어도 돼.</p>`;
}
function 기록탭() { 날단추그리기(); 태그그리기(); 목록그리기(); }

// ── 달력 ──────────────────────────────────────────────────
const 볼 = { y: 오늘.y, m: 오늘.m, 무엇: "하루", 고른: 오늘.키 };
const 볼값 = (날) => {
  const 예 = 예측하기(날.y, 날.m, 날.d), 축 = 축이름.indexOf(볼.무엇);
  return { 예, p: 볼.무엇 === "하루" ? 예.p : 축 >= 0 ? 축보기(날.y, 날.m, 날.d)[축].p : P.영역별(판, 날.y, 날.m, 날.d).find((x) => x.이름 === 볼.무엇).백분위 };
};
const 별작은 = `<svg class="top5" viewBox="0 0 10 10" aria-hidden="true"><path d="M5 0L6.4 3.6L10 5L6.4 6.4L5 10L3.6 6.4L0 5L3.6 3.6Z" fill="currentColor"/></svg>`;
function 달력탭() {
  const { y, m } = 볼, 끝 = new Date(y, m, 0).getDate(), 앞 = new Date(y, m - 1, 1).getDay(), 하루만 = 볼.무엇 === "하루";
  const 날들 = Array.from({ length: 끝 }, (_, i) => { const 날 = 날로(키로(y, m, i + 1)); return { ...날, ...볼값(날) }; });
  const 칸 = 날들.map((x) => {
    const 세 = Math.abs(x.p - .5) * 2, 꽉 = 세 >= .8, a = .06 + .64 * Math.pow(Math.min(세 / .8, 1), 1.15), g = 간지(M.iljin(x.y, x.m, x.d).이름), 점 = 자리점수(x.p), 쪽 = x.p >= .5 ? "길" : "흉";
    return `<button type="button" class="day${꽉 ? " 꽉" : ""}${x.키 === 오늘.키 ? " today" : ""}" style="--c:var(--${쪽});--k:var(--${쪽}칸);--a:${a.toFixed(2)}" data-day="${x.키}" aria-pressed="${x.키 === 볼.고른}" aria-label="${x.m}월 ${x.d}일 ${g.이름}일, ${하루만 ? "" : 볼.무엇 + " "}${점}점 ${등급이름[L.등급(x.p)]}${기록[x.키] ? `, 내 점수 ${기록[x.키].점수}` : ""}">
      <span class="bg"></span>${x.p >= .95 || x.p < .05 ? 별작은 : ""}<span class="no">${x.d}</span><span class="gz">${g.간}${g.지}</span><span class="kr">${점}</span>
      ${기록[x.키] ? `<span class="rec" style="--n:${Math.max(8, 기록[x.키].점수)}"></span>` : ""}</button>`;
  }).join("");
  // 고를 만한 날: 그 일의 운이 좋은 날 가운데 하루 전체도 너무 나쁘지 않은 날
  // 이번 달을 볼 때는 월말에도 고를 날이 있게 오늘부터 서른 날을 본다.
  const 이번달 = y === 오늘.y && m === 오늘.m, 지난달 = 키로(y, m, 끝) < 오늘.키;
  const 볼날들 = 이번달 ? Array.from({ length: 30 }, (_, i) => { const 날 = 옮긴날(오늘.키, i); return { ...날, ...볼값(날) }; }) : 날들;
  const 고를 = 볼날들.filter((x) => x.p >= .6 && x.예.등급 > 0).sort((a, b) => (b.p + .25 * b.예.p) - (a.p + .25 * a.예.p)).slice(0, 3);
  const 고를제목 = 지난달 ? `${m}월에 ${하루만 ? "" : 축이름.includes(볼.무엇) ? 이가(볼.무엇) + " " : 볼.무엇 + " 운이 "}가장 좋았던 날` : `${이번달 ? "앞으로 30일 가운데" : `${m}월에`} ${하루만 ? "큰일을 둘" : 고를말[볼.무엇]} 날`;
  $("monthPage").innerHTML = `
    <div class="cal-head"><button type="button" data-move="-1" aria-label="앞 달"${y <= 1901 ? " disabled" : ""}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M16 3L7 12L16 21"/></svg></button><h2 class="title">${y}년 ${m}월</h2><button type="button" data-move="1" aria-label="다음 달"${y >= 2099 ? " disabled" : ""}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3L17 12L8 21"/></svg></button></div>
    ${!이번달 ? `<p style="text-align:center"><button type="button" class="link" data-move="0">이번 달로</button></p>` : ""}
    <div class="wants" role="group" aria-label="무엇을 볼까">${["하루", ...축이름, ...P.영역들].map((k) => `<button type="button" data-want="${k}" aria-pressed="${볼.무엇 === k}">${k === "하루" ? "하루 전체" : k}</button>`).join("")}</div>
    <div class="cal">${[...요일글].map((w) => `<span class="w">${w}</span>`).join("")}${앞 ? `<span style="grid-column:span ${앞}"></span>` : ""}${칸}</div>
    <p class="keys"><span><i style="background:var(--길)"></i>좋은 날</span><span><i style="background:var(--흉)"></i>힘든 날</span><span>${별작은.replace('class="top5"', 'width="13" height="13" style="margin-right:7px;vertical-align:-1px"')}올해 손꼽히는 날</span><span><i style="background:var(--내);height:6px;width:22px;vertical-align:3px"></i>내 점수, 길수록 좋음</span></p>
    <section class="detail sec" id="dayDetail" tabindex="-1"></section>
    <section class="sec"><h2 class="title">${고를제목}</h2>
      ${고를.length ? `<ul class="picks">${고를.map((x) => `<li class="g${L.등급(x.p)}"><button type="button" data-day="${x.키}">${딱지로(간지(M.iljin(x.y, x.m, x.d).이름))}<span><b>${x.m}월 ${x.d}일 ${요일글[x.요일]}요일</b>${하루만 ? 하루글(x.y, x.m, x.d).제목 : `하루 전체로는 ${등급이름[x.예.등급]}`}</span><span class="s">${자리점수(x.p)}</span></button></li>`).join("")}</ul>` : `<p>이 달에는 딱 권할 날이 없어. 다음 달을 넘겨 봐.</p>`}
    </section>`;
  자세히그리기();
}
const 고를말 = { 성과: "성과를 낼", 마음: "마음 편히 쉴", 돈: "돈 일을 둘", 일: "직장 일을 둘", 공부: "공부하고 서류 챙길", 표현: "말하고 발표할", 사람: "사람 만날", 연애: "마음을 전할", 몸: "몸을 쓸" };
function 자세히그리기() {
  const el = $("dayDetail"), 키 = 볼.고른, 날 = 키 && 날로(키);
  el.hidden = !날 || 날.y !== 볼.y || 날.m !== 볼.m;
  if (el.hidden) return;
  const 글 = 하루글(날.y, 날.m, 날.d), g = 간지(M.iljin(날.y, 날.m, 날.d).이름), r = 기록[키], 언제 = 키 === 오늘.키 ? "오늘" : "이날";
  el.innerHTML = `<div class="mini g${글.예.등급}">${딱지로(g)}<div><h2 class="title">${날말(날)} ${요일글[날.요일]}요일</h2><p>${g.이름}일, ${음력말(날.y, 날.m, 날.d)}</p><p class="strong" style="color:var(--도글)">${글.예.점수}점 ${등급이름[글.예.등급]}</p></div></div>
    <p class="say">${글.제목}.</p><p>${순위말(글.예)}</p>
    <div class="split">${축판(날.y, 날.m, 날.d, 언제)}</div>
    ${r ? `<div class="slip"><p class="strong">내가 적은 ${언제}</p>${기록한줄(키, true)}</div>` : 키 <= 오늘.키 ? `<button type="button" class="btn line" data-write="${키}">${언제 === "오늘" ? "오늘 적기" : "이날 적기"}</button>` : ""}
    ${의기(글)}${옛달력(글.풀.택일, 언제)}
    <details class="fold"><summary>무엇이 풀리고 무엇이 막혀?</summary><div class="fold-body">${영역줄(글.영역)}</div></details>
    <details class="fold"><summary>왜 ${글.예.점수}점이야?</summary><div class="fold-body">${근거판(글)}</div></details>
    <details class="fold"><summary>${언제}의 여덟 글자</summary><div class="fold-body">${여덟글자(날.y, 날.m, 날.d, 시각쌍(r?.시각))}</div></details>`;
}
function 날보기(키) {
  const 날 = 날로(키);
  볼.고른 = 키; 볼.y = 날.y; 볼.m = 날.m;
  낡음.add("month");
  탭으로("month", { 위로: false });
  $("dayDetail").scrollIntoView({ block: "start" });
}

// ── 맞나 ──────────────────────────────────────────────────
// 수틀은 천간 열 칸, 요일 일곱 줄이다. 열과 일곱은 서로 나누어떨어지지 않아서 일흔 날 동안 모든
// 칸을 꼭 한 번씩 지난다. 다 차면 월요일이라서 나빴던 것과 일진이라서 나빴던 것이 갈린다.
const 꽃수 = ["##.##|#...#|.....|#...#|##.##", "#...#|.#.#.|..#..|.#.#.|#...#", "..#..|.#.#.|#...#|.#.#.|..#..", "..#..|.###.|#####|.###.|..#..", "#.#.#|.###.|#####|.###.|#.#.#"].map((s) => s.split("|").map((r) => [...r]));
function 수틀칸() {
  const 칸 = Array.from({ length: 7 }, () => Array.from({ length: 10 }, () => []));
  for (const k of 기록키들()) { const 날 = 날로(k); 칸[(날.요일 + 6) % 7][M.iljin(날.y, 날.m, 날.d).gan].push(기록[k]); }
  return { 칸, 찬: 칸.flat().filter((x) => x.some((r) => !r.소급)).length };
}
function 수틀() {
  const { 칸, 찬 } = 수틀칸(), S = 31, x0 = 30, y0 = 28;
  let 땀 = "", 구멍 = "";
  칸.forEach((줄, r) => 줄.forEach((들, g) => {
    const x = x0 + g * S, y = y0 + r * S;
    if (!들.length) { for (let i = 0; i < 5; i += 2) for (let j = 0; j < 5; j += 2) 구멍 += `<circle cx="${x + 5.6 + i * 5}" cy="${y + 5.6 + j * 5}" r="1"/>`; return; }
    const 등 = 내등급(들.reduce((a, b) => a + b.점수, 0) / 들.length), 옅 = 들.every((b) => b.소급);
    땀 += `<path class="땀 g${등}" style="stroke:var(--도)" d="${O.십자길(꽃수[등], 5.4, x + 2, y + 2)}" stroke-width="1.7"${옅 ? ' opacity=".5"' : ""}/>`;
  }));
  return { 찬, html: `<svg class="hoop" viewBox="0 0 344 ${y0 + 7 * S + 4}" role="img" aria-label="일흔 칸 가운데 ${찬}칸이 찼어">
    ${[...P.간자].map((c, g) => `<text class="hj" x="${x0 + g * S + S / 2}" y="20" style="fill:var(--${M.GAN_OHAENG[g]}글)">${c}</text>`).join("")}
    ${[..."월화수목금토일"].map((c, r) => `<text x="13" y="${y0 + r * S + S / 2 + 5}">${c}</text>`).join("")}<g class="hole">${구멍}</g>${땀}</svg>` };
}
// 가운데 줄(보통)에서 위로는 좋았던 날, 아래로는 힘들었던 날. 둘이 같은 쪽이면 겹쳐서 보라가 된다.
function 겹친그림() {
  const 키들 = 기록키들().slice(-24), n = 키들.length, W = Math.max(300, $("pages").clientWidth), H = 170, 가 = 82, w = W / Math.max(n, 12);
  const 막 = (v) => { const h = (v - 50) / 50 * 74; return [h >= 0 ? 가 - h : 가, Math.max(2, Math.abs(h))]; };
  const 줄 = 키들.map((k, i) => { const 날 = 날로(k), 예 = 예측하기(날.y, 날.m, 날.d).점수, [a, b] = 막(예), [e, f] = 막(기록[k].점수), x = i * w; return `<rect class="y" x="${(x + w * .1).toFixed(1)}" y="${a.toFixed(1)}" width="${(w * .62).toFixed(1)}" height="${b.toFixed(1)}"/><rect class="n" x="${(x + w * .28).toFixed(1)}" y="${e.toFixed(1)}" width="${(w * .62).toFixed(1)}" height="${f.toFixed(1)}"/>`; }).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H + 22}" role="img" aria-label="최근 ${n}일의 예측과 내 점수">${줄}<path class="axis" d="M0 ${가}H${W}"/><text x="0" y="${H + 16}">${날말(날로(키들[0]))}</text>${n > 5 ? `<text x="${W}" y="${H + 16}" text-anchor="end">${날말(날로(키들[n - 1]))}</text>` : ""}</svg>`;
}
// 앱의 예측과 이론들이 네 성과를 맞히는지, 네 마음을 맞히는지 따로 센다.
function 축맞나() {
  const 키들 = 기록키들().filter((k) => 축답(기록[k]).some(Boolean)), 제목 = `<section class="sec"><h2 class="title">성과와 마음, 따로 맞히나</h2>`;
  if (!키들.length) return `${제목}<p>기록할 때 성과와 마음을 따로 답해 두면 여기서 둘을 따로 맞혀 봐. ${L.판정최소}일쯤 모이면 어느 이론이 네 성과를 맞히고, 어느 이론이 네 마음을 맞히는지 가려 줄게. 지난 기록도 '고치기'로 답을 보탤 수 있어.</p></section>`;
  모델();
  const s = (배움.축성적 ??= L.축채점(판, 키들.map((k) => { const 날 = 날로(k), r = 기록[k]; return { y: 날.y, m: 날.m, d: 날.d, 점수: r.점수, 답: 축답(r), 예: 축보기(날.y, 날.m, 날.d).map((x) => x.z) }; })));
  const 큰말 = { 모름: "아직은 우연과 구별이 안 돼.", 기움: "맞는 쪽으로 기울고 있어.", 뚜렷: "우연이라고 보기 어려울 만큼 맞고 있어.", 거꾸로: "거꾸로 가고 있어." };
  const 칸말 = { 뚜렷: ["맞아", "good"], 기움: ["맞는 쪽", "good"], 모름: ["아직 몰라", ""], 거꾸로: ["거꾸로", "bad"], 모자람: ["아직 적어", ""] };
  const 줄 = s.축.map((x, i) => `<div><dt>${축이름[i]}</dt><dd>${x.말 === "모자람" ? `${x.n}일 답했어. ${L.판정최소 - x.n}일만 더 답하면 첫 답을 볼 수 있어.` : `${x.n}일 답했어. 예측은 ${큰말[x.말]}`}</dd></div>`).join("");
  const 으뜸 = s.축.map((x, i) => {
    const y = [...x.이론].sort((a, b) => b.r - a.r)[0], 누가 = `네 ${은는(축이름[i])} ${이가(P.해석법(y.id).이름)}`;
    return y.말 === "뚜렷" ? `${누가} 제일 잘 맞혔어.` : y.말 === "기움" ? `${누가} 맞는 쪽으로 기우는데, 아직 우연일 수도 있어.` : null;
  }).filter(Boolean);
  const 표 = s.축.some((x) => x.말 !== "모자람") ? `<table class="table"><thead><tr><th>이론</th><th>네 성과</th><th>네 마음</th></tr></thead><tbody>${L.견줄이론.map((id, j) => `<tr><td>${P.해석법(id).이름}</td>${s.축.map((x) => { const [말, 색] = 칸말[x.이론[j].말]; return `<td class="strong ${색}">${말}</td>`; }).join("")}</tr>`).join("")}</tbody></table>
    <p class="small" style="margin-top:8px">'맞아'는 우연으로는 스무 번에 한 번도 나오기 어려울 만큼 맞았다는 뜻이고, '맞는 쪽'은 아직 우연일 수도 있는 만큼이야.</p>
    ${으뜸.length ? `<p style="margin-top:10px">${으뜸.join(" ")}</p>` : ""}` : "";
  const 차 = s.축[1].하루와 - s.축[0].하루와;
  const 따름 = s.둘다 >= 10 ? `<p style="margin-top:12px">네 하루 점수는 ${Math.abs(차) < .15 ? "성과와 마음을 비슷하게 따라가." : 차 > 0 ? "성과보다 마음을 따라가. 마음이 편한 날에 더 높게 줬어." : "마음보다 성과를 따라가. 일이 풀린 날에 더 높게 줬어."} 둘이 두 칸 넘게 갈린 날은 ${s.둘다}일 가운데 ${s.갈린날}일이야.</p>` : "";
  return `${제목}<dl class="facts">${줄}</dl>${표}${따름}</section>`;
}
const 무리말 = { 비겁: "사람 일", 식상: "표현하고 노는 일", 재성: "돈 일", 관성: "직장과 압박", 인성: "공부와 도움", 역마: "이동" };
function 맞나탭() {
  const el = $("checkPage"), n = 기록키들().length, 틀 = 수틀();
  const 틀쪽 = (제목) => `<section class="sec"><h2 class="title">${제목}</h2>
    <p>한 칸이 하루야. 가로는 그날의 천간, 세로는 요일. 일흔 날을 이어 적으면 모든 칸이 꼭 한 번씩 차고, 그때 월요일이라서 나빴던 것과 일진이라서 나빴던 것이 갈려.</p>
    ${틀.html}
    <p class="keys"><span><i style="background:var(--길)"></i>좋았던 날</span><span><i style="background:var(--평)"></i>보통</span><span><i style="background:var(--흉)"></i>힘들었던 날</span></p></section>`;
  if (!n) {
    el.innerHTML = `<h2 class="big-say">하루를 적으면 이 앱의 말이 정말 맞는지 여기서 세어 줄게.</h2><p style="margin-top:10px">아직 적은 날이 없어. 열닷새쯤 모이면 첫 답을 볼 수 있어.</p><button type="button" class="btn" data-write="${오늘.키}">오늘 적기</button>${틀쪽("일흔 칸 수틀")}${견주기판(null)}`;
    return;
  }
  const s = 성적(), 본 = 적용.자동 ? s.맞춤 : s.법[적용.고른], 배 = Math.round(본.맞음 / n * 100), 찍 = Math.round(본.찍기 * 100);
  const 큰말 = {
    모자람: `아직 ${n}일이라 맞는지 말하기는 일러.`, 모름: "아직은 아무렇게나 찍은 것과 구별이 안 돼.",
    기움: "맞는 쪽으로 기울고 있어. 아직 장담은 못 해.", 뚜렷: "우연이라고 보기 어려울 만큼 맞고 있어.", 거꾸로: "거꾸로 가고 있어. 좋다는 날에 힘들고, 힘들다는 날에 좋았어.",
  }[본.말];
  const 덧 = 본.말 === "모자람" ? `${L.판정최소 - n}일만 더 적으면 첫 답을 볼 수 있어.` : s.필요 && 적용.자동 && 본.말 !== "뚜렷" ? `지금만큼 계속 맞는다면 ${s.필요 > 400 ? "1년 넘게" : `${s.필요}일쯤`} 적어야 우연이 아니라고 말할 수 있어.` : "";
  const 달 = 적용.자동 ? 모델().달라진날(오늘.y) : null;
  const 기운 = L.기운별(모델()).filter((x) => x.날).sort((a, b) => b.당긴 - a.당긴), 큰 = Math.max(6, ...기운.map((x) => Math.abs(x.당긴)));
  const 사건 = L.사건별(모델()).filter((x) => x.날 >= 2), 사건합 = 사건.reduce((a, x) => ({ 날: a.날 + x.날, 든: a.든 + x.든, 우연: a.우연 + x.우연 }), { 날: 0, 든: 0, 우연: 0 });
  const 줄 = (이름, v, 색, 글) => `<div class="row"><span>${이름}</span><span class="bar"><i style="--v:${v};--c:${색}"></i></span><b>${글}</b></div>`;
  el.innerHTML = `
    <h2 class="big-say">${큰말}</h2>${덧 ? `<p style="margin-top:8px">${덧}</p>` : ""}
    <div class="odds">${줄("맞은 날", 배, "var(--길)", `${배}%`)}${줄("찍었다면", 찍, "var(--먹2)", `${찍}%`)}</div>
    <p style="margin-top:12px">${n}일 가운데 ${본.맞음}일이 맞고, ${본.엇나감}일은 엇나가고, ${본.정반대}일은 정반대였어. 다섯 단계에서 한 칸 차이까지는 맞은 걸로 쳐. 어느 날의 예측이든 그날 기록은 빼고 셈한 거야.</p>
    <section class="sec"><h2 class="title">예측 위에 네 점수를 겹쳐 찍으면</h2>
      <p>가운데 줄 위는 좋은 날, 아래는 힘든 날이야. 둘이 같은 쪽이면 겹쳐서 보라가 돼.</p>${겹친그림()}
      <p class="keys"><span><i style="background:var(--예측)"></i>예측</span><span><i style="background:var(--내)"></i>내 점수</span></p></section>
    ${축맞나()}
    ${틀쪽(`수틀 일흔 칸 가운데 ${틀.찬}칸`)}
    <section class="sec"><h2 class="title">네 기록이 말하는 반가운 기운</h2>
      <p>그 기운이 든 날에 네가 매긴 점수의 평균이야. 전체 평균은 ${Math.round(모델().평균)}점.${n < 30 ? " 아직 날이 적어서 많이 흔들려." : ""}</p>
      <ul class="tilt">${기운.map((x) => `<li><span class="o" style="background:var(--${x.이름})">${x.이름}</span>${갈래막대(x.당긴 / 큰, 길흉색(x.당긴, 2))}<span class="v"><b class="${x.당긴 >= 2 ? "good" : x.당긴 <= -2 ? "bad" : ""}">${Math.round(x.평균)}점</b>${x.날}일${Math.abs(x.당긴) < 2 ? ", 비슷해" : ""}</span></li>`).join("")}</ul>
      <p class="small" style="margin-top:8px">가운데 줄이 네 평균이고, 오른쪽은 더 좋았던 만큼, 왼쪽은 더 힘들었던 만큼이야.</p></section>
    ${사건.length ? `<section class="sec"><h2 class="title">그 일이 있던 날, 정말 그 기운이 들었나</h2>
      <p>태그를 붙인 날에 그 일을 맡은 십성이 들어 있었는지 셌어. '우연'은 아무 날이나 골랐을 때 나올 수야.</p>
      <table class="table"><thead><tr><th>있었던 일</th><th>적은 날</th><th>기운이 든 날</th><th>우연</th></tr></thead><tbody>${사건.map((x) => `<tr><td>${무리말[x.무리]} <span class="small">${x.무리}</span></td><td>${x.날}일</td><td class="strong">${x.든}일</td><td>${x.우연.toFixed(1)}일</td></tr>`).join("")}</tbody></table>
      <p style="margin-top:12px">다 합치면 ${사건합.날}번 가운데 <b>${사건합.든}번</b>이야. 우연이면 ${Math.round(사건합.우연)}번쯤이고.</p></section>` : ""}
    ${달 ? `<section class="sec"><h2 class="title">기록에서 배운 만큼</h2><p>네 기록 덕분에 올해 ${달.모두}일 가운데 <b>${달.날}일</b>의 등급이 달라졌어. 기록이 쌓일수록 네 쪽으로 더 기울어. 하나를 적을 때마다 바로 배우니까 따로 고를 건 없어.</p></section>` : ""}
    ${견주기판(s)}`;
}
// 어느 이론으로 볼까. 고르지 않아도 되는 것이라 접어 둔다.
function 견주기판(s) {
  const n = s?.n ?? 0, 결과 = (x) => (!x || n < L.판정최소 ? "" : `네 기록에서 ${n}일 중 ${x.맞음}일 맞음, 찍었다면 ${(x.찍기 * n).toFixed(0)}일. ${{ 뚜렷: "뚜렷해", 기움: "맞는 쪽으로 기울어", 모름: "우연과 구별 안 돼", 거꾸로: "거꾸로 가" }[x.말] ?? ""}`);
  const 줄 = (값, 이름, 설명, x, 책) => `<label><input type="radio" name="law" value="${값}"${(적용.자동 ? "맞춤" : 적용.고른) === 값 ? " checked" : ""}><span><b>${이름}</b><p>${설명}</p>${책 ? `<p class="small">${책}</p>` : ""}${결과(x) ? `<p class="res">${결과(x)}</p>` : ""}</span></label>`;
  return `<section class="sec"><h2 class="title">해석법</h2>
    <p>지금은 <b>${적용.자동 ? "맞춤" : P.해석법(적용.고른).이름}</b>${적용.자동 ? "이야. 여러 이론을 합친 '종합'에서 시작해서 네 기록을 따라 조금씩 옮겨 가." : " 하나로만 보고 있어. 맞춤으로 되돌리면 기록에서 다시 배워."}</p>
    <details class="fold"><summary>이론마다 견줘 보기<span>안 골라도 돼. 궁금할 때만 봐</span></summary><div class="fold-body">
      <p class="small">'옛 사례'는 청나라 명리서 《적천수천미》에 실린 322명의 운 857개야. 책이 좋았다 나빴다고 적은 말을 그 이론이 맞히는지 셌어. 동전 던지기가 50%야. 종합은 이 사례를 보며 다듬어서 실제보다 조금 후한 값일 수 있어. '성과'는 벼슬과 재물을, '평안'은 편안함과 병, 상을 말한 운만 센 거야.</p>
      <div class="laws">${줄("맞춤", "맞춤 (추천)", "종합에서 시작해 네 기록이 가리키는 쪽으로 기울어.", s?.맞춤)}${P.해석법들.map((x) => 줄(x.id, x.이름, x.설명, s?.법[x.id], `${x.책}${x.옛 ? `. 옛 사례에서 ${x.옛}% 맞음${x.갈 ? ` (성과 ${x.갈[0]}, 평안 ${x.갈[1]})` : ""}` : ""}`)).join("")}</div>
    </div></details></section>`;
}
function 해석고르기(값) {
  적용 = { ...적용, 자동: 값 === "맞춤", 고른: 값 === "맞춤" ? "종합" : 값, 본모델: 모델번호, 본수: 적용.본수 ?? 기록키들().length };
  쓰기(KEY_적용, 적용);
  배움.축성적 = null;   // 성과와 마음의 예측도 어느 방식으로 보느냐에 따라 달라진다
  낡게(); 앞면그리기(); 맞나탭(); 낡음.delete("check");
  document.querySelector(".laws")?.closest("details").setAttribute("open", "");
  document.querySelector(`.laws input[value="${값}"]`)?.focus();
  알림(값 === "맞춤" ? "맞춤으로 볼게" : `'${P.해석법(값).이름}' 하나로만 볼게`);
}

// ── 배운 것 알리기 ────────────────────────────────────────
// 해석이 바뀌어 지난 날의 예측이 내 점수에 가까워졌으면 어느 날이 어떻게 달라졌는지 띄운다. 멀어진
// 날도 몇 날인지 같이 말한다. 가까워진 날만 보이면 좋아지기만 한 것처럼 읽힌다.
function 배움알리기() {
  if (!나있음() || !적용.자동 || $("modal").open || document.body.matches(".first, .step2")) return;
  const 키들 = 기록키들(), n = 키들.length, 새식 = 적용.본모델 !== 모델번호;
  if (!n) { if (새식) { 적용 = { ...적용, 본모델: 모델번호, 본수: 0 }; 쓰기(KEY_적용, 적용); } return; }
  if (!새식 && n < (적용.본수 ?? 0) + 5) return;
  const 앞모델 = 새식 ? null : L.배우기(판, 배울것([...키들].sort((a, b) => (기록[a].수정시각 ?? "").localeCompare(기록[b].수정시각 ?? "")).slice(0, 적용.본수).sort()));
  const 줄 = 키들.map((k) => {
    const 날 = 날로(k), r = 기록[k], 뒤 = 예측하기(날.y, 날.m, 날.d, 시각쌍(r.시각)).점수;
    const 앞 = 새식 ? (r.모델 === 모델번호 ? null : r.예측) : 자리점수(앞모델.예측(날.y, 날.m, 날.d).백분위);
    return Number.isFinite(앞) ? { k, 날, r, 앞, 뒤, 줄어듦: Math.abs(앞 - r.점수) - Math.abs(뒤 - r.점수) } : null;
  }).filter(Boolean);
  적용 = { ...적용, 본모델: 모델번호, 본수: n };
  쓰기(KEY_적용, 적용);
  const 가까 = 줄.filter((x) => x.줄어듦 >= 5).sort((a, b) => b.줄어듦 - a.줄어듦), 먼 = 줄.filter((x) => x.줄어듦 <= -5).length;
  if (!가까.length) return;
  $("mmTitle").textContent = 새식 ? "해석을 새로 짰어" : "새로 적은 기록을 배웠어";
  $("mmSum").textContent = `${새식 ? "옛 책의 풀이 사례 857개로 이론들을 시험해서, 가장 잘 맞은 방식으로 바꿨어. " : ""}지난 ${줄.length}일을 다시 재 보니 ${가까.length}일은 네 점수에 가까워지고 ${먼}일은 멀어졌어. ${새식 && 먼 >= 가까.length ? "네 기록이 쌓이면 네 쪽으로 기울 거야. " : ""}많이 가까워진 날부터 보여 줄게.`;
  $("mmList").innerHTML = 가까.slice(0, 6).map(({ k, 날, r, 앞, 뒤 }) => {
    const 글 = [(r.영역 ?? []).map((t) => 태그이름[t] ?? t).join(", "), (r.글 ?? "").replace(/\s+/g, " ").slice(0, 60)].filter(Boolean).join(". ");
    return `<div class="moved"><b>${날말(날)} ${M.iljin(날.y, 날.m, 날.d).이름}일</b>${글 ? `<p>${이스케이프(글)}${(r.글 ?? "").length > 60 ? "…" : ""}</p>` : ""}<p>예측이 ${앞}점에서 <b>${뒤}점</b>으로. 내 점수는 <b>${r.점수}점</b></p></div>`;
  }).join("");
  $("modal").showModal();
}

// ── 내 사주 ───────────────────────────────────────────────
const 배속 = { 목: "초록색, 동쪽, 신맛, 나무와 식물", 화: "붉은색, 남쪽, 쓴맛, 빛과 불", 토: "노란색, 가운데, 단맛, 흙과 땅", 금: "흰색, 서쪽, 매운맛, 쇠와 돌", 수: "검푸른색, 북쪽, 짠맛, 물" };
const 세기말 = (v) => (v >= .3 ? "아주 세" : v >= .22 ? "센 편" : v >= .14 ? "알맞아" : v >= .07 ? "약한 편" : "거의 없어");
const 격말 = { 성격: "틀이 제대로 섰어(성격)", "성격이지만 흠이 있어": "틀은 섰는데 흠이 있어(성격)", 파격: "틀이 깨져 있어(파격)", "힘이 약한 격": "틀의 힘은 약해" };
function 사주탭() {
  const 표 = P.용신표(판), 일간 = 원국.raw.day.gan, 풀 = P.풀이(판, 오늘.y, 오늘.m, 오늘.d), 바탕 = P.바탕(판, 오늘.y, 오늘.m, 오늘.d);
  const 기둥 = [["연", 원국.연주], ["월", 원국.월주], ["일", 원국.일주], ["시", 원국.시주]].map(([이름, gz], i) => {
    if (!gz) return `<div class="p"><div class="k">${이름}</div><div>&nbsp;</div><div class="none">모름</div></div>`;
    const g = 간지(gz), 십 = M.sipseongOf(일간, g);
    return `<div class="p"><div class="k">${이름}</div><div class="${i === 2 ? "strong" : ""}">${i === 2 ? "나" : 십.천간}</div>${딱지로(g)}<div>${십.지지}</div><div class="r">${gz}</div><div class="in">${P.속[g.ji].map(([h]) => P.간자[h]).join(" ")}</div><div class="m">${P.운성이름[P.운성(일간, g.ji)]}</div></div>`;
  }).join("");
  const 만나이 = 오늘.y - 나.y - (오늘.m * 100 + 오늘.d < 나.m * 100 + 나.d ? 1 : 0);
  const 격 = 표.격, 대운들 = P.대운들(판), 지금 = M.daeunAt(판.대.목록, M.dayPillars(오늘.y, 오늘.m, 오늘.d).jd);
  const 답 = (들) => (들.length ? 들.map((x) => { const i = P.간자.indexOf(x); return i >= 0 ? `<span class="hz" style="background:var(--${M.GAN_OHAENG[i]})">${x}</span>` : `<span style="background:var(--${x})">${x}</span>`; }).join("") : "<b>없음</b>");
  const 글자수 = P.오행.map(() => 0);
  for (const x of [원국.연주, 원국.월주, 원국.일주, 원국.시주].filter(Boolean)) { const g = 간지(x); 글자수[P.오행.indexOf(g.간색)]++; 글자수[P.오행.indexOf(g.지색)]++; }
  const 반 = P.축반가움(P.하루(판, 오늘.y, 오늘.m, 오늘.d).판).map((x, i) => ({ ...x, v: 풀.반가움[i] })).sort((a, b) => b.v - a.v);
  const 반말 = (v) => (v >= .35 ? "반가워" : v >= .05 ? "조금 반가워" : v > -.05 ? "그냥" : v > -.35 ? "조금 부담" : "부담");
  const 엇갈림 = 반.filter((x) => x.성과 * x.마음 < 0 && Math.min(Math.abs(x.성과), Math.abs(x.마음)) >= .12);
  const 엇말 = 엇갈림.length ? 엇갈림.map((x) => `${은는(x.이름)} ${x.성과 > 0 ? "일에는 반가운데 마음에는 부담이야." : "마음에는 반가운데 일에는 부담이야."}`).join(" ") : "지금은 일에 반가운 기운과 마음에 반가운 기운이 서로 어긋나지 않아.";
  // 성과를 보는 이론과 마음을 보는 이론이 같은 기운을 꼽는지
  const 견 = P.용신견줌(표), 성만 = 견.성과.filter((o) => !견.함께.includes(o)), 맘만 = 견.마음.filter((o) => !견.함께.includes(o));
  const 견말 = {
    같음: `네 사주는 두 쪽의 용신이 같아. 똑같이 ${을를(와과(견.함께))} 반겨. 그래서 일이 풀리는 날에 마음도 같이 편하기 쉽다고 봐.`,
    겹침: `네 사주는 두 쪽이 ${을를(와과(견.함께))} 함께 반겨. ${[성만.length ? `${은는(와과(성만))} 성과 쪽만` : "", 맘만.length ? `${은는(와과(맘만))} 마음 쪽만` : ""].filter(Boolean).join(", ")} 반겨서, 그런 기운이 드는 날에는 일과 마음이 갈리기 쉽다고 봐.`,
    다름: `네 사주는 두 쪽의 용신이 달라. 성과 쪽은 ${을를(와과(견.성과))}, 마음 쪽은 ${을를(와과(견.마음))} 반겨. 그래서 일이 풀리는 날과 마음이 편한 날이 따로 오기 쉽다고 봐.`,
    빔: `네 사주는 성과 쪽에서 딱히 급한 기운이 없고, 마음 쪽은 ${을를(와과(견.마음))} 반겨.`,
  }[견.결];
  const 네이론 = [...P.쪽이론.성과, ...P.쪽이론.마음], 답들 = Object.fromEntries(표.줄.map((x) => [x.id, x.답]));
  const 올해날 = P.한해(판, 오늘.y).성분, 벌어진 = 올해날.filter((s) => { const [a, b] = 축보기(오늘.y, Math.floor(s.md / 100), s.md % 100); return Math.abs(a.점수 - b.점수) >= 벌어짐; }).length;
  // 무작위 사주 420개로 재 보니 이런 날은 한 해의 39%가 가운데고, 넷에 둘은 30%에서 52% 사이였다.
  const 벌몫 = 벌어진 / 올해날.length, 견준말 = 벌몫 <= .3 ? "다른 사주는 보통 140일쯤이니까 적은 편이야." : 벌몫 >= .52 ? "다른 사주는 보통 140일쯤이니까 많은 편이야." : "다른 사주도 보통 140일쯤이야.";
  const 용신줄 = (ids) => `<ul class="gods">${ids.map((id) => 표.줄.find((x) => x.id === id)).map((x) => `<li><div class="q">${P.해석법(x.id).이름}<small>${x.물음}</small></div><div class="a">${답(x.답)}</div><p>${x.까닭}${/[.?]$/.test(x.까닭) ? "" : "."}</p></li>`).join("")}</ul>`;
  const 바탕말 = { 좋음: "좋은", 보통: "보통인", 고단함: "고단한" }, 이번 = 바탕.filter((x) => x.이름 !== "대운").map((x) => `${x.이름 === "세운" ? "올해" : "이달"} ${M.GAN[x.gan]}${M.JI[x.ji]}${x.이름 === "세운" ? "년은" : "월은"} 네게 ${바탕말[x.말]} ${x.이름 === "세운" ? "해" : "달"}`).join("고, ");
  $("mePage").innerHTML = `
    <h2 class="title">너는 ${원국.일간}${원국.일간오행} <span class="brush" style="color:var(--${원국.일간오행}글)">${P.간자[일간]}</span> 일간이야</h2>
    <div class="eight big">${기둥}</div>
    <p class="small" style="margin-top:8px">딱지 위아래가 십성, 그 아래가 읽는 소리, 지지 속에 숨은 천간, 12운성이야.${원국.쌍둥이둘째 ? " 동생이라 시주를 한 칸 뒤로 봤어." : ""}${원국.시모름 ? " 시각을 몰라서 여섯 글자로만 봤어." : ""}</p>
    <section class="sec"><h2 class="title">어느 기운이 세?</h2>
      <ul class="gauge power">${P.오행.map((o, i) => `<li><span class="n" style="color:var(--${o}글)">${o}</span>${막대(Math.round(표.세기[i] * 100), `var(--${o})`, "fifth")}<span class="v"><b>${Math.round(표.세기[i] * 100)}%</b>${세기말(표.세기[i])}<small>${글자수[i] ? `글자 ${글자수[i]}개` : "글자 없음"}</small></span></li>`).join("")}</ul>
      <p class="small" style="margin-top:6px">막대는 네 사주의 힘을 모두 100으로 놓고 다섯 기운이 나눠 가진 몫이야. 태어난 달과 뿌리까지 따지기 때문에 글자 수와는 달라. 세로줄이 20%, 다섯이 똑같이 나눴을 때의 자리야.</p>
      <dl class="facts"><div><dt>네 힘</dt><dd>${표.힘말} (${Math.round(표.힘 * 100)}%). 40에서 50 사이면 알맞은 거야.</dd></div>
        <div><dt>온도</dt><dd>${표.온도말}.</dd></div>
        <div><dt>격</dt><dd>${격.격}이고 ${격말[격.성패] ?? 격.성패}. ${[...격.도움, ...격.구함].map((x) => x + ".").join(" ")} ${격.흠.map((x) => x + ".").join(" ")}</dd></div></dl></section>
    <section class="sec"><h2 class="title">성과의 용신, 마음의 용신</h2>
      <p>${견말}</p>
      <table class="match"><thead><tr><td></td><th colspan="2" scope="colgroup">성과를 보는 이론</th><th colspan="2" scope="colgroup">마음을 보는 이론</th></tr>
        <tr><td></td>${네이론.map((id) => `<th scope="col">${P.해석법(id).이름}</th>`).join("")}</tr></thead>
        <tbody>${P.오행.map((o) => `<tr><th scope="row">${o}</th>${네이론.map((id) => (답들[id].includes(o) ? `<td><span style="background:var(--${o})">용신</span></td>` : "<td><span></span></td>")).join("")}</tr>`).join("")}</tbody></table>
      <p class="small">태어난 여덟 글자만 놓고 이론마다 꼽은 거야. 격국은 성과를, 조후는 마음을 본다고 책에 나오는데 옛 사례로 시험했을 땐 확인되지 않아서, 점수에는 둘 다 조금만 넣어. 그래서 아래 '요즘 네게 반가운 기운'과 다를 수 있어.</p>
      <p style="margin-top:10px">올해 ${올해날.length}일 가운데 성과 점수와 마음 점수가 ${벌어짐}점 이상 벌어지는 날은 <b>${벌어진}일</b>이야. ${견준말} 달력에서 '성과'와 '마음'을 눌러 보면 언제인지 보여.</p></section>
    <section class="sec"><h2 class="title">요즘 네게 반가운 기운</h2>
      <p>용신은 평생 하나로 정해진 게 아니야. 대운과 올해, 이달이 바뀌면 판도 바뀌어. 지금 판에서 반가운 차례야.</p>
      <ul class="tilt two">${반.map((x) => `<li><span class="o" style="background:var(--${x.이름})">${x.이름}</span><div>${축이름.map((k) => `<p><span>${k}</span>${갈래막대(x[k], 길흉색(x[k], .05))}<b class="${x[k] >= .05 ? "good" : x[k] <= -.05 ? "bad" : ""}">${반말(x[k])}</b></p>`).join("")}</div></li>`).join("")}</ul>
      <p style="margin-top:10px">${엇말} 제일 반가운 ${은는(반[0].이름)} 전통으로 ${배속[반[0].이름]}에 짝지어 왔어.</p></section>
    <section class="sec"><h2 class="title">이론마다 용신이 다른 까닭</h2>
      <p>묻는 것이 달라서야. 이 앱은 하나를 고르지 않고, 순환과 억부를 기둥으로 삼아 모두 합쳐서 봐.</p>
      <h3 class="sub">성과를 보는 이론</h3>${용신줄(P.쪽이론.성과)}
      <h3 class="sub">마음을 보는 이론</h3>${용신줄(P.쪽이론.마음)}
      <h3 class="sub">그 밖의 방식</h3>${용신줄(표.줄.map((x) => x.id).filter((id) => !네이론.includes(id)))}</section>
    <section class="sec"><h2 class="title">대운</h2>
      <p>열 해마다 바뀌는 큰 바탕이야. ${지금 ? `만 ${만나이}살인 지금은 ${지금.이름} 대운이고 ${지금.시작.y}년 ${지금.시작.m}월에 들어왔어.` : `만 ${만나이}살, 아직 첫 대운이 들기 전이야.`} ${이번}이야.</p>
      <ol class="decades" tabindex="0" aria-label="대운 열 개">${대운들.map((x) => `<li class="${지금 && x.나이 === 지금.나이 ? "now" : ""} ${x.말 === "좋음" ? "g3" : x.말 === "고단함" ? "g1" : "g2"}"><b>${x.나이}세</b><br>${x.시작.y}년부터${딱지로(간지(x.이름))}${x.십성.천간}<br>${x.십성.지지}<br><b style="color:var(--도글)">${x.말}</b>${x.성과 !== x.마음 ? `<small>성과 ${x.성과}<br>마음 ${x.마음}</small>` : ""}</li>`).join("")}</ol>
      ${대운들.some((x) => x.성과 !== x.마음) ? `<p class="small">성과와 마음이 다르게 온 대운에는 둘을 따로 적었어.</p>` : ""}</section>`;
  const 줄 = document.querySelector(".decades"), 현 = 줄.querySelector(".now");
  if (현) 줄.scrollLeft = 현.offsetLeft - 줄.offsetLeft - 줄.clientWidth / 2 + 현.offsetWidth / 2;
}

// ── 탭 ────────────────────────────────────────────────────
const 탭들 = { today: 오늘탭, write: 기록탭, month: 달력탭, check: 맞나탭, me: 사주탭 };
const 낡음 = new Set(Object.keys(탭들));
let 지금탭 = "today";
const 낡게 = () => Object.keys(탭들).forEach((t) => 낡음.add(t));
const 지금그리기 = () => { if (나있음() && 낡음.delete(지금탭)) 탭들[지금탭](); };
function 다시그리기() { 낡게(); 앞면그리기(); 지금그리기(); }
function 탭으로(t, { 위로 = true, 남김 = true } = {}) {
  if (!탭들[t]) t = "today";
  const 바뀜 = t !== 지금탭;
  // 감췄다 다시 보이면 움직임이 처음부터 되풀이된다. 한 번 봤으면 떼어 낸다.
  if (바뀜) 모두(".찍는중, .쾅").forEach((x) => x.classList.remove("찍는중", "쾅"));
  if (바뀜 && 지금탭 === "write") 쓰던것두기();
  지금탭 = t;
  document.body.dataset.tab = t;
  모두(".page").forEach((p) => { p.hidden = p.dataset.page !== t; });
  모두("#tabs button").forEach((b) => (b.dataset.tab === t ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")));
  지금그리기();
  if (바뀜 && 남김) history.pushState({ 탭: t }, "", t === "today" ? location.pathname + location.search : "#" + t);
  if (바뀜 && 위로) window.scrollTo(0, 0);
}
// 로그인하고 돌아오면 Supabase가 주소 끝의 #을 지우는데, 그것도 여기로 들어온다. 우리가 남긴 표시가
// 있거나 주소가 탭 이름일 때만 따라간다.
window.addEventListener("popstate", (e) => { const t = e.state?.탭 ?? location.hash.slice(1); if (탭들[t]) 탭으로(t, { 남김: false }); });

// ── 생년월일시 받기 ───────────────────────────────────────
// 첫 화면과 '내 정보'가 같은 칸을 쓴다. 날짜·시각은 타자로 받는다. 브라우저 기본 달력은 생년월일을
// 고르려면 수십 년을 넘겨야 해서, 처음 써 본 사람이 불편하다고 했다.
const 생시칸 = (p) => `
  <div class="field"><span class="q" id="${p}CalQ">생일이 양력이야, 음력이야?</span>
    <div class="pick" role="radiogroup" aria-labelledby="${p}CalQ" id="${p}Cal"><button type="button" role="radio" aria-checked="true" data-v="양력">양력</button><button type="button" role="radio" aria-checked="false" data-v="음력">음력</button><button type="button" role="radio" aria-checked="false" data-v="윤달">음력 윤달</button></div></div>
  <div class="field"><label class="q" for="${p}Date">생년월일</label><input type="text" id="${p}Date" data-kind="date" inputmode="numeric" autocomplete="bday" maxlength="10" placeholder="예: 1990-05-15"><output class="read" id="${p}DateRead"></output></div>
  <div class="field"><label class="q" for="${p}Time">태어난 시각</label><input type="text" id="${p}Time" data-kind="time" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="예: 09:30, 오후 3시는 15:00"><output class="read" id="${p}TimeRead"></output>
    <label class="check"><input type="checkbox" id="${p}NoTime"> 시각을 몰라</label></div>
  <div class="field"><span class="q" id="${p}GenderQ">성별 <span class="small">대운이 흐르는 방향을 정해</span></span>
    <div class="pick" role="radiogroup" aria-labelledby="${p}GenderQ" id="${p}Gender"><button type="button" role="radio" aria-checked="true" data-v="여">여</button><button type="button" role="radio" aria-checked="false" data-v="남">남</button></div></div>
  <div class="field"><span class="q" id="${p}TwinQ">쌍둥이야?</span>
    <div class="pick" role="radiogroup" aria-labelledby="${p}TwinQ" id="${p}Twin"><button type="button" role="radio" aria-checked="true" data-v="아님">아니</button><button type="button" role="radio" aria-checked="false" data-v="첫째">응, 먼저<small>형이나 언니</small></button><button type="button" role="radio" aria-checked="false" data-v="둘째">응, 나중<small>동생</small></button></div>
    <p class="small" id="${p}TwinNote" style="margin-top:8px" hidden>동생은 시주를 한 칸 뒤로 봐. 갑자시라면 을축시로. 유파가 갈리는 자리라, 안 맞는다 싶으면 '응, 먼저'로 바꾸면 돼. 시각을 모르면 시주가 없어서 따로 적용되지 않아.</p></div>`;
const 고른값 = (id) => $(id).querySelector('[aria-checked="true"]')?.dataset.v ?? null;
function 고르기(id, v) { 모두("button", $(id)).forEach((b) => b.setAttribute("aria-checked", String(b.dataset.v === v))); }

// 숫자만 쳐도 되고(19900515), 점이나 빗금으로 끊어 쳐도(1990.05.15) 받는다.
function 날짜읽기(글, 역 = "양력") {
  const t = (글 ?? "").trim(), m = t.match(/^(\d{4})\D+(\d{1,2})\D+(\d{1,2})\D*$/) || t.match(/^(\d{4})(\d{2})(\d{2})$/);
  if (!m) return null;
  let [y, mo, d] = m.slice(1).map(Number);
  if (y < 1900 || y > 2100 || mo < 1 || mo > 12 || d < 1 || d > 31) return null;
  if (역 !== "양력") { const 양 = 음력표.양력(y, mo, d, 역 === "윤달"); return 양 && { ...양, 키: 키로(양.y, 양.m, 양.d) }; }
  // 2월 30일처럼 달력에 없는 날은 Date가 다음 달로 넘겨 버리므로 되짚어 거른다.
  const 날 = new Date(y, mo - 1, d);
  return 날.getMonth() === mo - 1 && 날.getDate() === d ? { y, m: mo, d, 키: 키로(y, mo, d) } : null;
}
function 시각읽기(글) {
  const t = (글 ?? "").trim();
  // 930처럼 앞의 0 없이 세 자리로 치는 사람이 많아 그것도 9시 30분으로 읽는다.
  const m = t.match(/^(\d{1,2})\D+(\d{1,2})$/) || t.match(/^(\d{1,2})(\d{2})$/);
  if (!m) return null;
  const [h, mi] = m.slice(1).map(Number);
  return h <= 23 && mi <= 59 ? { h, mi } : null;
}
// 숫자만 치는 동안에는 알아서 끊어 준다. 사용자가 점·빗금으로 직접 끊었거나 제자리가 아닌 곳에서
// 끊었으면(9:30) 손대지 않는다. 쳐 둔 모양을 바꾸면 오히려 헷갈린다.
function 입력다듬기(el) {
  const v = el.value;
  if (el.dataset.kind !== "date") { if (/^\d{4}$/.test(v)) el.value = v.slice(0, 2) + ":" + v.slice(2); return; }
  if (v.endsWith("-") || !/^[\d-]*$/.test(v) || [...v].some((c, i) => c === "-" && ![4, 7].includes(i))) return;
  const d = v.replace(/\D/g, "").slice(0, 8), 새 = d.slice(0, 4) + (d.length > 4 ? "-" + d.slice(4, 6) : "") + (d.length > 6 ? "-" + d.slice(6) : "");
  if (새 !== v) el.value = 새;
}
// 넣은 날짜와 시각을 말로 되읽어 준다. 21:30을 오전 9시 30분으로 잘못 알고 넣는 일을 막으려는 것이다.
function 되읽기(p) {
  const 역 = 고른값(p + "Cal"), 글 = $(p + "Date").value, 날 = 날짜읽기(글, 역), 시 = 시각읽기($(p + "Time").value);
  $(p + "DateRead").textContent = 날 ? (역 === "양력" ? `${음력말(날.y, 날.m, 날.d)}이야` : `양력으로 ${날.y}년 ${날.m}월 ${날.d}일이야`)
    : 역 !== "양력" && /^\d{4}-\d\d-\d\d$/.test(글) ? (역 === "윤달" ? "그해에는 그 윤달이 없어. '음력'으로 골라 봐." : "그해 음력에는 없는 날이야.") : "";
  $(p + "TimeRead").textContent = 시 && !$(p + "NoTime").checked ? `${시각말(시.h, 시.mi)}에 태어났다는 뜻이야` : "";
  $(p + "Time").disabled = $(p + "NoTime").checked;
  $(p + "TwinNote").hidden = 고른값(p + "Twin") !== "둘째";
}
// 시각 칸을 비워 둔 채 저장하면 예전에는 낮 12시로 몰래 채웠다. 그러면 엉뚱한 시주가 잡혀 강약까지
// 틀어진다. 시각을 넣든지 '몰라'를 고르게 한다.
function 생시읽기(p) {
  const 역 = 고른값(p + "Cal"), 날짜글 = $(p + "Date").value, 날 = 날짜읽기(날짜글, 역);
  if (!날짜글.trim()) return { 문제: "생년월일을 넣어줘." };
  if (!날) return { 문제: 역 === "양력" ? "생년월일을 1990-05-15처럼 넣어줘. 숫자만 19900515로 쳐도 돼." : "그해 음력에 없는 날이야. 날짜와 윤달을 다시 봐줘." };
  if (날.키 > 오늘.키) return { 문제: "생년월일이 오늘보다 뒤야. 다시 봐줘." };
  const 시모름 = $(p + "NoTime").checked, 시각글 = $(p + "Time").value, 시 = 시모름 ? { h: 12, mi: 0 } : 시각읽기(시각글);
  if (!시모름 && !시각글.trim()) return { 문제: "태어난 시각을 넣거나 '시각을 몰라'를 체크해줘." };
  if (!시) return { 문제: "시각을 09:30처럼 넣어줘. 오후 3시는 15:00이야." };
  const 쌍 = 고른값(p + "Twin");
  return { 나: { y: 날.y, m: 날.m, d: 날.d, hour: 시.h, minute: 시.mi, 시모름, 성별: 고른값(p + "Gender"), 쌍둥이: 쌍 !== "아님", 순서: 쌍 === "둘째" ? "둘째" : "첫째" } };
}
function 나채우기() {
  고르기("meCal", "양력");
  $("meDate").value = 나있음() ? 키로(나.y, 나.m, 나.d) : "";
  $("meTime").value = `${둘(나.hour)}:${둘(나.minute)}`;
  $("meNoTime").checked = 나.시모름;
  고르기("meGender", 성별로());
  고르기("meTwin", 나.쌍둥이 ? 나.순서 : "아님");
  되읽기("me");
}

// 생년월일시가 정해지면 화면 전체가 그걸 따라 바뀐다. 첫 화면, '내 정보', 동기화, 가져오기가 같이 쓴다.
function 나바뀜() {
  쓰기(KEY_나, 나);
  나채우기();
  원국계산();
  document.body.classList.remove("first");
  $("welcome").hidden = true;
  폼.키 = null;
  폼열기(오늘.키);
  다시그리기();
  App.동기화UI?.();   // 잠금 칸이 첫 화면에서 설정으로 옮겨 간다
}

// ── 붙이기 ────────────────────────────────────────────────
$("wFields").innerHTML = 생시칸("w");
$("meFields").innerHTML = 생시칸("me");
for (const p of ["w", "me"]) {
  const 칸 = $(p + "Fields");
  칸.addEventListener("input", () => 되읽기(p));
  칸.addEventListener("change", () => 되읽기(p));
}
document.addEventListener("input", (e) => { if (e.target.dataset?.kind) 입력다듬기(e.target); }, true);

document.addEventListener("click", (e) => {
  const 눌린 = (고르개) => e.target.closest(고르개);
  let b;
  if ((b = 눌린(".pick button"))) {
    // 순간의 느낌과 성과, 마음은 안 골라도 되므로 같은 칸을 다시 누르면 풀린다.
    const 이미 = b.getAttribute("aria-checked") === "true", 풀림 = 이미 && 눌린(".m-feel, [data-axis]"), 축칸 = 눌린("[data-axis]");
    모두("button", b.parentElement).forEach((x) => x.setAttribute("aria-checked", String(x === b && !풀림)));
    if (축칸) 폼.답[축칸.dataset.axis] = 풀림 ? null : +b.dataset.v;
    if (축칸 || 눌린("#moments")) { 폼.고침 = true; 쓰던것두기(); }
    else if (눌린("#wFields, #meFields")) 되읽기(눌린("#wFields") ? "w" : "me");
  } else if ((b = 눌린("[data-tab]")) && b.tagName === "BUTTON") 탭으로(b.dataset.tab);
  else if ((b = 눌린("[data-write]"))) 적으러(b.dataset.write);
  else if ((b = 눌린("#quickSeals button"))) 적으러(오늘.키, b.dataset.g * 20 + 10);
  else if ((b = 눌린(".hour"))) 시간고르기(b, b.classList.contains("지금") ? "지금" : "");
  else if ((b = 눌린("[data-unfold]"))) { const k = b.dataset.unfold; 펼친날.has(k) ? 펼친날.delete(k) : 펼친날.add(k); 목록그리기(); document.querySelector(`[data-unfold="${k}"]`)?.focus(); }
  else if (눌린("#goAxes")) { $("axes").scrollIntoView({ block: "center" }); $("axBox").querySelector("button").focus({ preventScroll: true }); }
  else if (눌린("[data-lock]")) App.잠금권하기?.();
  else if (눌린("[data-unlock]")) App.잠금풀러?.();
  else if (눌린("#logMore")) { 보일수 += 30; 목록그리기(); }
  else if (눌린("#loadOld")) { 쓰던것.delete(폼.키); 폼.고침 = false; 폼열기(폼.키, true); }
  else if ((b = 눌린("#monthPage .day"))) { 볼.고른 = b.dataset.day; 모두("#monthPage .day").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); 자세히그리기(); }
  else if ((b = 눌린("[data-day]"))) 날보기(b.dataset.day);
  else if ((b = 눌린("[data-move]"))) {
    const n = +b.dataset.move, t = n ? new Date(볼.y, 볼.m - 1 + n, 1) : new Date(오늘.y, 오늘.m - 1, 1);
    볼.y = t.getFullYear(); 볼.m = t.getMonth() + 1;
    if (!n) 볼.고른 = 오늘.키;
    달력탭();
    document.querySelector(`[data-move="${n || 1}"]`)?.focus();
  } else if ((b = 눌린("[data-want]"))) { 볼.무엇 = b.dataset.want; const 옆 = document.querySelector(".wants").scrollLeft; 달력탭(); document.querySelector(".wants").scrollLeft = 옆; document.querySelector(`[data-want="${볼.무엇}"]`).focus(); }
});
document.addEventListener("keydown", (e) => {
  const 시간 = e.target.closest?.(".hour"), 하나 = e.target.closest?.('[role="radio"]');
  if (시간 && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); return 시간고르기(시간, ""); }
  // 여럿 가운데 하나 고르는 칸은 화살표로 옮겨 다닌다
  const 옮김 = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
  if (!하나 || !옮김) return;
  const 들 = 모두('[role="radio"]', 하나.closest('[role="radiogroup"]')), 다음 = 들[(들.indexOf(하나) + 옮김 + 들.length) % 들.length];
  e.preventDefault(); 다음.focus(); 다음.click();
});
document.addEventListener("change", (e) => { if (e.target.name === "law") 해석고르기(e.target.value); });

$("writeDays").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.k !== "다른날") return 폼열기(b.dataset.k, false);
  if (!(폼.다른날 && 폼.고침)) 폼열기(null, true);   // 쓰는 중에 다시 눌러도 지우지 않는다
  $("wrDate").focus();
});
// 숫자를 다 친 때에만 그날로 옮긴다. 2019.3.1처럼 끊어 치는 사람은 칸을 떠날 때 읽는다. 치는 도중의
// 3월 1일과 다 친 3월 14일을 가릴 수 없어서다.
const 친날 = () => { const 날 = 날짜읽기($("wrDate").value); return 날 && 날.키 <= 오늘.키 ? 날.키 : null; };
$("wrDate").addEventListener("input", () => { 입력다듬기($("wrDate")); 날짜고침(/^\d{4}-\d\d-\d\d$/.test($("wrDate").value) ? 친날() : null); });
$("wrDate").addEventListener("change", () => 날짜고침(친날()));
$("wrTime").addEventListener("input", () => { 그날쪽지(); 폼.고침 = true; 쓰던것두기(); });
$("wrSure").addEventListener("change", () => { 폼.고침 = true; 쓰던것두기(); });
// 지난 날은 몇 시였는지 모르는 게 보통이라 시각 칸은 접어 둔다.
$("wrKnowTime").addEventListener("change", () => { $("wrTime").hidden = !$("wrKnowTime").checked; if ($("wrKnowTime").checked) $("wrTime").focus(); 그날쪽지(); 폼.고침 = true; 쓰던것두기(); });
$("rateSeals").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; const g = +b.dataset.g; 폼.점수 = g * 20 + 10; 폼.고침 = true; 점수그리기(); 쓰던것두기(); $("rateSeals").children[g].focus(); });
// 한 번이라도 손을 대야 매긴 것으로 친다. 가운데 놓인 50을 그대로 저장하게 두면 매기지 않은 날이 전부
// '보통'으로 쌓인다. 값이 안 바뀌어도 눌렀다 뗐으면 매긴 것이다. 딱 50을 주고 싶은 날도 있으니까.
// 탭 키로 지나가기만 한 것은 매긴 게 아니다.
["input", "pointerup", "keyup"].forEach((종) => $("rateRange").addEventListener(종, (e) => { if (종 === "keyup" && e.key !== " " && e.key !== "Enter") return; 폼.점수 = +$("rateRange").value; 폼.고침 = true; 점수그리기(); 쓰던것두기(); }));
$("tagBox").addEventListener("click", (e) => {
  const b = e.target.closest(".tag");
  if (!b) return;
  const t = b.dataset.code, 켬 = !폼.태그.has(t);
  켬 ? 폼.태그.add(t) : 폼.태그.delete(t);
  폼.고침 = true;
  모두(`.tag[data-code="${t}"]`, $("tagBox")).forEach((x) => x.setAttribute("aria-pressed", String(켬)));
  쓰던것두기();
});
$("note").addEventListener("input", () => { 폼.고침 = true; 쓰던것두기(); });
$("momentList").addEventListener("input", () => { 폼.고침 = true; 쓰던것두기(); });
$("momentList").addEventListener("click", (e) => { if (!e.target.closest(".m-del")) return; e.target.closest(".moment").remove(); if (!$("momentList").children.length) 순간줄(); 폼.고침 = true; 쓰던것두기(); });
$("momentAdd").addEventListener("click", () => 순간줄().querySelector(".m-time").focus());
$("momentOn").addEventListener("change", () => { $("moments").hidden = !$("momentOn").checked; if ($("momentOn").checked && !$("momentList").children.length) 순간줄().querySelector(".m-time").focus(); 폼.고침 = true; 쓰던것두기(); });
$("save").addEventListener("click", 저장하기);
$("lateGo").addEventListener("click", () => { $("lateNote").hidden = true; 폼열기(어제키); });
$("draftGo").addEventListener("click", () => { const k = 남은초안(); if (k) 폼열기(k); });
$("draftDrop").addEventListener("click", () => { const k = 남은초안(); if (k) { 초안두기(k, null); 쓰던것.delete(k); } 초안쪽지(); });
$("mmClose").addEventListener("click", () => $("modal").close());
$("syncChip").addEventListener("click", () => App.열기(App.칩갈곳?.() ?? "syncBox"));

$("meSave").addEventListener("click", () => {
  const 읽 = 생시읽기("me");
  $("meMsg").textContent = 읽.문제 ?? "";
  if (읽.문제) return;
  나 = 읽.나;
  나바뀜();
  App.나정해짐?.();
  알림(`저장했어. ${[원국.연주, 원국.월주, 원국.일주, 원국.시주].filter(Boolean).join(" ")}`);
});
// 생년월일시를 넣은 바로 그때가 동기화를 권하기 가장 좋은 때다. 나중에 설정을 스스로 찾아 펴는 사람은 드물다.
$("wStart").addEventListener("click", () => {
  const 읽 = 생시읽기("w");
  $("wMsg").textContent = 읽.문제 ?? "";
  if (읽.문제) return;
  나 = 읽.나;
  나바뀜();
  App.나정해짐?.();
  window.scrollTo(0, 0);
  if (App.권할까?.()) { document.body.classList.add("step2"); $("welcomeSync").hidden = false; }
});
$("wsLater").addEventListener("click", () => { document.body.classList.remove("step2"); $("welcomeSync").hidden = true; window.scrollTo(0, 0); });

// 켜 둔 채 자정을 넘기면 어제 화면이 오늘인 척 남는다. 다시 볼 때 날이 바뀌었으면 새로 연다.
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { 쓰던것두기(); return; }
  const t = new Date();
  if (키로(t.getFullYear(), t.getMonth() + 1, t.getDate()) !== 오늘.키) return location.reload();
  if (나있음() && 지금시진() !== 그린시진) { 낡음.add("today"); 지금그리기(); }
});
let 폭 = window.innerWidth, 폭타이머 = null;
window.addEventListener("resize", () => { if (window.innerWidth === 폭) return; 폭 = window.innerWidth; clearTimeout(폭타이머); 폭타이머 = setTimeout(앞면그리기, 160); });

// ── sync.js와 나누는 것 ───────────────────────────────────
const App = window.App = {
  기록, KEY_기록, KEY_나, 기본나, 읽기, 쓰기, 알림, 나있음, 오늘키: 오늘.키, 시각말, 키로,
  get 나() { return 나; }, set 나(v) { 나 = v; },
  나바뀜, 다시그리기, 답떼기, 답얹기,
  // 잠가야 할 글이 있는지. 없으면 비밀번호를 정하라고 재촉하지 않는다.
  잠글글: () => Object.values(기록).some((r) => r.글 || r.순간?.length),
  // 서버에서 기록이 내려왔다. 쓰던 글이 있으면 건드리지 않고, 비어 있으면 새로 온 것으로 채운다.
  기록바뀜() { if (폼.키 && !폼.고침) 폼열기(폼.키, 폼.다른날); 글잠김쪽지(); 다시그리기(); setTimeout(배움알리기, 400); },
  // 설정의 어느 칸을 펴서 데려간다
  열기(id) { 탭으로("me"); $(id).open = true; $(id).scrollIntoView({ block: "start" }); },
};

document.documentElement.style.setProperty("--티끌", `url(${O.티끌()})`);
나채우기();
if (나있음()) {
  원국계산();
  앞면그리기();
  폼열기(오늘.키);
  $("lateNote").hidden = !(켠때.getHours() < 6 && !기록[어제키] && 폼.키 === 오늘.키);
  탭으로(location.hash.slice(1), { 남김: false });
  history.replaceState({ 탭: 지금탭 }, "");
  setTimeout(배움알리기, 1200);
} else {
  document.body.classList.add("first");
  $("welcome").hidden = false;
  앞면그리기();
}
})();
