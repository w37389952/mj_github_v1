/* 일진일기 로그인과 파일 — 카카오 로그인, 일기 잠금, 동기화, 내보내기와 가져오기.
 *
 * 점수·태그·그날의 간지는 그대로 서버에 올린다. 일기 본문은 이 기기에서 잠근 뒤에만 올리고, 푸는
 * 열쇠는 서버에 두지 않는다. 새어 나갔을 때 누구의 무슨 일인지 드러나는 것은 본문뿐이라, 본문만큼은
 * 서버도 운영자도 읽을 수 없게 한다. 생년월일시도 같은 열쇠로 잠가서만 올린다. */
(() => {
"use strict";
const App = window.App, $ = (id) => document.getElementById(id);
const { 기록, 읽기, 쓰기, 알림, 나있음 } = App;
const 둘 = (n) => String(n).padStart(2, "0");
const 까닭 = (e) => e?.message ?? String(e);
// 잘 된 일까지 빨갛게 쓰면 무엇이 잘못된 줄 안다. 고쳐야 할 것(탓)만 빨갛게 쓴다.
const 말하기 = (id, 글, 탓 = false) => { $(id).textContent = 글; $(id).classList.toggle("bad", 탓); };

// 로그인이 실패하면 Supabase는 에러를 주소에 실어 돌려보낸다. 그걸 화면에 띄우지 않으면 사용자에게는
// 아무 일도 없었던 것처럼 보이므로, SDK가 주소를 치우기 전에 먼저 읽어 둔다.
const 로그인에러 = (() => {
  const q = new URLSearchParams(location.search), h = new URLSearchParams(location.hash.replace(/^#/, ""));
  const 뭐 = (k) => q.get(k) ?? h.get(k), 설명 = 뭐("error_description"), 코드 = 뭐("error_code") ?? 뭐("error");
  if (!설명 && !코드) return null;
  // 읽었으면 주소에서 지운다. 남겨 두면 새로고침할 때마다 지난 실패가 되살아나 방금 다시 한 시도가
  // 실패한 것처럼 보인다.
  history.replaceState(history.state, "", location.pathname);
  return [코드, 설명].filter(Boolean).join(", ");
})();

const 설정 = window.ILJIN_CONFIG ?? {};
const 동기화켜짐 = Boolean(설정.SUPABASE_URL && 설정.SUPABASE_ANON_KEY && window.supabase);
const sb = 동기화켜짐 ? window.supabase.createClient(설정.SUPABASE_URL, 설정.SUPABASE_ANON_KEY) : null;
let 세션 = null;

// ── 일기 잠금 ─────────────────────────────────────────────
// 글을 잠그는 데이터 열쇠는 사용자마다 하나다. 그 열쇠를 다시 두 번 잠가 서버에 둔다. 한 번은 일기
// 비밀번호로, 한 번은 복구 코드로. 서버는 비밀번호도 복구 코드도 받지 않으므로 어느 쪽도 풀 수 없다.
//
// 비밀번호를 잊으면 복구 코드로 데이터 열쇠를 꺼내 새 비밀번호로 다시 잠근다. 데이터 열쇠 자체는
// 바뀌지 않으므로 이미 올린 글을 다시 잠글 필요가 없다.
//
// 풀린 열쇠는 이 기기에 둔다. 이 기기에는 어차피 글 원문이 그대로 있으므로 열쇠를 곁에 둔다고 새로
// 드러나는 것은 없고, 올 때마다 비밀번호를 묻지 않아도 된다.
const KEY_열쇠 = "iljin:dk";
let 데이터열쇠 = null;   // 글을 잠그고 푸는 열쇠
let 잠긴날 = new Set();   // 서버에 잠긴 글이 있는데 이 기기에는 열쇠가 없는 날
let 열쇠원본 = null;     // 비밀번호·복구 코드로 다시 잠글 때 쓰는 32바이트
let 금고 = null;         // 서버의 vault 한 줄
let 금고읽음 = false, 금고못읽음 = false;

const 글바이트 = (s) => new TextEncoder().encode(s);
const 난수 = (n) => crypto.getRandomValues(new Uint8Array(n));
function b64(buf) {
  const u = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000));
  return btoa(s);
}
const b64풀기 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

// 비밀번호에서 열쇠를 뽑는다. 60만 번 되풀이하는 것은 서버의 잠긴 열쇠가 새더라도 비밀번호를 하나씩
// 대어 보는 공격이 한없이 느려지게 하려는 것이다.
async function 비번열쇠(비번, 소금, 횟수 = 600000) {
  const 바탕 = await crypto.subtle.importKey("raw", 글바이트(비번), "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt: 소금, iterations: 횟수, hash: "SHA-256" },
    바탕, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
}
async function 잠그기(열쇠, 바이트) {
  const iv = 난수(12);
  const 봉투 = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, 열쇠, 바이트);
  return b64(iv) + "." + b64(봉투);
}
// 열쇠가 틀리면 AES-GCM이 스스로 알아채고 던진다. 비밀번호가 맞는지는 이것으로 가린다.
async function 풀기(열쇠, 문자열) {
  const [iv, 봉투] = 문자열.split(".");
  return new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: b64풀기(iv) }, 열쇠, b64풀기(봉투)));
}
const 데이터열쇠로 = (원본) => crypto.subtle.importKey("raw", 원본, "AES-GCM", false, ["encrypt", "decrypt"]);

