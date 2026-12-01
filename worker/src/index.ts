interface D1PreparedStatement {
  bind(...values: unknown[]): D1PreparedStatement;
  first<T = Record<string, unknown>>(colName?: string): Promise<T | null>;
  all<T = Record<string, unknown>>(): Promise<{ results: T[] }>;
  run(): Promise<{ success: boolean }>;
}

interface D1Database {
  prepare(query: string): D1PreparedStatement;
}

interface Env {
  DB: D1Database;
  ADMIN_KEY: string;
  ALLOWED_ORIGIN?: string;
}

function corsHeaders(req: Request, env: Env): Record<string, string> {
  const origin = req.headers.get('Origin') || '';
  const allowed = env.ALLOWED_ORIGIN || 'https://testx4201.github.io';
  const allowOrigin =
    origin === allowed || origin.startsWith('http://localhost:') || origin.startsWith('http://127.0.0.1:')
      ? origin
      : allowed;
  return {
    'Access-Control-Allow-Origin': allowOrigin,
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization',
    'Access-Control-Max-Age': '86400',
  };
}

function jsonResp(data: unknown, status = 200, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json', ...extra },
  });
}

function getClientMeta(req: Request) {
  const ip = req.headers.get('CF-Connecting-IP') || req.headers.get('X-Forwarded-For')?.split(',')[0]?.trim() || 'unknown';
  const cf = (req as unknown as { cf?: { country?: string; asn?: number } }).cf;
  const country = cf?.country || req.headers.get('CF-IPCountry') || '';
  const asn = cf?.asn ? `AS${cf.asn}` : '';
  const ua = (req.headers.get('User-Agent') || '').slice(0, 180);
  return { ip, country, asn, ua };
}

async function isBanned(db: D1Database, ip: string, uid: string, deviceSig: string): Promise<string | null> {
  const row = await db
    .prepare(
      `SELECT kind, reason FROM bans
       WHERE (kind = 'ip' AND value = ?)
          OR (kind = 'uid' AND value = ?)
          OR (kind = 'device' AND value = ?)
       LIMIT 1`,
    )
    .bind(ip, uid, deviceSig)
    .first<{ kind: string; reason: string }>();
  return row ? `${row.kind}: ${row.reason || 'banned'}` : null;
}

function checkAdminAuth(req: Request, env: Env, url: URL): boolean {
  if (!env.ADMIN_KEY) return false;
  const q = url.searchParams.get('key');
  const h = req.headers.get('Authorization')?.replace(/^Bearer\s+/i, '');
  return q === env.ADMIN_KEY || h === env.ADMIN_KEY;
}

function esc(s: unknown): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

async function handleEvent(req: Request, env: Env, cors: Record<string, string>): Promise<Response> {
  let body: Record<string, unknown>;
  try {
    body = JSON.parse(await req.text()) as Record<string, unknown>;
  } catch {
    return jsonResp({ error: 'invalid json' }, 400, cors);
  }

  const uid = String(body.uid || '').slice(0, 32);
  const sid = String(body.sid || '').slice(0, 32);
  const deviceSig = String(body.deviceSig || '').slice(0, 32);
  const event = String(body.event || '').slice(0, 48);
  const payloadObj = (typeof body.payload === 'object' && body.payload !== null ? body.payload : {}) as Record<string, unknown>;
  const payloadStr = JSON.stringify(payloadObj).slice(0, 1200);
  if (!uid || !event) return jsonResp({ error: 'missing uid/event' }, 400, cors);

  const now = Date.now();
  const { ip, country, asn, ua } = getClientMeta(req);

  const banHit = await isBanned(env.DB, ip, uid, deviceSig);
  if (banHit) return jsonResp({ error: 'blocked', detail: banHit }, 403, cors);

  // Per-IP burst check (max 90 events / minute)
  const recent = await env.DB
    .prepare(`SELECT COUNT(*) AS cnt FROM events WHERE ip = ? AND ts > ?`)
    .bind(ip, now - 60_000)
    .first<{ cnt: number }>();
  const burstCnt = recent?.cnt ?? 0;
  if (burstCnt > 90) {
    await env.DB
      .prepare(`UPDATE users SET status = 'flagged', flag_reason = 'event_burst' WHERE uid = ? AND status = 'ok'`)
      .bind(uid)
      .run();
    return jsonResp({ error: 'rate_limited' }, 429, cors);
  }

  const handle = typeof payloadObj.handle === 'string' ? payloadObj.handle.slice(0, 24) : '';
  const incSess = event === 'session_start' ? 1 : 0;
  const incGame = event === 'game_complete' ? 1 : 0;

  await env.DB
    .prepare(
      `INSERT INTO users (uid, first_seen, last_seen, last_ip, country, asn, device_sig, last_handle, sessions, games, bugs, events, status, flag_reason)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, 'ok', '')
       ON CONFLICT(uid) DO UPDATE SET
         last_seen = excluded.last_seen,
         last_ip = excluded.last_ip,
         country = COALESCE(NULLIF(excluded.country, ''), users.country),
         asn = COALESCE(NULLIF(excluded.asn, ''), users.asn),
         device_sig = COALESCE(NULLIF(excluded.device_sig, ''), users.device_sig),
         last_handle = COALESCE(NULLIF(excluded.last_handle, ''), users.last_handle),
         sessions = users.sessions + excluded.sessions,
         games = users.games + excluded.games,
         events = users.events + 1`,
    )
    .bind(uid, now, now, ip, country, asn, deviceSig, handle, incSess, incGame)
    .run();

  await env.DB
    .prepare(`INSERT INTO events (ts, uid, sid, event, payload, ip, country, device_sig, ua) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`)
    .bind(now, uid, sid, event, payloadStr, ip, country, deviceSig, ua)
    .run();

  return jsonResp({ ok: true }, 200, cors);
}

