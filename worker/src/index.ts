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
    body = (await req.json()) as Record<string, unknown>;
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
    body = (await req.json()) as Record<string, unknown>;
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
  const [totals, dau, wau, mau, openBugs, usersRes, bugsRes, bansRes] = await Promise.all([
    env.DB.prepare(`SELECT COUNT(*) AS c FROM users`).first<{ c: number }>(),
    env.DB.prepare(`SELECT COUNT(*) AS c FROM users WHERE last_seen > ?`).bind(now - 86_400_000).first<{ c: number }>(),
    env.DB.prepare(`SELECT COUNT(*) AS c FROM users WHERE last_seen > ?`).bind(now - 7 * 86_400_000).first<{ c: number }>(),
    env.DB.prepare(`SELECT COUNT(*) AS c FROM users WHERE last_seen > ?`).bind(now - 30 * 86_400_000).first<{ c: number }>(),
    env.DB.prepare(`SELECT COUNT(*) AS c FROM bugs WHERE status = 'open'`).first<{ c: number }>(),
    env.DB.prepare(`SELECT * FROM users ORDER BY last_seen DESC LIMIT 100`).all(),
    env.DB.prepare(`SELECT * FROM bugs ORDER BY ts DESC LIMIT 80`).all(),
    env.DB.prepare(`SELECT * FROM bans ORDER BY created_at DESC LIMIT 100`).all(),
  ]);

  const html = `<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Olympiad Krillion — Traffic & Bug Admin</title>
<style>
  body { font-family: ui-sans-serif, system-ui, sans-serif; background: #090d16; color: #e2e8f0; margin: 0; padding: 24px; }
  h1, h2 { margin: 0 0 12px; font-weight: 700; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin-bottom: 24px; }
  .kpi { background: #111827; border: 1px solid #1f2937; border-radius: 10px; padding: 14px; }
  .kpi .lbl { font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: #94a3b8; }
  .kpi .val { font-size: 28px; font-weight: 800; color: #38bdf8; margin-top: 4px; }
  section { margin-bottom: 28px; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; background: #111827; border-radius: 10px; overflow: hidden; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #1f2937; vertical-align: top; }
  th { color: #94a3b8; font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; background: #0f172a; }
  .mono { font-family: ui-monospace, monospace; font-size: 11.5px; }
  .tag { display: inline-block; padding: 2px 6px; border-radius: 5px; font-size: 10.5px; font-weight: 700; }
  .tag.ok, .tag.resolved { background: #064e3b; color: #6ee7b7; }
  .tag.flagged, .tag.open { background: #78350f; color: #fde68a; }
  .tag.banned, .tag.spam { background: #7f1d1d; color: #fecaca; }
  button { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; padding: 3px 8px; font-size: 11px; cursor: pointer; margin: 1px; }
  button:hover { border-color: #38bdf8; }
  button.danger { border-color: #991b1b; color: #fca5a5; }
</style></head>
<body>
<h1>Olympiad Krillion — Traffic &amp; Bug Pipeline</h1>
<div class="kpis">
  <div class="kpi"><div class="lbl">Total #Users</div><div class="val">${totals?.c ?? 0}</div></div>
  <div class="kpi"><div class="lbl">DAU (24h)</div><div class="val">${dau?.c ?? 0}</div></div>
  <div class="kpi"><div class="lbl">WAU (7d)</div><div class="val">${wau?.c ?? 0}</div></div>
  <div class="kpi"><div class="lbl">MAU (30d)</div><div class="val">${mau?.c ?? 0}</div></div>
  <div class="kpi"><div class="lbl">Open Bugs</div><div class="val">${openBugs?.c ?? 0}</div></div>
  <div class="kpi"><div class="lbl">Active Bans</div><div class="val">${bansRes.results.length}</div></div>
</div>

<section>
<h2>Bug Reports (${bugsRes.results.length})</h2>
<table>
<thead><tr><th>Bug ID</th><th>When</th><th>UID / IP</th><th>Category &amp; Prompt</th><th>Details</th><th>Status</th><th>Actions</th></tr></thead>
<tbody>
${bugsRes.results.map((b: Record<string, unknown>) => `<tr>
  <td class="mono">${esc(b.bug_id)}</td>
  <td class="mono">${new Date(Number(b.ts)).toISOString().slice(0, 16).replace('T', ' ')}</td>
  <td class="mono">${esc(b.uid)}<br>${esc(b.ip)} (${esc(b.country)})<br>${esc(b.device_sig)}</td>
  <td><strong>${esc(b.category)}</strong><br><span class="mono">${esc(b.prompt_id)}</span>${b.typed_answer ? `<br>Typed: <code>${esc(b.typed_answer)}</code>` : ''}</td>
  <td>${esc(b.message)}</td>
  <td><span class="tag ${esc(b.status)}">${esc(b.status)}</span></td>
  <td>
    <button onclick="setBug('${esc(b.bug_id)}','resolved')">Resolve</button>
    <button class="danger" onclick="setBug('${esc(b.bug_id)}','spam')">Spam</button>
    <button class="danger" onclick="ban('ip','${esc(b.ip)}','bug_spam')">Ban IP</button>
  </td>