// 복구 코드는 헷갈리는 글자(0·O·1·I·L·U)를 뺀 30자 가운데 20자를 뽑는다. 약 98비트라 하나씩 대어
// 보아서는 찾을 수 없다. 240 이상은 버려 글자마다 뽑힐 확률을 고르게 한다.
const 코드글자 = "23456789ABCDEFGHJKMNPQRSTVWXYZ";
function 복구코드만들기() {
  const 뽑은 = [];
  while (뽑은.length < 20) {
    for (const b of 난수(32)) if (b < 240 && 뽑은.length < 20) 뽑은.push(코드글자[b % 30]);
  }
  return 뽑은.join("").match(/.{4}/g).join("-");
}
const 코드다듬기 = (s) => s.toUpperCase().replace(/[^0-9A-Z]/g, "");

async function 비번자물쇠(비번, 원본) {
  const 소금 = 난수(16);
  return { salt_p: b64(소금), wrap_p: await 잠그기(await 비번열쇠(비번, 소금), 원본) };
}
async function 코드자물쇠(코드, 원본) {
  const 소금 = 난수(16);
  return { salt_r: b64(소금), wrap_r: await 잠그기(await 비번열쇠(코드다듬기(코드), 소금, 200000), 원본) };
}

async function 열쇠쥐기(원본) {
  열쇠원본 = 원본;
  데이터열쇠 = await 데이터열쇠로(원본);
  쓰기(KEY_열쇠, { uid: 세션.user.id, k: b64(원본) });
}
// 다른 카카오 계정의 열쇠를 잘못 집지 않도록, 둘 때 함께 적은 사용자와 맞을 때만 쓴다.
async function 열쇠불러오기() {
  const 둔것 = 읽기(KEY_열쇠, null);
  if (!둔것 || 둔것.uid !== 세션?.user.id) { 데이터열쇠 = null; 열쇠원본 = null; return; }
  열쇠원본 = b64풀기(둔것.k);
  데이터열쇠 = await 데이터열쇠로(열쇠원본);
}

async function 잠금만들기(비번) {
  const 원본 = 난수(32), 코드 = 복구코드만들기();
  const 줄 = { user_id: 세션.user.id, ...(await 비번자물쇠(비번, 원본)), ...(await 코드자물쇠(코드, 원본)) };
  const { data, error } = await sb.from("vault").insert(줄).select().single();
  if (error) throw error;
  금고 = data;
  await 열쇠쥐기(원본);
  return 코드;
}
async function 금고고치기(바꿀것) {
  const { data, error } = await sb.from("vault")
    .update({ ...바꿀것, updated_at: new Date().toISOString() })
    .eq("user_id", 세션.user.id).select().single();
  if (error) throw error;
  금고 = data;
}
async function 비번으로열기(비번) {
  await 열쇠쥐기(await 풀기(await 비번열쇠(비번, b64풀기(금고.salt_p)), 금고.wrap_p));
}
async function 코드로열기(코드, 새비번) {
  const 원본 = await 풀기(await 비번열쇠(코드다듬기(코드), b64풀기(금고.salt_r), 200000), 금고.wrap_r);
  await 열쇠쥐기(원본);
  await 금고고치기(await 비번자물쇠(새비번, 원본));
}

const 글잠그기 = (글) => 잠그기(데이터열쇠, 글바이트(글));
async function 글풀기(문자열) {
  try { return new TextDecoder().decode(await 풀기(데이터열쇠, 문자열)); } catch { return null; }
}

// ── 생년월일시 ────────────────────────────────────────────
// 생년월일시도 일기와 같은 열쇠로 잠가 금고에 둔다. 새 기기에서 잠금을 풀면 따라온다.
//
// 이 기기에 이미 있는데 서버 것과 다르면 어느 쪽도 몰래 덮지 않는다. 예전에는 이 기기 것을 말없이
// 믿었는데, 그러면 서버에 틀린 값이 남아 있어도 아무도 모르고, 새 브라우저(카톡에서 연 링크 같은)에서
// 열 때마다 그 틀린 값이 따라 나왔다. 이제는 둘을 나란히 보여 주고 사용자가 고르게 한다. 고른 쪽이
// 서버로 가서 모든 기기가 같아진다.
async function 나올리기() {
  if (!sb || !세션 || !데이터열쇠 || !금고 || !나있음()) return;
  try { await 금고고치기({ me_cipher: await 글잠그기(JSON.stringify(App.나)) }); } catch {}
}
const 나칸들 = Object.keys(App.기본나);
const 같은나 = (a, b) => 나칸들.every((k) => a[k] === b[k]);
// 밖에서 들어온 생년월일시에서 아는 칸만 뽑는다. 숫자여야 할 칸이 숫자가 아니면 받지 않는다.
function 나다듬기(n) {
  if (!n || typeof n !== "object") return null;
  const 합 = { ...App.기본나, ...n };
  if (![합.y, 합.m, 합.d, 합.hour, 합.minute].every(Number.isInteger)) return null;
  return {
    y: 합.y, m: 합.m, d: 합.d, hour: 합.hour, minute: 합.minute, 시모름: 합.시모름 === true,
    성별: 합.성별 === "남" ? "남" : "여", 쌍둥이: 합.쌍둥이 === true, 순서: 합.순서 === "둘째" ? "둘째" : "첫째",
  };
}
const 생시말 = (n) => `${n.y}-${둘(n.m)}-${둘(n.d)}, ${n.시모름 ? "시각 모름" : `${둘(n.hour)}:${둘(n.minute)} (${App.시각말(n.hour, n.minute)})`}, ${n.성별}${n.쌍둥이 ? `, 쌍둥이 ${n.순서 === "둘째" ? "동생" : "언니나 형"}` : ""}`;
let 서버나 = null;
function 나다름보이기() {
  $("meConflict").hidden = !서버나;
  칩그리기();
  if (!서버나) return;
  $("meKeepLocal").textContent = `이 기기: ${생시말(App.나)}`;
  $("meTakeServer").textContent = `다른 기기에서 저장한 것: ${생시말(서버나)}`;
  $("meBox").open = true;
}
async function 나받기() {
  if (!데이터열쇠 || !금고?.me_cipher) return;
  const 글 = await 글풀기(금고.me_cipher);
  if (!글) return;
  let 받은 = null;
  try { 받은 = 나다듬기(JSON.parse(글)); } catch {}
  if (!받은) return;
  if (나있음()) {
    서버나 = 같은나(App.나, 받은) ? null : 받은;
    나다름보이기();
    if (서버나) 알림("기기마다 생년월일시가 달라. 위의 '생년월일시 고르기'를 눌러줘.");
    return;
  }
  App.나 = 받은;
  App.나바뀜();
  알림(`다른 기기에서 저장한 생년월일시를 불러왔어. ${생시말(받은)}`);
}
$("meKeepLocal").addEventListener("click", async () => {
  서버나 = null;
  나다름보이기();
  await 나올리기();
  알림("이 기기 것으로 모든 기기를 맞췄어");
});
$("meTakeServer").addEventListener("click", () => {
  App.나 = 서버나;
  App.나바뀜();
  App.나정해짐();
  알림("다른 기기에서 저장한 것으로 바꿨어");
});
// 잠금이 열린 직후마다 부른다. 서버에 있으면 받고, 없으면 이 기기 것을 올린다.
async function 나맞추기() {
  await 나받기();
  if (!금고?.me_cipher) await 나올리기();
}

