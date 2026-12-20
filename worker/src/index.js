// 뚱플랜 알림 서버 (Cloudflare Workers 무료). 하는 일:
//  1) 폰마다 '알림 켜기'를 누르면 그 폰의 푸시 구독을 KV에 저장 (/sub, /unsub)
//  2) 한마디를 쓰거나 찜을 하면 앱이 /notify를 불러서 같은 커플의 상대 폰에만 알림
//  3) 매일 아침·낮·저녁 data/courses.js에서 오늘(KST) 추가된 코스(add)를 세서, 새로 늘었으면 모두에게 알림
//  4) /status: 등록된 폰 수와 마지막 새 코스 확인·알림 결과(숫자·상태 코드만), /test: 그 폰에만 테스트 알림
// 누가 불렀는지는 Firebase 로그인 토큰으로 확인하고, 커플 멤버인지는 그 사람 권한으로 Firestore를 읽어 확인해요.
// 비밀키(VAPID)는 처음 쓸 때 스스로 만들어 KV에 넣어 둬요. 그래서 따로 넣을 비밀값이 없어요.
import { makeVapid, sendPush } from './push.js';

const APP = 'https://amhaeng-eosa.github.io/Ttung_Date.Plan/';
const ORIGIN = 'https://amhaeng-eosa.github.io';
const PROJECT = 'ttung-date-plan';
const KINDS = ['cmt', 'save', 'course'];

const cors = { 'Access-Control-Allow-Origin': ORIGIN, 'Access-Control-Allow-Methods': 'GET,POST,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Max-Age': '86400' };
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { 'Content-Type': 'application/json', ...cors } });
const clip = (s, n) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
const todayK = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);

async function vapid(env) {
  let v = await env.PUSH.get('vapid', 'json');
  if (!v) { v = await makeVapid(); await env.PUSH.put('vapid', JSON.stringify(v)); }
  return v;
}

// ── Firebase 로그인 토큰(ID token) 확인: 서명·발급처·대상·만료
let JWKS = null, JWKS_AT = 0;
async function firebaseUser(token) {
  const p = String(token || '').split('.');
  if (p.length !== 3) throw new Error('token');
  const dec = s => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))));
  const h = dec(p[0]), c = dec(p[1]), now = Date.now() / 1000;
  if (h.alg !== 'RS256' || c.aud !== PROJECT || c.iss !== 'https://securetoken.google.com/' + PROJECT || !c.sub || c.exp < now || c.iat > now + 300) throw new Error('claims');
  if (!JWKS || Date.now() - JWKS_AT > 3600e3) {
    const r = await fetch('https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com');
    JWKS = (await r.json()).keys; JWKS_AT = Date.now();
  }
  const jwk = JWKS.find(k => k.kid === h.kid);
  if (!jwk) throw new Error('kid');
  const key = await crypto.subtle.importKey('jwk', jwk, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
  const sig = Uint8Array.from(atob(p[2].replace(/-/g, '+').replace(/_/g, '/')), ch => ch.charCodeAt(0));
  if (!await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, sig, new TextEncoder().encode(p[0] + '.' + p[1]))) throw new Error('sig');
  return { uid: c.sub, name: clip((c.name || '').split(' ')[0], 12) };
}

// 그 사람 권한으로 couples/{code}를 읽어서 멤버인지 확인
async function isMember(code, uid, token) {
  if (!/^[A-Za-z0-9_-]{3,40}$/.test(code)) return false;
  const r = await fetch(`https://firestore.googleapis.com/v1/projects/${PROJECT}/databases/(default)/documents/couples/${code}`, { headers: { Authorization: 'Bearer ' + token } });
  if (!r.ok) return false;
  const d = await r.json();
  const vals = d.fields && d.fields.members && d.fields.members.arrayValue && d.fields.members.arrayValue.values || [];
  return vals.some(v => v.stringValue === uid);
}

async function hashEndpoint(ep) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(ep));
  return [...new Uint8Array(h).slice(0, 8)].map(b => b.toString(16).padStart(2, '0')).join('');
}