async function handleBug(req: Request, env: Env, cors: Record<string, string>): Promise<Response> {
  let body: Record<string, unknown>;
  try {
    body = JSON.parse(await req.text()) as Record<string, unknown>;
  } catch {
    return jsonResp({ error: 'invalid json' }, 400, cors);
  }

  const bugId = String(body.bugId || '').slice(0, 32);
  const uid = String(body.uid || '').slice(0, 32);
  const sid = String(body.sid || '').slice(0, 32);
  const deviceSig = String(body.deviceSig || '').slice(0, 32);
  const message = String(body.message || '').trim().slice(0, 2000);
  if (!bugId || !uid || !message) return jsonResp({ error: 'missing fields' }, 400, cors);

  const now = Date.now();
  const { ip, country, asn } = getClientMeta(req);

  const banHit = await isBanned(env.DB, ip, uid, deviceSig);
  if (banHit) return jsonResp({ error: 'blocked', detail: banHit }, 403, cors);

  // Bug spam check: max 5 bugs per hour per IP
  const recentBugs = await env.DB
    .prepare(`SELECT COUNT(*) AS cnt FROM bugs WHERE ip = ? AND ts > ?`)
    .bind(ip, now - 3_600_000)
    .first<{ cnt: number }>();
  if ((recentBugs?.cnt ?? 0) >= 5) {
    await env.DB
      .prepare(`UPDATE users SET status = 'flagged', flag_reason = 'bug_spam' WHERE uid = ? AND status = 'ok'`)
      .bind(uid)
      .run();
    return jsonResp({ error: 'rate_limited' }, 429, cors);
  }

  await env.DB
    .prepare(
      `INSERT INTO users (uid, first_seen, last_seen, last_ip, country, asn, device_sig, last_handle, sessions, games, bugs, events, status, flag_reason)
       VALUES (?, ?, ?, ?, ?, ?, ?, '', 0, 0, 1, 1, 'ok', '')
       ON CONFLICT(uid) DO UPDATE SET
         last_seen = excluded.last_seen,
         last_ip = excluded.last_ip,
         country = COALESCE(NULLIF(excluded.country, ''), users.country),
         device_sig = COALESCE(NULLIF(excluded.device_sig, ''), users.device_sig),
         bugs = users.bugs + 1,
         events = users.events + 1`,
    )
    .bind(uid, now, now, ip, country, asn, deviceSig)
    .run();

  await env.DB
    .prepare(
      `INSERT INTO bugs (bug_id, ts, uid, sid, category, prompt_id, prompt_title, typed_answer, message, mode, build_ts, url, viewport, ip, country, device_sig, status)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open')`,
    )
    .bind(
      bugId,
      now,
      uid,
      sid,
      String(body.category || '').slice(0, 64),
      String(body.promptId || '').slice(0, 80),
      String(body.promptTitle || '').slice(0, 160),
      String(body.typedAnswer || '').slice(0, 200),
      message,
      String(body.mode || '').slice(0, 48),
      String(body.buildTs || '').slice(0, 32),
      String(body.url || '').slice(0, 300),
      String(body.viewport || '').slice(0, 32),
      ip,
      country,
      deviceSig,
    )
    .run();

  return jsonResp({ ok: true, bugId }, 200, cors);
}