// ── 잠금 칸 ───────────────────────────────────────────────
const 금고칸들 = ["vaultSetup", "vaultCode", "vaultUnlock", "vaultRecover", "vaultReady"];
let 보인칸 = null;
function 금고그리기(보일칸) {
  보인칸 = 보일칸;
  for (const id of 금고칸들) $(id).hidden = id !== 보일칸;
  동기화UI();
}
const 금고말 = (글, 탓) => 말하기("vaultMsg", 글, 탓);

async function 금고확인() {
  금고말("");
  await 열쇠불러오기();
  const { data, error } = await sb.from("vault").select("*").maybeSingle();
  if (error) {
    금고못읽음 = true;
    금고그리기(null);
    금고말(/vault|relation|schema/i.test(error.message)
      ? "일기 잠금용 표가 아직 없어. Supabase에서 supabase.sql을 다시 한 번 실행해줘."
      : "잠금 상태를 못 읽었어. " + error.message, true);
    return;
  }
  금고 = data;
  금고읽음 = true;
  금고그리기(!금고 ? "vaultSetup" : 데이터열쇠 ? "vaultReady" : "vaultUnlock");
  if (데이터열쇠) await 나맞추기();
}

// ── 서버와 주고받는 모양 ──────────────────────────────────
// 서버에 올릴 모양. 글은 잠근 채로만 싣는다.
//
// 열쇠가 없는 기기에서는 글 칸을 아예 빼서, 다른 기기가 올려 둔 잠긴 글을 지우지 않게 한다. 이 기기의
// 글이 비어 있을 때도 같다. 빈 글은 남의 글을 지우지 않는다. 서버글을 넘기면 빈 글 자리에 그것을
// 그대로 되실어, 한꺼번에 올리는 줄들이 모두 같은 칸을 갖게 한다. 칸이 들쭉날쭉하면 서버가 한꺼번에
// 받지 않는다.
async function 서버모양(날짜, r, 서버글, 서버순간) {
  const 줄 = {
    date: 날짜,
    score: r.점수,
    areas: App.답얹기(r),   // 태그 뒤에 성과와 마음의 답을 '성과=4'처럼 얹는다
    iljin: r.일진 ?? null,
    gan_ohaeng: r.천간오행 ?? null,
    ji_ohaeng: r.지지오행 ?? null,
    sip_gan: r.십성?.천간 ?? null,
    sip_ji: r.십성?.지지 ?? null,
    predicted: r.예측 ?? null,
    weekday: r.요일 ?? null,
    retro: r.소급 === true,
    certainty: r.확실성 ?? null,
    updated_at: r.수정시각 ?? new Date().toISOString(),
  };
  if (시각칸있음) 줄.event_time = r.시각 ?? null;
  if (데이터열쇠) {
    if (r.글) 줄.note_cipher = await 글잠그기(r.글);
    else if (서버글 !== undefined) 줄.note_cipher = 서버글;
    // 특정 시각에 있었던 일도 글이라 같은 열쇠로 잠근다. 빈 것은 남의 것을 지우지 않는다.
    if (순간칸있음) {
      if (r.순간?.length) 줄.moments_cipher = await 글잠그기(JSON.stringify(r.순간));
      else if (서버순간 !== undefined) 줄.moments_cipher = 서버순간;
    }
  }
  return 줄;
}

// 서버에서 내려온 줄을 이 기기의 모양으로 되돌린다. 글은 따로 푼다.
const 로컬모양 = (s) => ({
  점수: s.score,
  ...App.답떼기(s.areas),   // 영역, 성과, 마음
  일진: s.iljin,
  천간오행: s.gan_ohaeng,
  지지오행: s.ji_ohaeng,
  십성: { 천간: s.sip_gan, 지지: s.sip_ji },
  예측: s.predicted,
  요일: s.weekday,
  소급: s.retro,
  확실성: s.certainty,
  수정시각: s.updated_at,
  ...("event_time" in s ? { 시각: s.event_time } : {}),
});