// 구독 저장 위치: s:{커플 코드 또는 solo}:{uid}:{폰 구분}
async function who(req) {
  const b = await req.json();
  const user = await firebaseUser(b.idToken);
  let group = 'solo';
  if (b.code) { if (!await isMember(b.code, user.uid, b.idToken)) throw new Error('member'); group = b.code; }
  return { b, user, group };
}

async function deliver(env, keys, msg) {
  const v = await vapid(env); let sent = 0; const codes = {};
  for (const k of keys) {
    const rec = await env.PUSH.get(k, 'json');
    if (!rec || !rec.sub) continue;
    if (rec.prefs && rec.prefs[msg.kind] === false) { codes.off = (codes.off || 0) + 1; continue; }
    let c;
    try {
      const r = await sendPush(rec.sub, JSON.stringify(msg), v, APP);
      if (r.status === 404 || r.status === 410) await env.PUSH.delete(k); else if (r.status < 300) sent++;
      c = String(r.status) + (r.reason ? ' ' + r.reason : '');
    } catch (e) { c = 'err ' + String(e.message || e).slice(0, 30); }
    codes[c] = (codes[c] || 0) + 1;
  }
  return { sent, codes };
}

// 마지막 결과를 남겨서 /status로 볼 수 있게 (개인정보 없이 숫자·상태 코드만)
const logPut = (env, name, o) => env.PUSH.put('log:' + name, JSON.stringify({ at: new Date().toISOString(), ...o }), { expirationTtl: 30 * 86400 }).catch(() => {});

async function listAll(env, prefix) {
  const out = []; let cursor;
  do { const r = await env.PUSH.list({ prefix, cursor }); out.push(...r.keys.map(k => k.name)); cursor = r.list_complete ? null : r.cursor; } while (cursor);
  return out;
}