</tr>`).join('')}
</tbody></table>
</section>

<section>
<h2>Recent Users (${usersRes.results.length})</h2>
<table>
<thead><tr><th>UID</th><th>Handle</th><th>Last IP / Geo</th><th>Device Sig</th><th>Games / Events / Bugs</th><th>Last Seen</th><th>Status</th><th>Moderation</th></tr></thead>
<tbody>
${usersRes.results.map((u: Record<string, unknown>) => `<tr>
  <td class="mono">${esc(u.uid)}</td>
  <td>${esc(u.last_handle || '—')}</td>
  <td class="mono">${esc(u.last_ip)} ${esc(u.country)} ${esc(u.asn)}</td>
  <td class="mono">${esc(u.device_sig)}</td>
  <td class="mono">${esc(u.games)}g / ${esc(u.events)}e / ${esc(u.bugs)}b</td>
  <td class="mono">${new Date(Number(u.last_seen)).toISOString().slice(0, 16).replace('T', ' ')}</td>
  <td><span class="tag ${esc(u.status)}">${esc(u.status)}</span> ${esc(u.flag_reason)}</td>
  <td>
    <button class="danger" onclick="ban('ip','${esc(u.last_ip)}','manual')">Ban IP</button>
    <button class="danger" onclick="ban('uid','${esc(u.uid)}','manual')">Ban UID</button>
    <button class="danger" onclick="ban('device','${esc(u.device_sig)}','manual')">Ban Device</button>
  </td>
</tr>`).join('')}
</tbody></table>
</section>

<section>
<h2>Active Bans (${bansRes.results.length})</h2>
<table>
<thead><tr><th>Kind</th><th>Value</th><th>Reason</th><th>Created</th><th>Action</th></tr></thead>
<tbody>
${bansRes.results.map((x: Record<string, unknown>) => `<tr>
  <td class="mono">${esc(x.kind)}</td>
  <td class="mono">${esc(x.value)}</td>
  <td>${esc(x.reason)}</td>
  <td class="mono">${new Date(Number(x.created_at)).toISOString().slice(0, 16).replace('T', ' ')}</td>
  <td><button onclick="unban('${esc(x.kind)}','${esc(x.value)}')">Unban</button></td>
</tr>`).join('')}
</tbody></table>
</section>

<script>
const KEY = ${JSON.stringify(key)};
async function api(path, body) {
  await fetch(path + '?key=' + encodeURIComponent(KEY), {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
  });
  location.reload();
}
const ban = (kind, value, reason) => api('/api/admin/ban', { kind, value, reason });
const unban = (kind, value) => api('/api/admin/unban', { kind, value });
const setBug = (bugId, status) => api('/api/admin/bug-status', { bugId, status });
</script>
</body></html>`;

  return new Response(html, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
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