// 서버 표에 '그 일이 있었던 시각' 칸이 있는지. supabase.sql을 다시 돌리기 전에는 없다. 없는 칸을 실어
// 보내면 동기화 전체가 실패하므로, 있을 때만 싣는다. 없으면 시각은 이 기기에만 남는다. '특정 시각에
// 있었던 일' 칸(moments_cipher)도 같은 식이다.
let 시각칸있음 = false, 순간칸있음 = false, 시각칸확인됨 = false;
async function 시각칸확인() {
  if (시각칸확인됨 || !sb) return;
  const [시각답, 순간답] = await Promise.all([
    sb.from("records").select("event_time").limit(1),
    sb.from("records").select("moments_cipher").limit(1),
  ]);
  시각칸있음 = !시각답.error;
  순간칸있음 = !순간답.error;
  시각칸확인됨 = true;
}

// ── 로그인 상태 보이기 ────────────────────────────────────
let 상태 = "";   // 동기화가 지금 어디까지 갔는지: "" | 하는중 | 됨 | 못함
// 맨 위 오른쪽의 한마디. 지금 할 일이 있으면 그 일을, 없으면 어디에 저장되는지를 말한다.
function 칩그리기() {
  $("syncChip").textContent = !세션 ? "이 기기에만 저장 중"
    : 서버나 ? "생년월일시 고르기"
    : 보인칸 === "vaultUnlock" || 보인칸 === "vaultRecover" ? "일기 잠금 풀기"
    : 보인칸 === "vaultSetup" && App.잠글글() ? "일기 잠금 만들기"
    : 상태 === "하는중" ? "동기화하는 중" : 상태 === "못함" ? "동기화 못 했어" : "서버에도 저장 중";
}
// 첫 화면에서 할 일은 하나만 보인다. 쓰던 사람이 새 브라우저로 들어왔으면 비밀번호 한 칸, 처음 온 사람이면
// 생년월일시다. 예전에는 둘을 한 화면에 늘어놓아서, 쓰던 사람도 생년월일시부터 다시 넣어야 하는 줄 알았다.
// 비밀번호 없이도 생년월일시만 다시 넣으면 들어갈 수 있다. 그 칸은 접어서 아래에 둔다.
function 첫화면그리기() {
  const 처음 = !나있음(), 풀것 = 처음 && Boolean(세션 && 금고 && !데이터열쇠), 보는중 = 처음 && Boolean(세션 && !금고읽음 && !금고못읽음);
  document.body.classList.toggle("back", 풀것);
  $("wBack").hidden = !풀것;
  $("wNewFold").hidden = !풀것;
  $("wNewHome").hidden = 보는중;
  $("wLoginBox").hidden = $("wHave").hidden = !동기화켜짐 || Boolean(세션);
  $("wWait").hidden = !처음 || !세션 || 풀것;
  $("wWait").textContent = 보는중 ? "로그인됐어. 저장해 둔 것이 있는지 보고 있어."
    : 금고못읽음 ? "로그인은 됐는데 저장해 둔 것을 못 읽었어. 새로 고쳐 보거나, 생년월일시를 넣고 시작해도 돼."
    : "로그인됐어. 저장해 둔 생년월일시는 없네. 넣고 시작해줘.";
  const 집 = $(풀것 ? "wNewFoldBody" : "wNewHome");
  if ($("wNew").parentElement !== 집) 집.append($("wNew"));
}
function 동기화UI() {
  첫화면그리기();
  자리옮기기();
  // 첫 화면에서는 풀어야 할 잠금이 있을 때만 보인다. 생년월일시를 넣고 들어온 뒤에는 늘 보여야 하므로
  // 잠금 상태가 바뀔 때뿐 아니라 화면을 다시 그릴 때마다 따진다.
  $("vaultBox").hidden = !세션 || (!나있음() && (!금고 || 보인칸 === "vaultReady"));

  $("syncMeta").textContent = !동기화켜짐 ? "꺼짐. 이 기기에만 저장 중" : 세션 ? "카카오 로그인됨. 서버에도 저장 중" : "로그인 안 함. 이 기기에만 저장 중";
  $("syncHint").textContent = !동기화켜짐 ? "config.js에 Supabase 주소와 anon 키를 넣으면 켜져. 지금은 이 브라우저 안에만 기록이 남아."
    : 세션 ? "로그인되어 있어. 기록할 때마다 서버에 함께 올라가."
    : "로그인하면 기록이 서버에도 남아서 기기를 바꿔도 이어져. 일기 글과 생년월일시는 이 기기에서 잠근 뒤에만 올라가니까 서버도 운영자도 읽지 못해.";
  $("syncLogin").hidden = !동기화켜짐 || Boolean(세션);
  $("syncActions").hidden = !세션;
  칩그리기();
}
// 잠금 칸과 가져오기 칸은 첫 화면에서도 쓴다. 똑같은 칸을 두 벌 만들지 않고 자리만 옮긴다.
function 자리옮기기() {
  for (const [것, 첫집, 집] of [["vaultBox", "wVault", "vaultHome"], ["impPart", "wImp", "impHome"]]) {
    const 갈곳 = $(나있음() ? 집 : 첫집);
    if ($(것).parentElement !== 갈곳) 갈곳.append($(것));
  }
}