// ── 아침 새 코스: 오늘 add 날짜인 코스가 지난번 알림 때보다 늘었으면 알림
async function morning(env) {
  const day = todayK();
  try {
    const r = await fetch(APP + 'data/courses.js?t=' + Date.now(), { cf: { cacheTtl: 0 } });
    if (!r.ok) return logPut(env, 'course', { day, error: 'courses ' + r.status });
    const titles = [];
    for (const line of (await r.text()).split('\n')) {
      if (!line.startsWith('{c:') || !line.includes(`add:'${day}'`)) continue;
      const m = line.match(/[{,]t:'((?:[^'\\]|\\.)*)'/);
      if (m) titles.push(m[1].replace(/\\'/g, "'"));
    }
    const before = Number(await env.PUSH.get('course:' + day) || 0);
    const keys = [...new Set(await listAll(env, 's:'))];
    if (titles.length <= before) return logPut(env, 'course', { day, found: titles.length, before, phones: keys.length, sent: 0 });
    // 등록된 폰이 없으면 '보냄' 표시를 안 남겨서, 나중에 켠 폰도 그날 다음 확인 때 받게
    if (!keys.length) return logPut(env, 'course', { day, found: titles.length, before, phones: 0, sent: 0 });
    const fresh = titles.slice(before);
    await env.PUSH.put('course:' + day, String(titles.length), { expirationTtl: 3 * 86400 });
    const res = await deliver(env, keys, {
      kind: 'course', title: `새 데이트 코스 ${fresh.length}개`,
      body: clip(fresh.slice(0, 3).join(' · ') + (fresh.length > 3 ? ` 외 ${fresh.length - 3}개` : ''), 120), url: APP + '#new', tag: 'course-' + day,
    });
    const o = { day, found: titles.length, before, phones: keys.length, ...res };
    await logPut(env, 'course', o); await logPut(env, 'coursesent', o);
  } catch (e) { await logPut(env, 'course', { day, error: String(e.message || e).slice(0, 60) }); }
}

export default {
  async fetch(req, env) {
    const u = new URL(req.url);
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    try {
      if (req.method === 'GET' && u.pathname === '/vapid') return json({ key: (await vapid(env)).pub });
      if (req.method === 'GET' && u.pathname === '/') return json({ ok: true });
      if (req.method === 'GET' && u.pathname === '/status') {
        const keys = await listAll(env, 's:');
        return json({ phones: keys.length, course: await env.PUSH.get('log:course', 'json'), courseSent: await env.PUSH.get('log:coursesent', 'json'), notify: await env.PUSH.get('log:notify', 'json'), test: await env.PUSH.get('log:test', 'json') });
      }
      if (req.method !== 'POST') return json({ error: 'not found' }, 404);
      if (u.pathname === '/sub') {
        const { b, user, group } = await who(req);
        const s = b.sub;
        if (!s || typeof s.endpoint !== 'string' || !/^https:\/\//.test(s.endpoint) || !s.keys || !s.keys.p256dh || !s.keys.auth) return json({ error: 'sub' }, 400);
        const prefs = {}; for (const k of KINDS) prefs[k] = !b.prefs || b.prefs[k] !== false;
        const h = await hashEndpoint(s.endpoint);
        // 같은 폰이 예전 커플/solo로 저장돼 있으면 지우기
        for (const k of await listAll(env, 's:')) if (k.endsWith(`:${user.uid}:${h}`) && k !== `s:${group}:${user.uid}:${h}`) await env.PUSH.delete(k);
        await env.PUSH.put(`s:${group}:${user.uid}:${h}`, JSON.stringify({ sub: { endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh, auth: s.keys.auth } }, prefs, at: Date.now() }));
        return json({ ok: true });
      }
      if (u.pathname === '/unsub') {
        const b = await req.json(); const user = await firebaseUser(b.idToken);
        const h = await hashEndpoint(String(b.endpoint || ''));
        for (const k of await listAll(env, 's:')) if (k.endsWith(`:${user.uid}:${h}`)) await env.PUSH.delete(k);
        return json({ ok: true });
      }
      if (u.pathname === '/test') {
        // 이 폰에만 테스트 알림. 서버에 이 폰이 없으면 registered:false
        const { b, user } = await who(req);
        const h = await hashEndpoint(String(b.endpoint || ''));
        const keys = (await listAll(env, 's:')).filter(k => k.endsWith(`:${user.uid}:${h}`));
        if (!keys.length) return json({ registered: false, sent: 0 });
        const res = await deliver(env, keys, { kind: 'test', title: '뚱플랜 테스트 알림', body: '이 알림이 보이면 잘 되고 있어요', url: APP, tag: 'test' });
        await logPut(env, 'test', { phones: keys.length, ...res });
        return json({ registered: true, ...res });
      }
      if (u.pathname === '/notify') {
        const { b, user, group } = await who(req);
        if (group === 'solo') return json({ ok: true, sent: 0 });
        // 앱이 보낸 우리 이름(예: 쩡밍·또용)이 있으면 그걸, 없으면 Google 이름
        const name = clip(b.from, 12) || user.name || '상대';
        const ig = n => { const c = n.charCodeAt(n.length - 1) - 0xAC00; return n + (c >= 0 && c < 11172 && c % 28 ? '이' : '가'); };
        let msg;
        if (b.kind === 'cmt') msg = { kind: 'cmt', title: `${name}의 한마디`, body: clip(`${clip(b.n || b.t, 30)}: ${clip(b.x, 100)}`, 140) };
        else if (b.kind === 'save') { const t = (Array.isArray(b.t) ? b.t : [b.t]).map(x => clip(x, 40)).filter(Boolean).slice(0, 5); if (!t.length) return json({ error: 'empty' }, 400);
          msg = { kind: 'save', title: `${ig(name)} 찜했어요`, body: clip(t.slice(0, 2).join(' · ') + (t.length > 2 ? ` 외 ${t.length - 2}개` : ''), 120) }; }
        else return json({ error: 'kind' }, 400);
        msg.url = APP; msg.tag = msg.kind + '-' + Date.now();
        const keys = (await listAll(env, `s:${group}:`)).filter(k => !k.startsWith(`s:${group}:${user.uid}:`));
        const res = await deliver(env, keys, msg);
        await logPut(env, 'notify', { kind: msg.kind, phones: keys.length, ...res });
        return json({ ok: true, ...res });
      }
      return json({ error: 'not found' }, 404);
    } catch (e) {
      return json({ error: String(e.message || e).slice(0, 40) }, 403);
    }
  },
  async scheduled(event, env, ctx) { ctx.waitUntil(morning(env)); },
};