async function renderAdminDashboard(env: Env, key: string): Promise<Response> {
  const now = Date.now();
  const DAY = 86_400_000;
  const dayAgo = now - DAY;
  const q = (sql: string, ...binds: unknown[]) => env.DB.prepare(sql).bind(...binds);

  const [
    totals, dau, wau, mau, newUsers, openBugs, flagged, games24,
    hourlyRes, eventMixRes, countryRes, usersRes, bugsRes, bansRes, eventsRes, sharedDevRes, sharedIpRes,
  ] = await Promise.all([
    env.DB.prepare(`SELECT COUNT(*) AS c FROM users`).first<{ c: number }>(),
    q(`SELECT COUNT(*) AS c FROM users WHERE last_seen > ?`, dayAgo).first<{ c: number }>(),
    q(`SELECT COUNT(*) AS c FROM users WHERE last_seen > ?`, now - 7 * DAY).first<{ c: number }>(),
    q(`SELECT COUNT(*) AS c FROM users WHERE last_seen > ?`, now - 30 * DAY).first<{ c: number }>(),
    q(`SELECT COUNT(*) AS c FROM users WHERE first_seen > ?`, dayAgo).first<{ c: number }>(),
    env.DB.prepare(`SELECT COUNT(*) AS c FROM bugs WHERE status = 'open'`).first<{ c: number }>(),
    env.DB.prepare(`SELECT COUNT(*) AS c FROM users WHERE status = 'flagged'`).first<{ c: number }>(),
    q(`SELECT COUNT(*) AS c FROM events WHERE event = 'game_complete' AND ts > ?`, dayAgo).first<{ c: number }>(),
    q(`SELECT CAST((ts - ?) / 3600000 AS INTEGER) AS h, COUNT(*) AS c, COUNT(DISTINCT uid) AS u
       FROM events WHERE ts > ? GROUP BY h`, dayAgo, dayAgo).all<{ h: number; c: number; u: number }>(),
    q(`SELECT event, COUNT(*) AS c FROM events WHERE ts > ? GROUP BY event ORDER BY c DESC LIMIT 8`, dayAgo).all<{ event: string; c: number }>(),
    q(`SELECT country, COUNT(*) AS c FROM users WHERE last_seen > ? GROUP BY country ORDER BY c DESC LIMIT 8`, now - 30 * DAY).all<{ country: string; c: number }>(),
    env.DB.prepare(`SELECT * FROM users ORDER BY last_seen DESC LIMIT 250`).all(),
    env.DB.prepare(`SELECT * FROM bugs ORDER BY ts DESC LIMIT 200`).all(),
    env.DB.prepare(`SELECT * FROM bans ORDER BY created_at DESC LIMIT 200`).all(),
    env.DB.prepare(`SELECT ts, uid, event, country, payload FROM events ORDER BY ts DESC LIMIT 80`).all(),
    env.DB.prepare(`SELECT device_sig AS v, COUNT(*) AS c, GROUP_CONCAT(uid, ', ') AS uids FROM users
       WHERE device_sig != '' GROUP BY device_sig HAVING c > 1 ORDER BY c DESC LIMIT 20`).all<{ v: string; c: number; uids: string }>(),
    env.DB.prepare(`SELECT last_ip AS v, COUNT(*) AS c, GROUP_CONCAT(uid, ', ') AS uids FROM users
       WHERE last_ip != '' AND last_ip != 'unknown' GROUP BY last_ip HAVING c > 1 ORDER BY c DESC LIMIT 20`).all<{ v: string; c: number; uids: string }>(),
  ]);

  const hourly = Array.from({ length: 24 }, () => ({ c: 0, u: 0 }));
  for (const r of hourlyRes.results) {
    if (r.h >= 0 && r.h < 24) hourly[r.h] = { c: r.c, u: r.u };
  }
  const maxHour = Math.max(1, ...hourly.map(x => x.c));
  const events24 = hourly.reduce((s, x) => s + x.c, 0);
  const sparkBars = hourly.map((x, i) => {
    const hgt = Math.max(2, Math.round((x.c / maxHour) * 70));
    const label = new Date(dayAgo + i * 3_600_000).toISOString().slice(11, 16);
    return `<rect x="${i * 12 + 1}" y="${78 - hgt}" width="9" height="${hgt}" rx="2"><title>${label} UTC — ${x.c} events, ${x.u} users</title></rect>`;
  }).join('');

  const barList = (rows: { label: string; c: number }[]) => {
    const mx = Math.max(1, ...rows.map(r => r.c));
    if (!rows.length) return `<div class="empty">No data yet</div>`;
    return rows.map(r => `<div class="bar-row"><span class="bar-lbl">${esc(r.label || '—')}</span>
      <span class="bar-track"><span class="bar-fill" style="width:${Math.round((r.c / mx) * 100)}%"></span></span>
      <span class="bar-val">${r.c}</span></div>`).join('');
  };

  const fmtTs = (ts: unknown) => {
    const n = Number(ts);
    return `<span class="ts" data-ts="${n}" title="${new Date(n).toISOString().replace('T', ' ').slice(0, 19)} UTC">${new Date(n).toISOString().slice(5, 16).replace('T', ' ')}</span>`;
  };
  const btn = (action: string, attrs: Record<string, unknown>, label: string, cls = '') =>
    `<button class="act ${cls}" data-action="${action}" ${Object.entries(attrs).map(([k, v]) => `data-${k}="${esc(v)}"`).join(' ')}>${label}</button>`;

  const userRows = usersRes.results.map((u: Record<string, unknown>) => {
    const status = String(u.status || 'ok');
    const search = [u.uid, u.last_handle, u.last_ip, u.country, u.asn, u.device_sig, u.flag_reason].join(' ').toLowerCase();
    return `<tr data-status="${esc(status)}" data-search="${esc(search)}">
      <td><div class="mono strong">${esc(u.uid)}</div><div class="sub">${esc(u.last_handle || 'no handle')}</div></td>
      <td><div class="mono">${esc(u.last_ip)}</div><div class="sub">${esc(u.country || '??')} · ${esc(u.asn || '—')}</div></td>
      <td class="mono">${esc(u.device_sig)}</td>
      <td class="num">${esc(u.sessions)}</td><td class="num">${esc(u.games)}</td><td class="num">${esc(u.events)}</td><td class="num">${esc(u.bugs)}</td>
      <td>${fmtTs(u.first_seen)}</td><td>${fmtTs(u.last_seen)}</td>
      <td><span class="tag ${esc(status)}">${esc(status)}</span>${u.flag_reason ? `<div class="sub">${esc(u.flag_reason)}</div>` : ''}</td>
      <td class="actions">
        ${status === 'banned'
          ? btn('unban', { kind: 'uid', value: u.uid }, 'Unban UID')
          : btn('ban', { kind: 'uid', value: u.uid }, 'Ban UID', 'danger')}
        ${btn('ban', { kind: 'ip', value: u.last_ip }, 'Ban IP', 'danger')}
        ${btn('ban', { kind: 'device', value: u.device_sig }, 'Ban Device', 'danger')}
      </td></tr>`;
  }).join('');

  const bugRows = bugsRes.results.map((b: Record<string, unknown>) => {
    const status = String(b.status || 'open');
    const search = [b.bug_id, b.uid, b.category, b.prompt_id, b.prompt_title, b.typed_answer, b.message, b.ip, b.country].join(' ').toLowerCase();
    return `<tr data-status="${esc(status)}" data-search="${esc(search)}">
      <td><div class="mono strong">${esc(b.bug_id)}</div>${fmtTs(b.ts)}</td>
      <td><span class="cat">${esc(b.category)}</span>${b.prompt_id ? `<div class="mono sub">${esc(b.prompt_id)}</div>` : ''}${b.typed_answer ? `<div class="sub">typed: <code>${esc(b.typed_answer)}</code></div>` : ''}</td>
      <td class="msg">${esc(b.message)}<div class="sub">${esc(b.mode)} · ${esc(b.viewport)} · build ${esc(b.build_ts)}</div></td>
      <td><div class="mono">${esc(b.uid)}</div><div class="sub">${esc(b.ip)} · ${esc(b.country)}</div></td>
      <td><span class="tag ${esc(status)}">${esc(status)}</span></td>
      <td class="actions">
        ${btn('bug', { id: b.bug_id, status: 'triaged' }, 'Triage')}
        ${btn('bug', { id: b.bug_id, status: 'resolved' }, 'Resolve', 'ok')}
        ${btn('bug', { id: b.bug_id, status: 'spam' }, 'Spam', 'danger')}
        ${btn('ban', { kind: 'ip', value: b.ip }, 'Ban IP', 'danger')}
      </td></tr>`;
  }).join('');

  const banRows = bansRes.results.map((x: Record<string, unknown>) => `<tr data-search="${esc([x.kind, x.value, x.reason].join(' ').toLowerCase())}">
      <td><span class="tag banned">${esc(x.kind)}</span></td><td class="mono strong">${esc(x.value)}</td>
      <td>${esc(x.reason)}</td><td>${fmtTs(x.created_at)}</td>
      <td class="actions">${btn('unban', { kind: x.kind, value: x.value }, 'Unban')}</td></tr>`).join('');

  const eventRows = eventsRes.results.map((e: Record<string, unknown>) => `<tr data-search="${esc([e.uid, e.event, e.country, e.payload].join(' ').toLowerCase())}">
      <td>${fmtTs(e.ts)}</td><td><span class="cat">${esc(e.event)}</span></td>
      <td class="mono">${esc(e.uid)}</td><td>${esc(e.country)}</td><td class="mono sub payload">${esc(e.payload)}</td></tr>`).join('');

  const clusterRows = (rows: { v: string; c: number; uids: string }[], kind: string) =>
    rows.length
      ? rows.map(r => `<tr><td class="mono strong">${esc(r.v)}</td><td class="num">${r.c}</td><td class="mono sub">${esc(r.uids)}</td>
          <td class="actions">${btn('ban', { kind, value: r.v }, `Ban ${kind === 'ip' ? 'IP' : 'Device'}`, 'danger')}</td></tr>`).join('')
      : `<tr><td colspan="4" class="empty">No shared ${kind === 'ip' ? 'IPs' : 'devices'} detected</td></tr>`;

  const kpi = (label: string, val: unknown, hint = '', tone = '') =>
    `<div class="kpi ${tone}"><div class="kpi-lbl">${label}</div><div class="kpi-val">${val ?? 0}</div>${hint ? `<div class="kpi-hint">${hint}</div>` : ''}</div>`;

  const altCount = sharedDevRes.results.length + sharedIpRes.results.length;

  const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Krillion Admin</title>
<style>
  :root { --bg:#070a12; --panel:#0e1422; --panel2:#121a2b; --line:#1e2940; --ink:#e6edf7; --mut:#8b9ab4; --cyan:#38bdf8; --green:#34d399; --amber:#fbbf24; --red:#f87171; --violet:#a78bfa; }
  * { box-sizing: border-box; }
  body { margin:0; font: 14px/1.45 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; color:var(--ink);
    background: radial-gradient(1200px 600px at 10% -10%, #13213d 0%, transparent 60%), radial-gradient(900px 500px at 110% 0%, #22183d 0%, transparent 55%), var(--bg); min-height:100vh; }
  .mono, code, .ts { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }
  header { position: sticky; top:0; z-index:10; backdrop-filter: blur(10px); background: rgba(7,10,18,.78); border-bottom:1px solid var(--line); }
  .hdr { max-width:1320px; margin:0 auto; padding:14px 22px; display:flex; align-items:center; gap:18px; flex-wrap:wrap; }
  .brand { display:flex; align-items:center; gap:10px; font-weight:800; letter-spacing:-.01em; font-size:16px; }
  .brand .dot { width:9px; height:9px; border-radius:50%; background:var(--green); box-shadow:0 0 10px var(--green); }
  .brand small { color:var(--mut); font-weight:500; font-size:12px; }
  nav.tabs { display:flex; gap:4px; background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:3px; }
  nav.tabs button { background:none; border:0; color:var(--mut); padding:6px 12px; border-radius:7px; font:inherit; font-size:13px; font-weight:600; cursor:pointer; display:flex; gap:6px; align-items:center; }
  nav.tabs button.on { background:var(--panel2); color:var(--ink); box-shadow: inset 0 0 0 1px var(--line); }
  .badge { font-size:10.5px; font-weight:800; padding:1px 6px; border-radius:999px; background:#1f2a44; color:var(--mut); }
  .badge.hot { background:rgba(251,191,36,.18); color:var(--amber); }
  .hdr-right { margin-left:auto; display:flex; gap:8px; align-items:center; }
  .upd { color:var(--mut); font-size:12px; }
  main { max-width:1320px; margin:0 auto; padding:22px; }
  .tab { display:none; } .tab.on { display:block; }
  .kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap:12px; margin-bottom:18px; }
  .kpi { background:linear-gradient(180deg, var(--panel2), var(--panel)); border:1px solid var(--line); border-radius:14px; padding:14px 16px; }
  .kpi-lbl { font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--mut); font-weight:700; }
  .kpi-val { font-size:30px; font-weight:800; letter-spacing:-.02em; margin-top:4px; color:var(--ink); }
  .kpi-hint { font-size:12px; color:var(--mut); margin-top:2px; }
  .kpi.cyan .kpi-val { color:var(--cyan); } .kpi.amber .kpi-val { color:var(--amber); } .kpi.red .kpi-val { color:var(--red); } .kpi.green .kpi-val { color:var(--green); }
  .grid { display:grid; grid-template-columns: 2fr 1fr 1fr; gap:12px; margin-bottom:18px; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:16px; min-width:0; }
  .card h3 { margin:0 0 12px; font-size:13px; text-transform:uppercase; letter-spacing:.07em; color:var(--mut); display:flex; justify-content:space-between; align-items:center; }
  .card h3 span { text-transform:none; letter-spacing:0; font-weight:600; color:var(--ink); font-size:12px; }
  svg.spark { width:100%; height:84px; } svg.spark rect { fill:var(--cyan); opacity:.85; } svg.spark rect:hover { fill:var(--violet); opacity:1; }
  .spark-axis { display:flex; justify-content:space-between; color:var(--mut); font-size:11px; margin-top:4px; }
  .bar-row { display:grid; grid-template-columns: 110px 1fr 40px; gap:8px; align-items:center; margin-bottom:7px; font-size:12.5px; }
  .bar-lbl { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:var(--ink); }
  .bar-track { height:7px; background:#17213a; border-radius:999px; overflow:hidden; }
  .bar-fill { display:block; height:100%; background:linear-gradient(90deg, var(--cyan), var(--violet)); border-radius:999px; }
  .bar-val { text-align:right; font-family:ui-monospace,monospace; font-size:12px; color:var(--mut); }
  .toolbar { display:flex; gap:10px; align-items:center; flex-wrap:wrap; margin-bottom:12px; }
  .toolbar h2 { margin:0 auto 0 0; font-size:18px; letter-spacing:-.01em; }
  input.search, select, input.txt { background:var(--panel); border:1px solid var(--line); color:var(--ink); border-radius:9px; padding:8px 11px; font:inherit; font-size:13px; }
  input.search { width:260px; } input.search:focus, input.txt:focus, select:focus { outline:none; border-color:var(--cyan); }
  .chips { display:flex; gap:4px; } .chip { background:var(--panel); border:1px solid var(--line); color:var(--mut); border-radius:999px; padding:5px 11px; font-size:12px; font-weight:600; cursor:pointer; }
  .chip.on { color:var(--cyan); border-color:rgba(56,189,248,.5); background:rgba(56,189,248,.1); }
  .tbl-wrap { background:var(--panel); border:1px solid var(--line); border-radius:14px; overflow:auto; max-height:70vh; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  thead th { position:sticky; top:0; background:var(--panel2); text-align:left; font-size:11px; text-transform:uppercase; letter-spacing:.06em; color:var(--mut); padding:10px 12px; border-bottom:1px solid var(--line); white-space:nowrap; z-index:1; }
  tbody td { padding:10px 12px; border-bottom:1px solid #161f33; vertical-align:top; }
  tbody tr:hover { background:#111a2c; }
  td.num { text-align:right; font-family:ui-monospace,monospace; font-size:12px; }
  td.msg { max-width:420px; white-space:pre-wrap; word-break:break-word; }
  td.payload { max-width:380px; word-break:break-all; }
  td.actions { white-space:nowrap; text-align:right; }
  .strong { font-weight:700; color:var(--ink); } .sub { color:var(--mut); font-size:11.5px; margin-top:2px; }
  .cat { display:inline-block; font-size:11.5px; font-weight:700; padding:2px 8px; border-radius:6px; background:#18233b; color:#c7d2fe; }
  .tag { display:inline-block; font-size:10.5px; font-weight:800; text-transform:uppercase; letter-spacing:.05em; padding:2px 7px; border-radius:6px; }
  .tag.ok, .tag.resolved { background:rgba(52,211,153,.14); color:var(--green); }
  .tag.flagged, .tag.open { background:rgba(251,191,36,.14); color:var(--amber); }
  .tag.triaged { background:rgba(56,189,248,.14); color:var(--cyan); }
  .tag.banned, .tag.spam { background:rgba(248,113,113,.15); color:var(--red); }
  button.act, button.btn { background:#17213a; color:var(--ink); border:1px solid #26334f; border-radius:7px; padding:4px 9px; font:inherit; font-size:11.5px; font-weight:600; cursor:pointer; margin-left:3px; }
  button.act:hover, button.btn:hover { border-color:var(--cyan); }
  button.act.danger { color:#fca5a5; border-color:#4a2330; } button.act.danger:hover { background:#3a1620; border-color:var(--red); }
  button.act.ok { color:#86efac; border-color:#1f4636; }
  button.btn.primary { background:var(--cyan); color:#05121f; border-color:var(--cyan); padding:8px 14px; font-size:13px; }
  .empty { color:var(--mut); text-align:center; padding:22px; font-size:13px; }
  .ban-form { display:flex; gap:8px; flex-wrap:wrap; align-items:center; background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:14px; margin-bottom:14px; }
  .ban-form input.txt { flex:1; min-width:200px; }
  .two { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  #toast { position:fixed; right:20px; bottom:20px; background:var(--panel2); border:1px solid var(--line); border-left:3px solid var(--green); padding:11px 16px; border-radius:10px; font-size:13px; opacity:0; transform:translateY(10px); transition:all .2s; pointer-events:none; z-index:50; }
  #toast.show { opacity:1; transform:none; } #toast.err { border-left-color:var(--red); }
  tr.dim { opacity:.4; }
  @media (max-width: 960px) { .grid, .two { grid-template-columns:1fr; } input.search { width:100%; } .hdr-right { margin-left:0; } }
</style></head>
<body>
<header><div class="hdr">
  <div class="brand"><span class="dot"></span>Krillion Admin <small>traffic · bugs · moderation</small></div>
  <nav class="tabs" id="tabs">
    <button data-tab="overview" class="on">Overview</button>
    <button data-tab="users">Users <span class="badge">${usersRes.results.length}</span></button>
    <button data-tab="bugs">Bugs <span class="badge ${(openBugs?.c ?? 0) > 0 ? 'hot' : ''}">${openBugs?.c ?? 0}</span></button>
    <button data-tab="abuse">Abuse <span class="badge ${altCount + (flagged?.c ?? 0) > 0 ? 'hot' : ''}">${altCount + (flagged?.c ?? 0)}</span></button>
    <button data-tab="events">Events</button>
  </nav>
  <div class="hdr-right"><span class="upd" id="upd" data-ts="${now}">updated just now</span><button class="btn" id="refresh">Refresh</button></div>
</div></header>

<main>
<section class="tab on" id="tab-overview">
  <div class="kpis">
    ${kpi('Total users', totals?.c, `+${newUsers?.c ?? 0} new in 24h`, 'cyan')}
    ${kpi('DAU', dau?.c, 'active last 24h')}
    ${kpi('WAU', wau?.c, 'active last 7d')}
    ${kpi('MAU', mau?.c, 'active last 30d')}
    ${kpi('Games (24h)', games24?.c, `${events24} events total`, 'green')}
    ${kpi('Open bugs', openBugs?.c, 'awaiting triage', (openBugs?.c ?? 0) > 0 ? 'amber' : '')}
    ${kpi('Flagged', flagged?.c, `${altCount} shared IP/device clusters`, (flagged?.c ?? 0) > 0 ? 'red' : '')}
    ${kpi('Active bans', bansRes.results.length, 'IP · UID · device')}
  </div>
  <div class="grid">
    <div class="card"><h3>Traffic — last 24h <span>${events24} events · peak ${maxHour === 1 && events24 === 0 ? 0 : maxHour}/h</span></h3>
      <svg class="spark" viewBox="0 0 288 80" preserveAspectRatio="none">${sparkBars}</svg>
      <div class="spark-axis"><span>24h ago</span><span>12h ago</span><span>now</span></div>
    </div>
    <div class="card"><h3>Event mix (24h)</h3>${barList(eventMixRes.results.map(r => ({ label: r.event, c: r.c })))}</div>
    <div class="card"><h3>Countries (30d)</h3>${barList(countryRes.results.map(r => ({ label: r.country || 'Unknown', c: r.c })))}</div>
  </div>
  <div class="card"><h3>Latest bug reports <span><a href="#" data-goto="bugs" style="color:var(--cyan)">view all →</a></span></h3>
    <div class="tbl-wrap" style="max-height:320px"><table><thead><tr><th>Bug</th><th>Category</th><th>Details</th><th>Reporter</th><th>Status</th><th></th></tr></thead>
    <tbody>${bugRows.split('</tr>').slice(0, 5).join('</tr>') || `<tr><td colspan="6" class="empty">No bug reports yet</td></tr>`}</tbody></table></div>
  </div>
</section>

<section class="tab" id="tab-users">
  <div class="toolbar"><h2>Users</h2>
    <div class="chips" data-filter="users">
      <button class="chip on" data-status="all">All</button><button class="chip" data-status="ok">OK</button>
      <button class="chip" data-status="flagged">Flagged</button><button class="chip" data-status="banned">Banned</button>
    </div>
    <input class="search" data-search="users" placeholder="Search UID, handle, IP, country, device…">
  </div>
  <div class="tbl-wrap"><table id="tbl-users"><thead><tr><th>User</th><th>IP / Geo</th><th>Device</th><th>Sess</th><th>Games</th><th>Events</th><th>Bugs</th><th>First seen</th><th>Last seen</th><th>Status</th><th></th></tr></thead>
  <tbody>${userRows || `<tr><td colspan="11" class="empty">No users yet</td></tr>`}</tbody></table></div>
</section>

<section class="tab" id="tab-bugs">
  <div class="toolbar"><h2>Bug reports</h2>
    <div class="chips" data-filter="bugs">
      <button class="chip on" data-status="all">All</button><button class="chip" data-status="open">Open</button>
      <button class="chip" data-status="triaged">Triaged</button><button class="chip" data-status="resolved">Resolved</button><button class="chip" data-status="spam">Spam</button>
    </div>
    <input class="search" data-search="bugs" placeholder="Search bug ID, prompt, message, UID…">
  </div>
  <div class="tbl-wrap"><table id="tbl-bugs"><thead><tr><th>Bug</th><th>Category / Prompt</th><th>Details</th><th>Reporter</th><th>Status</th><th></th></tr></thead>
  <tbody>${bugRows || `<tr><td colspan="6" class="empty">No bug reports yet</td></tr>`}</tbody></table></div>
</section>

<section class="tab" id="tab-abuse">
  <div class="toolbar"><h2>Abuse & moderation</h2></div>
  <form class="ban-form" id="ban-form">
    <select name="kind"><option value="ip">IP address</option><option value="uid">User ID (OK-…)</option><option value="device">Device (DEV-…)</option></select>
    <input class="txt" name="value" placeholder="Value to ban, e.g. 203.0.113.7 or OK-ABCD1234" required>
    <input class="txt" name="reason" placeholder="Reason (optional)" style="max-width:240px">
    <button class="btn primary" type="submit">Add ban</button>
  </form>
  <div class="two">
    <div class="card"><h3>Shared devices <span>possible alts</span></h3>
      <div class="tbl-wrap" style="max-height:300px"><table><thead><tr><th>Device</th><th>Users</th><th>UIDs</th><th></th></tr></thead><tbody>${clusterRows(sharedDevRes.results, 'device')}</tbody></table></div></div>
    <div class="card"><h3>Shared IPs <span>possible alts / same network</span></h3>
      <div class="tbl-wrap" style="max-height:300px"><table><thead><tr><th>IP</th><th>Users</th><th>UIDs</th><th></th></tr></thead><tbody>${clusterRows(sharedIpRes.results, 'ip')}</tbody></table></div></div>
  </div>
  <div class="card" style="margin-top:12px"><h3>Active bans <span>${bansRes.results.length}</span></h3>
    <div class="tbl-wrap"><table><thead><tr><th>Kind</th><th>Value</th><th>Reason</th><th>Created</th><th></th></tr></thead>
    <tbody>${banRows || `<tr><td colspan="5" class="empty">No active bans</td></tr>`}</tbody></table></div></div>
</section>

<section class="tab" id="tab-events">
  <div class="toolbar"><h2>Recent events</h2><input class="search" data-search="events" placeholder="Filter by UID, event, country…"></div>
  <div class="tbl-wrap"><table id="tbl-events"><thead><tr><th>When</th><th>Event</th><th>UID</th><th>Country</th><th>Payload</th></tr></thead>
  <tbody>${eventRows || `<tr><td colspan="5" class="empty">No events yet</td></tr>`}</tbody></table></div>
</section>
</main>
<div id="toast"></div>

<script>
const KEY = ${JSON.stringify(key).replace(/</g, '\\u003c')};
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

function toast(msg, err) {
  const t = $('#toast'); t.textContent = msg; t.className = 'show' + (err ? ' err' : '');
  clearTimeout(t._h); t._h = setTimeout(() => (t.className = ''), 2200);
}
function rel(ts) {
  const s = Math.round((Date.now() - ts) / 1000);
  if (s < 60) return s + 's ago'; const m = Math.round(s / 60); if (m < 60) return m + 'm ago';
  const h = Math.round(m / 60); if (h < 48) return h + 'h ago'; return Math.round(h / 24) + 'd ago';
}
function tickTimes() {
  $$('.ts[data-ts]').forEach(el => { el.textContent = rel(Number(el.dataset.ts)); });
  const u = $('#upd'); u.textContent = 'updated ' + rel(Number(u.dataset.ts));
}
tickTimes(); setInterval(tickTimes, 30000);

function showTab(name) {
  $$('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === name));
  $$('.tab').forEach(s => s.classList.toggle('on', s.id === 'tab-' + name));
  history.replaceState(null, '', location.pathname + location.search + '#' + name);
}
$$('#tabs button').forEach(b => b.addEventListener('click', () => showTab(b.dataset.tab)));
$$('[data-goto]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); showTab(a.dataset.goto); }));
if (location.hash && $('#tab-' + location.hash.slice(1))) showTab(location.hash.slice(1));

const filters = {};
function applyFilter(name) {
  const tbl = $('#tbl-' + name); if (!tbl) return;
  const f = filters[name] || { q: '', status: 'all' };
  $$('tbody tr', tbl).forEach(tr => {
    if (!tr.dataset.search) return;
    const okQ = !f.q || tr.dataset.search.includes(f.q);
    const okS = f.status === 'all' || tr.dataset.status === f.status;
    tr.style.display = okQ && okS ? '' : 'none';
  });
}
$$('input.search').forEach(inp => inp.addEventListener('input', () => {
  const n = inp.dataset.search; filters[n] = { ...(filters[n] || { status: 'all' }), q: inp.value.trim().toLowerCase() }; applyFilter(n);
}));
$$('.chips').forEach(group => group.addEventListener('click', e => {
  const c = e.target.closest('.chip'); if (!c) return;
  $$('.chip', group).forEach(x => x.classList.toggle('on', x === c));
  const n = group.dataset.filter; filters[n] = { ...(filters[n] || { q: '' }), status: c.dataset.status }; applyFilter(n);
}));

async function api(path, body) {
  const r = await fetch(path + '?key=' + encodeURIComponent(KEY), {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error('HTTP ' + r.status);
}
function reloadSoon() { setTimeout(() => location.reload(), 700); }

document.addEventListener('click', async e => {
  const b = e.target.closest('button.act'); if (!b) return;
  const d = b.dataset;
  try {
    if (d.action === 'ban') {
      if (!d.value || d.value === 'unknown') return toast('Nothing to ban', true);
      const reason = prompt('Ban ' + d.kind + ' ' + d.value + '? Optional reason:', 'manual');
      if (reason === null) return;
      await api('/api/admin/ban', { kind: d.kind, value: d.value, reason: reason || 'manual' });
      toast('Banned ' + d.kind + ' ' + d.value);
    } else if (d.action === 'unban') {
      await api('/api/admin/unban', { kind: d.kind, value: d.value });
      toast('Unbanned ' + d.kind + ' ' + d.value);
    } else if (d.action === 'bug') {
      await api('/api/admin/bug-status', { bugId: d.id, status: d.status });
      const row = b.closest('tr'); const tag = row && $('.tag', row);
      if (tag) { tag.className = 'tag ' + d.status; tag.textContent = d.status; row.dataset.status = d.status; }
      toast(d.id + ' → ' + d.status);
      return;
    }
    b.closest('tr')?.classList.add('dim'); reloadSoon();
  } catch (err) { toast('Action failed: ' + err.message, true); }
});

$('#ban-form').addEventListener('submit', async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  try {
    await api('/api/admin/ban', { kind: fd.get('kind'), value: String(fd.get('value')).trim(), reason: String(fd.get('reason') || 'manual') });
    toast('Ban added'); reloadSoon();
  } catch (err) { toast('Ban failed: ' + err.message, true); }
});
$('#refresh').addEventListener('click', () => location.reload());
</script>
</body></html>`;

  return new Response(html, {
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Robots-Tag': 'noindex',
      'Referrer-Policy': 'no-referrer',
    },
  });
}


export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    const cors = corsHeaders(req, env);

    if (req.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: cors });
    }
    if (req.method === 'POST' && url.pathname === '/api/event') {
      return handleEvent(req, env, cors);
    }
    if (req.method === 'POST' && url.pathname === '/api/bug') {
      return handleBug(req, env, cors);
    }
    if (url.pathname === '/admin' || url.pathname.startsWith('/api/admin/')) {
      if (!checkAdminAuth(req, env, url)) {
        return jsonResp({ error: 'unauthorized' }, 401);
      }
      if (req.method === 'GET' && url.pathname === '/admin') {
        return renderAdminDashboard(env, url.searchParams.get('key') || '');
      }
      const body = (await req.json().catch(() => ({}))) as Record<string, string>;
      if (url.pathname === '/api/admin/ban' && body.kind && body.value) {
        await env.DB
          .prepare(`INSERT OR REPLACE INTO bans (kind, value, reason, created_at) VALUES (?, ?, ?, ?)`)
          .bind(body.kind, body.value, body.reason || 'manual', Date.now())
          .run();
        if (body.kind === 'uid') {
          await env.DB.prepare(`UPDATE users SET status = 'banned' WHERE uid = ?`).bind(body.value).run();
        } else if (body.kind === 'ip') {
          await env.DB.prepare(`UPDATE users SET status = 'banned' WHERE last_ip = ?`).bind(body.value).run();
        }
        return jsonResp({ ok: true });
      }
      if (url.pathname === '/api/admin/unban' && body.kind && body.value) {
        await env.DB.prepare(`DELETE FROM bans WHERE kind = ? AND value = ?`).bind(body.kind, body.value).run();
        if (body.kind === 'uid') {
          await env.DB.prepare(`UPDATE users SET status = 'ok', flag_reason = '' WHERE uid = ?`).bind(body.value).run();
        }
        return jsonResp({ ok: true });
      }
      if (url.pathname === '/api/admin/bug-status' && body.bugId && body.status) {
        await env.DB.prepare(`UPDATE bugs SET status = ? WHERE bug_id = ?`).bind(body.status, body.bugId).run();
        return jsonResp({ ok: true });
      }
    }
    return jsonResp({ ok: true, service: 'olympiad-krillion-telemetry' }, 200, cors);
  },
};