// 열쇠 없이 쓴 글(열쇠없이)은 서버에 잠긴 글이 있는 줄 모르고 쓴 것일 수 있다. 비밀번호를 넣어 둘이 만나면
// 새것으로 덮지 않고 이어 붙인다. 일기는 한쪽이라도 말없이 사라지면 안 된다.
async function 이어붙이기(r, s) {
  const 답 = {}, 글 = s.note_cipher ? await 글풀기(s.note_cipher) : null, 내글 = r.글 ?? "";
  if (글 && 글 !== 내글 && !내글.includes(글)) 답.글 = !내글 || 글.includes(내글) ? 글 : `${글}\n\n${내글}`;
  let 순간 = null;
  try { 순간 = s.moments_cipher ? JSON.parse(await 글풀기(s.moments_cipher)) : null; } catch {}
  if (Array.isArray(순간) && 순간.length) {
    const 있던 = new Set((r.순간 ?? []).map((x) => JSON.stringify(x))), 새 = 순간.filter((x) => !있던.has(JSON.stringify(x)));
    if (새.length) 답.순간 = [...(r.순간 ?? []), ...새].sort((a, b) => (a.시각 < b.시각 ? -1 : a.시각 > b.시각 ? 1 : 0));
  }
  return 답;
}

// ── 동기화 ────────────────────────────────────────────────
// 양쪽을 맞춘다. 같은 날짜가 겹치면 수정시각이 새것인 쪽을 쓴다.
async function 동기화() {
  if (!sb || !세션) return;
  상태 = "하는중"; 칩그리기();
  말하기("syncMsg", "동기화하는 중이야.");
  try {
    await 시각칸확인();
    const { data, error } = await sb.from("records").select("*");
    if (error) throw error;

    const 서버맵 = Object.fromEntries((data ?? []).map((r) => [r.date, r]));
    const 새것 = (a, b) => new Date(a ?? 0) > new Date(b ?? 0);

    // 열쇠 없이 들어온 기기에서는 글이 안 보인다. 사라진 줄 알지 않게 어느 날에 잠긴 글이 있는지 적어 둔다.
    const 잠김 = new Set(데이터열쇠 ? [] : (data ?? []).filter((s) => s.note_cipher || s.moments_cipher).map((s) => s.date));
    const 잠김바뀜 = 잠김.size !== 잠긴날.size;
    잠긴날 = 잠김;

    let 내림 = 0;
    for (const s of data ?? []) {
      const r = 기록[s.date];
      const 서버가새것 = !r || 새것(s.updated_at, r.수정시각);
      if (서버가새것) {
        기록[s.date] = { ...(r ?? {}), ...로컬모양(s) };
        내림++;
      }
      if (데이터열쇠 && 기록[s.date].열쇠없이) {
        const 합친 = await 이어붙이기(기록[s.date], s);
        if (Object.keys(합친).length) { Object.assign(기록[s.date], 합친, { 수정시각: new Date().toISOString() }); 내림++; }
        delete 기록[s.date].열쇠없이;
        continue;
      }
      // 잠긴 글은 풀 수 있을 때만 받는다. 서버 쪽이 새것이거나 이 기기의 글이 비어 있을 때.
      // 서버에 글이 없으면 이 기기의 글을 그대로 둔다.
      if (s.note_cipher && 데이터열쇠 && (서버가새것 || !기록[s.date].글)) {
        const 글 = await 글풀기(s.note_cipher);
        if (글 !== null && 글 !== 기록[s.date].글) {
          기록[s.date].글 = 글;
          if (!서버가새것) 내림++;
        }
      }
      if (s.moments_cipher && 데이터열쇠 && (서버가새것 || !기록[s.date].순간?.length)) {
        const 풀린 = await 글풀기(s.moments_cipher);
        try {
          const 순간 = 풀린 === null ? null : JSON.parse(풀린);
          if (Array.isArray(순간)) 기록[s.date].순간 = 순간;
        } catch {}
      }
    }

    // 이 기기 쪽이 새것이면 올린다. 서버에 글만 빠져 있는 줄도 올린다. 잠금을 처음 만들었거나 열쇠
    // 없이 쓰던 기기가 이제 열쇠를 얻은 경우다.
    const 올릴것 = [];
    for (const [날짜, r] of Object.entries(기록)) {
      if (데이터열쇠) delete r.열쇠없이;
      const s = 서버맵[날짜];
      const 새로 = !s || 새것(r.수정시각, s.updated_at);
      const 글만빠짐 = Boolean(데이터열쇠 && r.글 && s && !s.note_cipher);
      const 순간만빠짐 = Boolean(데이터열쇠 && 순간칸있음 && r.순간?.length && s && !s.moments_cipher);
      if (새로 || 글만빠짐 || 순간만빠짐) {
        올릴것.push({
          ...(await 서버모양(날짜, r, s ? s.note_cipher ?? null : null, s ? s.moments_cipher ?? null : null)),
          user_id: 세션.user.id,
        });
      }
    }
    if (올릴것.length) {
      const { error: e2 } = await sb.from("records").upsert(올릴것);
      if (e2) throw e2;
    }

    쓰기(App.KEY_기록, 기록);
    if (내림 || 잠김바뀜) App.기록바뀜();
    상태 = "됨";
    말하기("syncMsg", `${올릴것.length}개를 서버로 보내고 ${내림}개를 받아 왔어. 이 기기에는 ${Object.keys(기록).length}일 치가 있어.`);
  } catch (e) {
    상태 = "못함";
    말하기("syncMsg", "동기화하지 못했어. " + 까닭(e), true);
  }
  칩그리기();
}

// 기록할 때마다 그 한 줄만 조용히 올린다. 실패해도 이 기기의 기록은 그대로 남으므로 화면을 막지
// 않는다. 다음 '지금 동기화'에서 따라잡는다.
async function 서버로밀기(날짜) {
  if (!sb || !세션 || !기록[날짜]) return;
  try {
    await 시각칸확인();
    const { error } = await sb.from("records").upsert({ ...(await 서버모양(날짜, 기록[날짜])), user_id: 세션.user.id });
    상태 = error ? "못함" : "됨";
  } catch { 상태 = "못함"; }
  칩그리기();
}

