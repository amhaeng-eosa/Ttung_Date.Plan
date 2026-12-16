// 코스 데이터 검사 (12/16). data/courses.js 를 실제로 실행해서 P·SRC·VER·HOT이 앱이 쓸 수 있는 모양인지,
// 공개 저장소에 개인정보 단어가 없는지, index.html이 코스 데이터를 다시 품고 있지 않은지 확인. 실패하면 이유를 출력하고 종료 코드 1.
const fs = require('fs'), vm = require('vm');
const errs = [], warn = [];
const js = fs.readFileSync('data/courses.js', 'utf8');
let d;
try {
  d = vm.runInNewContext(js + '\n;({CHECKED,SRC,VCHECK,VER,P,HOT})', {}, { filename: 'data/courses.js' });
} catch (e) { console.error('data/courses.js 실행 실패: ' + e.message); process.exit(1); }
const { SRC, VER, P, HOT } = d;
if (!Array.isArray(P) || P.length < 50) errs.push(`코스(P)가 ${Array.isArray(P) ? P.length : '배열 아님'}개 — 50개 미만`);
const seen = new Set();
(P || []).forEach((x, i) => {
  const at = `P[${i}] ${x && x.t || ''}`;
  for (const k of ['c', 't', 'r', 's', 'd']) if (typeof (x || {})[k] !== 'string' || !x[k]) errs.push(`${at}: ${k} 없음`);
  // 국내 코스만 (12/16 쩡밍 요청: 해외여행 제외). 해외여행(abr)이 다시 들어오면 배포를 막아요.
  if (x && x.c && !['act', 'dom'].includes(x.c)) errs.push(`${at}: 분류 c='${x.c}' — 국내 코스(act·dom)만 넣을 수 있어요 (해외여행 제외)`);
  for (const k of ['h', 'n', 'b']) if (typeof (x || {})[k] !== 'number') errs.push(`${at}: ${k}가 숫자가 아님`);
  if (x && x.s && x.s !== 'all' && !x.s.split(' ').every(v => ['sp', 'su', 'fa', 'wi'].includes(v))) errs.push(`${at}: 계절 s='${x.s}'`);
  if (x && seen.has(x.t)) errs.push(`${at}: 같은 이름 코스가 또 있음 (찜·숨김이 이름으로 묶임)`);
  if (x) seen.add(x.t);
  if (x && x.src && !(SRC || {})[x.src]) errs.push(`${at}: 출처 키 src='${x.src}'가 SRC에 없음`);
  if (x && x.v && !(VER || {})[x.v]) errs.push(`${at}: 근거 키 v='${x.v}'가 VER에 없음`);
  if (x && !x.src && !x.v && !x.g) warn.push(`${at}: 출처(src)·근거(v) 없음`);
  if (x && x.add && !/^\d{4}-\d{2}-\d{2}$/.test(x.add)) errs.push(`${at}: add='${x.add}' 형식`);
  if (x && !Array.isArray(x.st)) errs.push(`${at}: 일정 st 없음`);
});
if (!Array.isArray(HOT)) errs.push('HOT이 배열이 아님');
else HOT.forEach((h, i) => { if (!h.n || !Array.isArray(h.m)) errs.push(`HOT[${i}] ${h.n || ''}: n·m 필요`); });
// 공개 저장소라 개인정보 단어 금지 (데이트 플랜 build_app.py와 같은 목록)
for (const w of ['향남', '서북구', '여친', '본가', '자취', '모닝', '내 집']) if (js.includes(w)) errs.push(`개인정보 단어 '${w}'가 data/courses.js에 있음`);
const html = fs.readFileSync('index.html', 'utf8');
for (const k of ['const P=', 'const SRC=', 'const VER=', 'const HOT=', 'const CHECKED=', 'const VCHECK=']) if (html.includes(k)) errs.push(`index.html에 ${k}가 다시 들어 있음 (코스 데이터는 data/courses.js에만)`);
if (!html.includes('src="data/courses.js"')) errs.push('index.html이 data/courses.js를 불러오지 않음');
warn.slice(0, 10).forEach(w => console.log('주의: ' + w));
if (errs.length) { errs.forEach(e => console.error('문제: ' + e)); process.exit(1); }
console.log(`코스 ${P.length}개 · 출처 ${Object.keys(SRC).length} · 근거 ${Object.keys(VER).length} · 핫플 ${HOT.length} 이상 없음`);