// ── 로그인 ────────────────────────────────────────────────
// 카카오에 다녀오면 페이지가 처음부터 다시 열린다. 첫 화면에서 로그인했다는 표시를 남겨 두었다가,
// 돌아왔을 때 다른 기기에서 잠가 둔 글이 있으면 바로 풀 수 있게 잇는다.
const KEY_로그인뒤 = "iljin:after-login";
const 표시지우기 = () => { try { localStorage.removeItem(KEY_로그인뒤); } catch {} };
async function 로그인(어디) {
  $(어디).textContent = "";
  const { error } = await sb.auth.signInWithOAuth({ provider: "kakao", options: { redirectTo: location.href.split("#")[0] } });
  if (error) 로그인못함(어디, "로그인을 시작하지 못했어. " + error.message);
}
// 첫 화면에서는 말이 나오는 자리가 화면 아래라 못 보고 지나칠 수 있다. 눈에 띄는 쪽지로도 알린다.
function 로그인못함(어디, 글) {
  말하기(어디, 글, true);
  if (!나있음()) 알림("로그인이 안 됐어. 까닭은 아래에 적어 뒀어");
}
$("syncLogin").addEventListener("click", () => 로그인("syncMsg"));
$("wLogin").addEventListener("click", () => 로그인("wLoginMsg"));
$("wGoLogin").addEventListener("click", () => 로그인("wLoginMsg"));
$("wsLogin").addEventListener("click", () => { 쓰기(KEY_로그인뒤, "lock"); 로그인("wsMsg"); });
$("syncNow").addEventListener("click", 동기화);
$("syncOut").addEventListener("click", async () => {
  await sb.auth.signOut();
  세션 = null; 데이터열쇠 = null; 잠긴날 = new Set(); 열쇠원본 = null; 금고 = null; 금고읽음 = false; 금고못읽음 = false; 서버나 = null; 보인칸 = null; 상태 = "";
  나다름보이기();
  동기화UI();
  말하기("syncMsg", "로그아웃했어. 기록은 이 기기에 그대로 있어.");
});

function 잠금권하기() {
  if (!세션 || !금고읽음 || 금고) return;
  App.열기("syncBox");
  $("vpNew").focus({ preventScroll: true });
}
// 처음 온 사람에게 로그인하자마자 비밀번호부터 정하라고 하지 않는다. 잠글 글이 아직 없어서 왜 필요한지
// 알 수 없다. 글을 처음 남긴 바로 그때 권한다(잠금쪽지).
function 로그인뒤이어가기() {
  if (읽기(KEY_로그인뒤, null) !== "lock") return;
  표시지우기();
  if (금고 && !데이터열쇠) App.열기("syncBox");
  else if (!금고 && App.잠글글()) 잠금권하기();
  else 알림("로그인됐어. 이제 서버에도 저장돼");
}
const 잠금쪽지 = () => (!세션 || !금고읽음 || 금고 ? "" : `<div class="slip"><p class="strong">이 글은 아직 이 기기에만 있어</p>
  <p>점수와 태그는 서버에도 남았어. 글까지 다른 기기에서 보려면 비밀번호를 하나 정해 둬. 잠근 채로만 올라가서 운영자도 못 읽어.</p>
  <button type="button" class="btn line" data-lock>비밀번호 정하기</button></div>`);

// ── 일기 잠금 버튼들 ──────────────────────────────────────
const 값 = (id) => $(id).value;
const 비우기 = (...ids) => ids.forEach((id) => { $(id).value = ""; });

// 버튼을 누르는 동안에는 막아 둔다. 열쇠를 뽑는 데 1초 안팎이 걸려 두 번 누르기 쉽다.
async function 잠깐막고(버튼id, 일) {
  const b = $(버튼id);
  b.disabled = true;
  try { await 일(); } finally { b.disabled = false; }
}
function 새비번확인(a, b) {
  if (a.length < 8) { 금고말("일기 비밀번호는 8자 이상으로 해줘.", true); return false; }
  if (b !== undefined && a !== b) { 금고말("두 번 넣은 비밀번호가 달라.", true); return false; }
  return true;
}
function 복구코드보여주기(코드) {
  $("vcText").textContent = 코드;
  금고그리기("vaultCode");
}

$("vpCreate").addEventListener("click", () => 잠깐막고("vpCreate", async () => {
  const a = 값("vpNew"), b = 값("vpNew2");
  if (!새비번확인(a, b)) return;
  금고말("잠금을 만드는 중이야.");
  try {
    const 코드 = await 잠금만들기(a);
    비우기("vpNew", "vpNew2");
    금고말("");
    복구코드보여주기(코드);
    나맞추기();
    동기화();   // 지금까지 이 기기에 쓴 글을 잠가서 올린다
  } catch (e) {
    금고말("잠금을 만들지 못했어. " + 까닭(e), true);
  }
}));
$("vcCopy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("vcText").textContent);
    금고말("복사했어. 카톡 '나에게 보내기' 같은 곳에 붙여 둬.");
  } catch {
    금고말("복사가 안 됐어. 코드를 길게 눌러 직접 복사해줘.", true);
  }
});
$("vcDone").addEventListener("click", () => {
  $("vcText").textContent = "";
  금고말("");
  금고그리기("vaultReady");
});

$("vpUnlock").addEventListener("click", () => 잠깐막고("vpUnlock", async () => {
  const 넣은것 = 값("vpIn");
  if (!넣은것) { 금고말("일기 비밀번호를 넣어줘.", true); return; }
  금고말("여는 중이야.");

  // 잠금을 만들 때 복구 코드를 크게 보여주므로, 그걸 비밀번호 칸에 넣는 일이 잦다. 비밀번호로 안
  // 열리고 모양이 복구 코드면 복구 코드로도 열어 준다. 비밀번호는 그대로 두므로 다음 기기에서도 원래
  // 비밀번호가 통한다.
  let 무엇으로 = null;
  try {
    await 비번으로열기(넣은것);
    무엇으로 = "비번";
  } catch {
    if (코드다듬기(넣은것).length === 20) {
      try {
        await 열쇠쥐기(await 풀기(await 비번열쇠(코드다듬기(넣은것), b64풀기(금고.salt_r), 200000), 금고.wrap_r));
        무엇으로 = "코드";
      } catch {}
    }
  }
  if (!무엇으로) { 금고말("비밀번호가 맞지 않아. 네가 정한 일기 비밀번호를 넣어줘.", true); return; }
  비우기("vpIn");
  금고말(무엇으로 === "코드"
    ? "복구 코드로 열었어. 비밀번호는 그대로야. 다음 기기에선 네가 정한 비밀번호를 넣으면 돼."
    : "풀렸어. 다른 기기에서 쓴 글을 받아올게.");
  await 나맞추기();   // 생년월일시를 먼저 받아야 첫 화면에 빈 칸이 스쳐 보이지 않는다
  금고그리기("vaultReady");
  동기화();
}));

$("vpForgot").addEventListener("click", () => { 금고말(""); 금고그리기("vaultRecover"); });
$("vrBack").addEventListener("click", () => { 금고말(""); 금고그리기("vaultUnlock"); });
$("vrRun").addEventListener("click", () => 잠깐막고("vrRun", async () => {
  if (코드다듬기(값("vrCode")).length !== 20) { 금고말("복구 코드는 20글자야. 다시 확인해줘.", true); return; }
  if (!새비번확인(값("vrNew"))) return;
  금고말("되찾는 중이야.");
  try {
    await 코드로열기(값("vrCode"), 값("vrNew"));
  } catch {
    금고말("복구 코드가 맞지 않아.", true);
    return;
  }
  비우기("vrCode", "vrNew");
  금고말("되찾았어. 이제 새 비밀번호로 열려.");
  await 나맞추기();
  금고그리기("vaultReady");
  동기화();
}));

$("vpChange").addEventListener("click", () => { $("vpChangeForm").hidden = !$("vpChangeForm").hidden; 금고말(""); });
// 비밀번호는 이미 열린 기기에서 옛 비밀번호 없이 바꿀 수 있다. 데이터 열쇠를 이미 쥐고 있으니 새
// 비밀번호로 한 번 더 잠그기만 하면 된다. 다른 기기는 새 비밀번호로 연다.
$("vpChangeSave").addEventListener("click", () => 잠깐막고("vpChangeSave", async () => {
  const a = 값("vpC1"), b = 값("vpC2");
  if (!새비번확인(a, b)) return;
  금고말("바꾸는 중이야.");
  try {
    await 금고고치기(await 비번자물쇠(a, 열쇠원본));
  } catch (e) {
    금고말("바꾸지 못했어. " + 까닭(e), true);
    return;
  }
  비우기("vpC1", "vpC2");
  $("vpChangeForm").hidden = true;
  금고말("바꿨어. 다른 기기에서 새로 열 때는 새 비밀번호를 넣어줘.");
}));
$("vcRenew").addEventListener("click", () => 잠깐막고("vcRenew", async () => {
  if (!confirm("복구 코드를 새로 만들면 예전 코드는 더는 못 써. 계속할까?")) return;
  const 코드 = 복구코드만들기();
  try {
    await 금고고치기(await 코드자물쇠(코드, 열쇠원본));
  } catch (e) {
    금고말("만들지 못했어. " + 까닭(e), true);
    return;
  }
  금고말("");
  복구코드보여주기(코드);
}));

// ── 내보내기와 가져오기 ───────────────────────────────────
// 브라우저 저장소는 생각보다 잘 지워진다. 몇 달 치가 한순간에 사라지면 이 앱은 존재 이유가 없어지므로,
// 파일 하나로 빼고 되살릴 길을 둔다.
const 보따리 = () => ({ 앱: "일진일기", 버전: 1, 내보낸날: new Date().toISOString(), 나: App.나, 기록 });

$("expFile").addEventListener("click", () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(보따리(), null, 2)], { type: "application/json" }));
  a.download = `일진일기-${App.오늘키}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  $("expMsg").textContent = `기록 ${Object.keys(기록).length}개를 파일로 내보냈어. 안 받아졌으면 옆의 '텍스트로 보기'를 써.`;
});
$("expText").addEventListener("click", () => {
  const box = $("expBox");
  box.value = JSON.stringify(보따리());
  box.hidden = false;
  box.select();
  $("expMsg").textContent = `기록 ${Object.keys(기록).length}개야. 전체 선택해 두었으니 복사해서 안전한 곳에 둬.`;
});

// 밖에서 들어온 기록 한 줄에서 제 모양인 것만 남긴다. 남이 손댄 파일이어도 글이 있을 자리에 다른
// 것이 끼어들지 못한다.
const 날짜꼴 = (k) => { const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(k); if (!m) return false; const t = new Date(+m[1], m[2] - 1, +m[3]); return t.getMonth() === m[2] - 1 && t.getDate() === +m[3]; };
const 답꼴 = (v) => ([1, 2, 3, 4, 5].includes(v) ? v : null);
const 시각꼴 = (t) => (/^([01]\d|2[0-3]):[0-5]\d$/.test(t) ? t : null);
function 줄다듬기(r) {
  if (!r || typeof r !== "object" || !Number.isFinite(r.점수)) return null;
  const 뗀 = App.답떼기((Array.isArray(r.영역) ? r.영역 : []).filter((t) => typeof t === "string"));
  return {
    ...r,
    점수: Math.max(0, Math.min(100, Math.round(r.점수))),
    영역: 뗀.영역, 성과: 답꼴(r.성과) ?? 뗀.성과, 마음: 답꼴(r.마음) ?? 뗀.마음,
    글: typeof r.글 === "string" ? r.글 : "",
    시각: 시각꼴(r.시각),
    순간: (Array.isArray(r.순간) ? r.순간 : []).filter((x) => x && 시각꼴(x.시각))
      .map((x) => ({ 시각: x.시각, 느낌: ["좋음", "보통", "나쁨"].includes(x.느낌) ? x.느낌 : null, 글: typeof x.글 === "string" ? x.글 : "" })),
  };
}
// 가져온 것과 지금 것을 합친다. 겹치는 날은 가져온 쪽을 쓴다.
function 가져오기(글) {
  let 짐;
  try { 짐 = JSON.parse(글); } catch { 말하기("impMsg", "읽을 수 없는 파일이야. 내보낸 파일이 맞는지 봐줘.", true); return; }
  if (짐?.앱 !== "일진일기" || typeof 짐.기록 !== "object" || 짐.기록 === null) { 말하기("impMsg", "일진일기에서 내보낸 파일이 아닌 것 같아.", true); return; }

  let 더함 = 0, 덮음 = 0;
  for (const [k, v] of Object.entries(짐.기록)) {
    const 줄 = 날짜꼴(k) && 줄다듬기(v);
    if (!줄) continue;
    if (기록[k]) {
      덮음++;
      // 겹친 날은 가져온 쪽이 이긴다고 했으니, 서버에 있는 것보다 새것으로 쳐서 도로 바뀌지 않게 한다.
      if (JSON.stringify({ ...기록[k], 수정시각: 0 }) !== JSON.stringify({ ...줄, 수정시각: 0 })) 줄.수정시각 = new Date().toISOString();
    } else 더함++;
    기록[k] = 줄;
  }
  쓰기(App.KEY_기록, 기록);

  const 나 = 나다듬기(짐.나);
  if (나) { App.나 = 나; App.나바뀜(); App.나정해짐(); }
  if (나있음()) App.기록바뀜();
  비우기("impBox");
  const 결과 = `${더함}개를 새로 넣고 ${덮음}개를 바꿨어. 지금 기록은 ${Object.keys(기록).length}개야.`;
  말하기("impMsg", 결과);
  알림(결과);
  동기화();
}
$("impFile").addEventListener("change", (e) => {
  const f = e.target.files?.[0];
  if (!f) return;
  const r = new FileReader();
  r.onload = () => { 가져오기(String(r.result)); e.target.value = ""; };
  r.onerror = () => 말하기("impMsg", "파일을 못 읽었어.", true);
  r.readAsText(f);
});
$("impRun").addEventListener("click", () => {
  const 글 = $("impBox").value.trim();
  if (!글) { 말하기("impMsg", "파일을 고르거나 내용을 붙여넣어줘.", true); return; }
  가져오기(글);
});

// ── app.js가 부르는 것 ────────────────────────────────────
Object.assign(App, {
  서버로밀기, 동기화UI, 잠금권하기, 잠금쪽지,
  잠긴글: (날짜) => !데이터열쇠 && 잠긴날.has(날짜),
  열쇠있어: () => Boolean(데이터열쇠),
  잠금풀러() { App.열기("syncBox"); $("vpIn").focus({ preventScroll: true }); },
  // 생년월일시를 손으로 정했다. 그 값이 곧 답이므로 서버로 올리고 엇갈림을 푼다.
  나정해짐() { 서버나 = null; 나다름보이기(); return 나올리기(); },
  권할까: () => 동기화켜짐 && !세션,
  칩갈곳: () => (서버나 ? "meBox" : "syncBox"),
});

// 카톡에서 링크를 누르면 카톡 안의 브라우저가 열린다. 크롬이나 사파리와 저장 공간이 따로라서 쓰던 기록도
// 로그인도 보이지 않는다. 밖으로 나가는 단추를 먼저 보이되, 듣지 않는 폰도 있어서 손으로 여는 법을 늘
// 같이 적는다.
if (/KAKAOTALK/i.test(navigator.userAgent)) {
  $("wKakao").hidden = false;
  $("wKakaoOut").href = "kakaotalk://web/openExternal?url=" + encodeURIComponent(location.origin + location.pathname);
  $("wKakaoHow").textContent = /iPhone|iPad|iPod/i.test(navigator.userAgent)
    ? "안 열리면 오른쪽 아래 공유 단추를 누르고 사파리를 골라." : "안 열리면 오른쪽 아래 점 세 개를 누르고 '다른 브라우저로 열기'를 골라.";
}

동기화UI();
if (로그인에러) {
  표시지우기();
  const 글 = "로그인이 안 됐어. " + 로그인에러;
  if (나있음()) App.열기("syncBox");
  로그인못함(나있음() ? "syncMsg" : "wLoginMsg", 글);
}
if (sb) {
  sb.auth.getSession().then(async ({ data, error }) => {
    if (error) 로그인못함(나있음() ? "syncMsg" : "wLoginMsg", "로그인이 안 됐어. " + error.message);
    세션 = data?.session ?? null;
    동기화UI();
    if (세션) {
      await 금고확인();
      동기화();
      로그인뒤이어가기();
    }
  });
  sb.auth.onAuthStateChange((_e, s) => { 세션 = s; 동기화UI(); });
}
})();
