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
  const cf = (req as unknown as {
    cf?: { country?: string; region?: string; regionCode?: string; city?: string; asn?: number };
  }).cf;
  const country = cf?.country || req.headers.get('CF-IPCountry') || '';
  const region = (cf?.region || cf?.regionCode || '').slice(0, 64);
  const city = (cf?.city || '').slice(0, 64);
  const asn = cf?.asn ? `AS${cf.asn}` : '';
  const ua = (req.headers.get('User-Agent') || '').slice(0, 180);
  return { ip, country, region, city, asn, ua };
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
  const payloadStr = JSON.stringify(payloadObj).slice(0, 2400);
  if (!uid || !event) return jsonResp({ error: 'missing uid/event' }, 400, cors);

  const now = Date.now();
  const { ip, country, region, city, asn, ua } = getClientMeta(req);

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
      `INSERT INTO users (uid, first_seen, last_seen, last_ip, country, region, city, asn, device_sig, last_handle, sessions, games, bugs, events, status, flag_reason)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, 'ok', '')
       ON CONFLICT(uid) DO UPDATE SET
         last_seen = excluded.last_seen,
         last_ip = excluded.last_ip,
         country = COALESCE(NULLIF(excluded.country, ''), users.country),
         region = COALESCE(NULLIF(excluded.region, ''), users.region),
         city = COALESCE(NULLIF(excluded.city, ''), users.city),
         asn = COALESCE(NULLIF(excluded.asn, ''), users.asn),
         device_sig = COALESCE(NULLIF(excluded.device_sig, ''), users.device_sig),
         last_handle = COALESCE(NULLIF(excluded.last_handle, ''), users.last_handle),
         sessions = users.sessions + excluded.sessions,
         games = users.games + excluded.games,
         events = users.events + 1`,
    )
    .bind(uid, now, now, ip, country, region, city, asn, deviceSig, handle, incSess, incGame)
    .run();

  await env.DB
    .prepare(`INSERT INTO events (ts, uid, sid, event, payload, ip, country, region, city, device_sig, ua) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
    .bind(now, uid, sid, event, payloadStr, ip, country, region, city, deviceSig, ua)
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
  const { ip, country, region, city, asn } = getClientMeta(req);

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
      `INSERT INTO users (uid, first_seen, last_seen, last_ip, country, region, city, asn, device_sig, last_handle, sessions, games, bugs, events, status, flag_reason)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', 0, 0, 1, 1, 'ok', '')
       ON CONFLICT(uid) DO UPDATE SET
         last_seen = excluded.last_seen,
         last_ip = excluded.last_ip,
         country = COALESCE(NULLIF(excluded.country, ''), users.country),
         region = COALESCE(NULLIF(excluded.region, ''), users.region),
         city = COALESCE(NULLIF(excluded.city, ''), users.city),
         device_sig = COALESCE(NULLIF(excluded.device_sig, ''), users.device_sig),
         bugs = users.bugs + 1,
         events = users.events + 1`,
    )
    .bind(uid, now, now, ip, country, region, city, asn, deviceSig)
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
    q(`SELECT country, region, COUNT(*) AS c FROM users WHERE last_seen > ? GROUP BY country, region ORDER BY c DESC LIMIT 12`, now - 30 * DAY).all<{ country: string; region: string; c: number }>(),
    env.DB.prepare(`SELECT * FROM users ORDER BY last_seen DESC LIMIT 250`).all(),
    env.DB.prepare(`SELECT * FROM bugs ORDER BY ts DESC LIMIT 200`).all(),
    env.DB.prepare(`SELECT * FROM bans ORDER BY created_at DESC LIMIT 200`).all(),
    env.DB.prepare(`SELECT ts, uid, event, country, region, city, payload FROM events ORDER BY ts DESC LIMIT 80`).all(),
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
    const hgt = x.c === 0 ? 2 : Math.max(4, Math.round((x.c / maxHour) * 84));
    const label = new Date(dayAgo + i * 3_600_000).toISOString().slice(11, 16);
    const active = x.c > 0 ? ' class="lit"' : '';
    return `<rect${active} x="${i * 14 + 2}" y="${92 - hgt}" width="9" height="${hgt}" rx="1.5"><title>${label} UTC — ${x.c} events · ${x.u} users</title></rect>`;
  }).join('');

  const barList = (rows: { label: string; c: number }[], emptyCopy: string) => {
    const mx = Math.max(1, ...rows.map(r => r.c));
    if (!rows.length) return `<div class="empty-inline">${emptyCopy}</div>`;
    return rows.map(r => `<div class="meter-row">
      <span class="meter-lbl">${esc(r.label || 'Unknown')}</span>
      <span class="meter-track"><span class="meter-fill" style="width:${Math.round((r.c / mx) * 100)}%"></span></span>
      <span class="meter-val">${r.c}</span>
    </div>`).join('');
  };

  const fmtTs = (ts: unknown) => {
    const n = Number(ts);
    return `<span class="ts" data-ts="${n}" title="${new Date(n).toISOString().replace('T', ' ').slice(0, 19)} UTC">${new Date(n).toISOString().slice(5, 16).replace('T', ' ')}</span>`;
  };
  const btn = (action: string, attrs: Record<string, unknown>, label: string, cls = '') =>
    `<button class="act ${cls}" data-action="${action}" ${Object.entries(attrs).map(([k, v]) => `data-${k}="${esc(v)}"`).join(' ')}>${label}</button>`;

  const fmtRegionKey = (country: unknown, region: unknown) => {
    const c = String(country || '').trim();
    const r = String(region || '').trim();
    if (c && r) return `${c} · ${r}`;
    return c || r || 'Unknown';
  };

  const regionCounts = new Map<string, number>();
  for (const u of usersRes.results as Record<string, unknown>[]) {
    const rk = fmtRegionKey(u.country, u.region);
    regionCounts.set(rk, (regionCounts.get(rk) ?? 0) + 1);
  }
  const regionOptions = Array.from(regionCounts.entries())
    .sort((a, b) => b[1] - a[1])
    .map(([rk, c]) => `<option value="${esc(rk.toLowerCase())}">${esc(rk)} (${c})</option>`)
    .join('');

  const userRows = usersRes.results.map((u: Record<string, unknown>) => {
    const status = String(u.status || 'ok');
    const rk = fmtRegionKey(u.country, u.region);
    const loc = [u.city, u.region, u.country].filter(Boolean).join(', ') || '—';
    const search = [u.uid, u.last_handle, u.last_ip, u.country, u.region, u.city, u.asn, u.device_sig, u.flag_reason].join(' ').toLowerCase();
    return `<tr data-status="${esc(status)}" data-region="${esc(rk.toLowerCase())}" data-search="${esc(search)}">
      <td><div class="mono primary-cell">${esc(u.uid)}</div><div class="sub">${esc(u.last_handle || 'anonymous')}</div></td>
      <td><div class="mono">${esc(u.last_ip)}</div><div class="sub">${esc(loc)} · ${esc(u.asn || '—')}</div></td>
      <td class="mono muted">${esc(u.device_sig)}</td>
      <td class="num">${esc(u.sessions)}</td>
      <td class="num">${esc(u.games)}</td>
      <td class="num">${esc(u.events)}</td>
      <td class="num">${esc(u.bugs)}</td>
      <td>${fmtTs(u.last_seen)}</td>
      <td><span class="pill ${esc(status)}">${esc(status)}</span>${u.flag_reason ? `<div class="sub">${esc(u.flag_reason)}</div>` : ''}</td>
      <td class="actions">
        ${btn('inspect', { uid: u.uid }, 'Inspect')}
        ${status === 'banned'
          ? btn('unban', { kind: 'uid', value: u.uid }, 'Unban')
          : btn('ban', { kind: 'uid', value: u.uid }, 'Ban UID', 'danger')}
        ${btn('ban', { kind: 'ip', value: u.last_ip }, 'Ban IP', 'danger')}
        ${btn('ban', { kind: 'device', value: u.device_sig }, 'Ban Dev', 'danger')}
      </td></tr>`;
  }).join('');

  const bugRows = bugsRes.results.map((b: Record<string, unknown>) => {
    const status = String(b.status || 'open');
    const search = [b.bug_id, b.uid, b.category, b.prompt_id, b.prompt_title, b.typed_answer, b.message, b.ip, b.country].join(' ').toLowerCase();
    return `<tr data-status="${esc(status)}" data-search="${esc(search)}">
      <td><div class="mono primary-cell">${esc(b.bug_id)}</div><div class="sub">${fmtTs(b.ts)}</div></td>
      <td><div class="cat-lbl">${esc(b.category)}</div>${b.prompt_id ? `<div class="mono sub">${esc(b.prompt_id)}</div>` : ''}${b.typed_answer ? `<div class="sub">typed <code>${esc(b.typed_answer)}</code></div>` : ''}</td>
      <td class="msg">${esc(b.message)}<div class="sub">${esc(b.mode)} · ${esc(b.viewport)}</div></td>
      <td><div class="mono">${esc(b.uid)}</div><div class="sub">${esc(b.ip)} · ${esc(b.country || '—')}</div></td>
      <td><span class="pill ${esc(status)}">${esc(status)}</span></td>
      <td class="actions">
        ${btn('bug', { id: b.bug_id, status: 'triaged' }, 'Triage')}
        ${btn('bug', { id: b.bug_id, status: 'resolved' }, 'Resolve', 'ok')}
        ${btn('bug', { id: b.bug_id, status: 'spam' }, 'Spam', 'danger')}
        ${btn('ban', { kind: 'ip', value: b.ip }, 'Ban IP', 'danger')}
      </td></tr>`;
  }).join('');

  const banRows = bansRes.results.map((x: Record<string, unknown>) => `<tr data-search="${esc([x.kind, x.value, x.reason].join(' ').toLowerCase())}">
      <td><span class="pill banned">${esc(x.kind)}</span></td>
      <td class="mono primary-cell">${esc(x.value)}</td>
      <td>${esc(x.reason)}</td>
      <td>${fmtTs(x.created_at)}</td>
      <td class="actions">${btn('unban', { kind: x.kind, value: x.value }, 'Revoke')}</td></tr>`).join('');

  const eventRows = eventsRes.results.map((e: Record<string, unknown>) => {
    const loc = [e.city, e.region, e.country].filter(Boolean).join(', ') || '—';
    return `<tr data-search="${esc([e.uid, e.event, e.country, e.region, e.city, e.payload].join(' ').toLowerCase())}">
      <td>${fmtTs(e.ts)}</td>
      <td><span class="mono event-name">${esc(e.event)}</span></td>
      <td class="mono">${esc(e.uid)}</td>
      <td class="mono muted">${esc(loc)}</td>
      <td class="mono muted payload">${esc(e.payload)}</td></tr>`;
  }).join('');

  const clusterRows = (rows: { v: string; c: number; uids: string }[], kind: string) =>
    rows.length
      ? rows.map(r => `<tr><td class="mono primary-cell">${esc(r.v)}</td><td class="num">${r.c}</td><td class="mono muted">${esc(r.uids)}</td>
          <td class="actions">${btn('ban', { kind, value: r.v }, `Ban ${kind === 'ip' ? 'IP' : 'Device'}`, 'danger')}</td></tr>`).join('')
      : `<tr><td colspan="4" class="empty-cell">No shared ${kind === 'ip' ? 'IP addresses' : 'device signatures'} detected across distinct UIDs.</td></tr>`;

  const altCount = sharedDevRes.results.length + sharedIpRes.results.length;
  const recentBugPreview = bugsRes.results.slice(0, 6).map((b: Record<string, unknown>) => {
    const status = String(b.status || 'open');
    return `<tr>
      <td class="mono primary-cell">${esc(b.bug_id)}</td>
      <td>${esc(b.category)}</td>
      <td class="msg">${esc(b.message)}</td>
      <td class="mono muted">${esc(b.uid)}</td>
      <td><span class="pill ${esc(status)}">${esc(status)}</span></td>
      <td class="actions">${btn('bug', { id: b.bug_id, status: 'resolved' }, 'Resolve', 'ok')}</td>
    </tr>`;
  }).join('');

  const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Olympiad Krillion · Telemetry &amp; Moderation</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #09090b;
    --surface: #0f0f12;
    --surface-hover: #141418;
    --line: #202026;
    --line-strong: #2e2e36;
    --ink: #f4f4f5;
    --ink-2: #a1a1aa;
    --ink-3: #71717a;
    --accent: #10b981;
    --accent-dim: rgba(16, 185, 129, 0.12);
    --amber: #d97706;
    --amber-dim: rgba(217, 119, 6, 0.14);
    --rose: #e11d48;
    --rose-dim: rgba(225, 29, 72, 0.14);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink); font: 13.5px/1.5 'Geist', -apple-system, BlinkMacSystemFont, sans-serif; -webkit-font-smoothing: antialiased; min-height: 100dvh; }
  .mono, code, .ts, .num, .meter-val, .kpi-val { font-family: 'Geist Mono', ui-monospace, SFMono-Regular, monospace; font-variant-numeric: tabular-nums; }
  .mono, code, .ts { font-size: 12px; }
  code { background: #18181b; border: 1px solid var(--line); padding: 1px 5px; border-radius: 4px; color: var(--ink); }

  /* Layout shell: slim left rail + spacious main canvas */
  .shell { display: grid; grid-template-columns: 224px minmax(0, 1fr); min-height: 100dvh; }
  aside { border-right: 1px solid var(--line); padding: 24px 16px; display: flex; flex-direction: column; gap: 24px; position: sticky; top: 0; height: 100dvh; background: var(--bg); }
  .brand { padding: 0 8px; }
  .brand-title { font-size: 14px; font-weight: 600; letter-spacing: -0.02em; color: var(--ink); display: flex; align-items: center; gap: 8px; }
  .brand-dot { width: 7px; height: 7px; border-radius: 999px; background: var(--accent); flex-shrink: 0; }
  .brand-sub { font-size: 11.5px; color: var(--ink-3); margin-top: 3px; }

  nav.rail { display: flex; flex-direction: column; gap: 2px; }
  nav.rail button { display: flex; align-items: center; justify-content: space-between; width: 100%; text-align: left; background: transparent; border: 1px solid transparent; color: var(--ink-2); padding: 8px 10px; border-radius: 7px; font: inherit; font-size: 13px; font-weight: 500; cursor: pointer; transition: background 0.16s cubic-bezier(0.16,1,0.3,1), color 0.16s; }
  nav.rail button:hover { background: var(--surface); color: var(--ink); }
  nav.rail button.on { background: var(--surface); border-color: var(--line); color: var(--ink); }
  nav.rail button:active { transform: translateY(1px) scale(0.99); }
  .cnt { font-family: 'Geist Mono', monospace; font-size: 11px; color: var(--ink-3); font-variant-numeric: tabular-nums; }
  .cnt.hot { color: #fbbf24; }

  .rail-foot { margin-top: auto; padding: 12px 8px 0; border-top: 1px solid var(--line); display: flex; flex-direction: column; gap: 8px; }
  .upd { font-family: 'Geist Mono', monospace; font-size: 11px; color: var(--ink-3); }

  main { max-width: 1240px; width: 100%; padding: 32px 40px 64px; }
  .tab { display: none; }
  .tab.on { display: block; animation: fadeIn 0.2s cubic-bezier(0.16, 1, 0.3, 1); }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }

  /* Page header */
  .page-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; padding-bottom: 20px; border-bottom: 1px solid var(--line); margin-bottom: 28px; flex-wrap: wrap; }
  .page-eyebrow { font-family: 'Geist Mono', monospace; font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--ink-3); margin-bottom: 4px; }
  .page-head h1 { margin: 0; font-size: 22px; font-weight: 600; letter-spacing: -0.025em; line-height: 1.2; }

  /* Hairline-divided KPI strip (anti-card overuse) */
  .kpi-strip { display: grid; grid-template-columns: repeat(4, 1fr); border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); margin-bottom: 32px; }
  .kpi-cell { padding: 18px 20px 18px 0; border-right: 1px solid var(--line); padding-left: 20px; }
  .kpi-cell:first-child { padding-left: 0; }
  .kpi-cell:nth-child(4n) { border-right: 0; }
  .kpi-cell:nth-child(n+5) { border-top: 1px solid var(--line); }
  .kpi-cell:nth-child(5) { padding-left: 0; }
  .kpi-lbl { font-size: 11.5px; color: var(--ink-3); font-weight: 500; }
  .kpi-val { font-size: 28px; font-weight: 600; letter-spacing: -0.03em; color: var(--ink); margin-top: 4px; line-height: 1.1; }
  .kpi-val.accent { color: var(--accent); }
  .kpi-val.warn { color: #f59e0b; }
  .kpi-val.danger { color: #fb7185; }
  .kpi-sub { font-size: 11.5px; color: var(--ink-3); margin-top: 5px; }

  /* Asymmetric 2fr / 1fr telemetry band */
  .telemetry-grid { display: grid; grid-template-columns: 2fr 1fr; gap: 32px; padding-bottom: 32px; border-bottom: 1px solid var(--line); margin-bottom: 32px; }
  .band-title { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 14px; }
  .band-title h2 { margin: 0; font-size: 13px; font-weight: 600; letter-spacing: -0.01em; color: var(--ink); }
  .band-meta { font-family: 'Geist Mono', monospace; font-size: 11.5px; color: var(--ink-3); }
  .band-link { font-size: 12px; color: var(--ink-2); text-decoration: none; border-bottom: 1px solid var(--line-strong); padding-bottom: 1px; }
  .band-link:hover { color: var(--ink); border-color: var(--ink-2); }

  svg.spark { width: 100%; height: 96px; display: block; }
  svg.spark rect { fill: #202026; transition: fill 0.15s; }
  svg.spark rect.lit { fill: var(--accent); opacity: 0.88; }
  svg.spark rect:hover { fill: var(--ink); opacity: 1; }
  .spark-axis { display: flex; justify-content: space-between; font-family: 'Geist Mono', monospace; font-size: 11px; color: var(--ink-3); margin-top: 8px; }

  .side-stack { display: flex; flex-direction: column; gap: 24px; border-left: 1px solid var(--line); padding-left: 28px; }
  .meter-row { display: grid; grid-template-columns: 108px 1fr 36px; gap: 10px; align-items: center; margin-bottom: 8px; font-size: 12.5px; }
  .meter-row:last-child { margin-bottom: 0; }
  .meter-lbl { color: var(--ink-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meter-track { height: 4px; background: #18181c; border-radius: 999px; overflow: hidden; }
  .meter-fill { display: block; height: 100%; background: var(--ink-2); border-radius: 999px; }
  .meter-val { text-align: right; font-size: 11.5px; color: var(--ink-3); }
  .empty-inline { font-size: 12.5px; color: var(--ink-3); padding: 6px 0; }

  /* Controls & inputs */
  .controls { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
  .seg { display: inline-flex; gap: 2px; border: 1px solid var(--line); border-radius: 7px; padding: 2px; background: var(--surface); }
  .seg button { background: transparent; border: 0; color: var(--ink-3); padding: 5px 11px; border-radius: 5px; font: inherit; font-size: 12px; font-weight: 500; cursor: pointer; transition: color 0.15s, background 0.15s; }
  .seg button:hover { color: var(--ink); }
  .seg button.on { background: #202026; color: var(--ink); }

  input.search, input.txt, select { background: var(--surface); border: 1px solid var(--line); color: var(--ink); border-radius: 7px; padding: 7px 11px; font: inherit; font-size: 13px; transition: border-color 0.15s; }
  input.search { width: 280px; }
  input.search:focus, input.txt:focus, select:focus { outline: none; border-color: var(--ink-3); }
  input::placeholder { color: var(--ink-3); }

  /* Hairline data tables */
  .tbl-wrap { overflow-x: auto; border-top: 1px solid var(--line); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  thead th { text-align: left; font-size: 11px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-3); padding: 10px 12px 10px 0; border-bottom: 1px solid var(--line); white-space: nowrap; }
  thead th.num-h { text-align: right; padding-right: 12px; }
  tbody td { padding: 12px 12px 12px 0; border-bottom: 1px solid #16161b; vertical-align: top; }
  tbody tr:hover { background: var(--surface); }
  td.num { text-align: right; color: var(--ink-2); }
  td.msg { max-width: 400px; white-space: pre-wrap; word-break: break-word; color: var(--ink); }
  td.payload { max-width: 360px; word-break: break-all; }
  td.actions { white-space: nowrap; text-align: right; padding-right: 0; }
  .primary-cell { color: var(--ink); font-weight: 500; }
  .muted { color: var(--ink-3); }
  .sub { color: var(--ink-3); font-size: 11.5px; margin-top: 2px; }
  .cat-lbl { font-weight: 500; color: var(--ink); font-size: 12.5px; }
  .event-name { color: var(--ink); }

  /* Subtle status pills */
  .pill { display: inline-flex; align-items: center; font-family: 'Geist Mono', monospace; font-size: 10.5px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.04em; padding: 2px 7px; border-radius: 5px; border: 1px solid transparent; }
  .pill.ok, .pill.resolved { background: var(--accent-dim); color: #34d399; border-color: rgba(16,185,129,0.22); }
  .pill.flagged, .pill.open { background: var(--amber-dim); color: #fbbf24; border-color: rgba(217,119,6,0.28); }
  .pill.triaged { background: #18181f; color: var(--ink-2); border-color: var(--line-strong); }
  .pill.banned, .pill.spam { background: var(--rose-dim); color: #fb7185; border-color: rgba(225,29,72,0.28); }

  /* Tactile buttons */
  button.act, button.btn { background: transparent; color: var(--ink-2); border: 1px solid var(--line); border-radius: 6px; padding: 4px 9px; font: inherit; font-size: 11.5px; font-weight: 500; cursor: pointer; margin-left: 4px; transition: background 0.15s, border-color 0.15s, color 0.15s, transform 0.1s; }
  button.act:hover, button.btn:hover { background: var(--surface-hover); border-color: var(--line-strong); color: var(--ink); }
  button.act:active, button.btn:active { transform: translateY(1px) scale(0.98); }
  button.act.danger { color: #fda4af; border-color: rgba(225,29,72,0.3); }
  button.act.danger:hover { background: var(--rose-dim); border-color: rgba(225,29,72,0.55); color: #fecdd3; }
  button.act.ok { color: #6ee7b7; border-color: rgba(16,185,129,0.3); }
  button.act.ok:hover { background: var(--accent-dim); border-color: rgba(16,185,129,0.55); }
  button.btn.primary { background: var(--ink); color: var(--bg); border-color: var(--ink); padding: 7px 14px; font-size: 12.5px; font-weight: 600; margin-left: 0; }
  button.btn.primary:hover { background: #e4e4e7; border-color: #e4e4e7; color: var(--bg); }
  button.btn.full { width: 100%; margin-left: 0; padding: 7px 10px; }

  /* Manual ban form */
  .ban-bar { display: grid; grid-template-columns: 160px 1fr 220px auto; gap: 10px; align-items: end; padding-bottom: 24px; border-bottom: 1px solid var(--line); margin-bottom: 28px; }
  .field { display: flex; flex-direction: column; gap: 6px; }
  .field label { font-size: 11.5px; color: var(--ink-3); font-weight: 500; }

  .cluster-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 32px; margin-bottom: 32px; }
  .empty-cell { padding: 36px 12px !important; text-align: center; color: var(--ink-3); font-size: 13px; }
  tr.dim { opacity: 0.35; }

  #toast { position: fixed; right: 24px; bottom: 24px; background: #141418; border: 1px solid var(--line-strong); border-left: 2px solid var(--accent); padding: 10px 14px; border-radius: 7px; font-size: 12.5px; color: var(--ink); opacity: 0; transform: translateY(8px); transition: opacity 0.18s, transform 0.18s; pointer-events: none; z-index: 50; }
  #toast.show { opacity: 1; transform: none; }
  #toast.err { border-left-color: var(--rose); }

  /* User Inspector slide-over drawer */
  #drawer-bg { position: fixed; inset: 0; background: rgba(9,9,11,0.72); backdrop-filter: blur(4px); display: none; justify-content: flex-end; z-index: 40; }
  #drawer-bg.open { display: flex; }
  #drawer { width: min(680px, 100vw); height: 100dvh; overflow-y: auto; background: var(--bg); border-left: 1px solid var(--line-strong); padding: 28px 32px 48px; }
  .drawer-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding-bottom: 18px; border-bottom: 1px solid var(--line); margin-bottom: 22px; }
  .drawer-head h2 { margin: 2px 0 0; font-size: 18px; font-weight: 600; letter-spacing: -0.02em; }
  .drawer-meta { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; padding-bottom: 20px; border-bottom: 1px solid var(--line); margin-bottom: 24px; }
  .drawer-sec { margin-bottom: 26px; }
  .drawer-sec h3 { margin: 0 0 10px; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-3); }

  @media (max-width: 960px) {
    .shell { grid-template-columns: 1fr; }
    aside { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--line); padding: 16px; gap: 14px; }
    nav.rail { flex-direction: row; flex-wrap: wrap; gap: 4px; }
    nav.rail button { width: auto; gap: 8px; }
    .rail-foot { display: none; }
    main { padding: 20px 16px 48px; }
    .kpi-strip { grid-template-columns: repeat(2, 1fr); }
    .kpi-cell:nth-child(2n) { border-right: 0; }
    .kpi-cell:nth-child(odd) { padding-left: 0; }
    .kpi-cell:nth-child(n+3) { border-top: 1px solid var(--line); }
    .telemetry-grid, .cluster-grid, .ban-bar { grid-template-columns: 1fr; }
    .side-stack { border-left: 0; padding-left: 0; border-top: 1px solid var(--line); padding-top: 24px; }
    input.search { width: 100%; }
  }
</style></head>
<body>
<div class="shell">
  <aside>
    <div class="brand">
      <div class="brand-title"><span class="brand-dot"></span>Olympiad Krillion</div>
      <div class="brand-sub">Telemetry &amp; Moderation</div>
    </div>
    <nav class="rail" id="tabs">
      <button data-tab="overview" class="on"><span>Overview</span></button>
      <button data-tab="users"><span>Users</span><span class="cnt">${usersRes.results.length}</span></button>
      <button data-tab="bugs"><span>Bug Reports</span><span class="cnt ${(openBugs?.c ?? 0) > 0 ? 'hot' : ''}">${openBugs?.c ?? 0}</span></button>
      <button data-tab="abuse"><span>Abuse &amp; Bans</span><span class="cnt ${altCount + (flagged?.c ?? 0) > 0 ? 'hot' : ''}">${bansRes.results.length}</span></button>
      <button data-tab="events"><span>Live Events</span><span class="cnt">${eventsRes.results.length}</span></button>
    </nav>
    <div class="rail-foot">
      <span class="upd" id="upd" data-ts="${now}">synced just now</span>
      <button class="btn full" id="refresh">Refresh Data</button>
    </div>
  </aside>

  <main>
    <section class="tab on" id="tab-overview">
      <div class="page-head">
        <div>
          <div class="page-eyebrow">Cloudflare D1 · Live</div>
          <h1>Traffic &amp; Operations</h1>
        </div>
      </div>

      <div class="kpi-strip">
        <div class="kpi-cell"><div class="kpi-lbl">Unique Users</div><div class="kpi-val accent">${totals?.c ?? 0}</div><div class="kpi-sub">+${newUsers?.c ?? 0} new in 24h</div></div>
        <div class="kpi-cell"><div class="kpi-lbl">DAU · 24h</div><div class="kpi-val">${dau?.c ?? 0}</div><div class="kpi-sub">${wau?.c ?? 0} WAU · ${mau?.c ?? 0} MAU</div></div>
        <div class="kpi-cell"><div class="kpi-lbl">Games Completed</div><div class="kpi-val">${games24?.c ?? 0}</div><div class="kpi-sub">${events24} total events (24h)</div></div>
        <div class="kpi-cell"><div class="kpi-lbl">Open Bugs</div><div class="kpi-val ${(openBugs?.c ?? 0) > 0 ? 'warn' : ''}">${openBugs?.c ?? 0}</div><div class="kpi-sub">${flagged?.c ?? 0} flagged · ${bansRes.results.length} bans</div></div>
      </div>

      <div class="telemetry-grid">
        <div>
          <div class="band-title"><h2>Hourly Activity (24h)</h2><span class="band-meta">${events24} events · peak ${events24 === 0 ? 0 : maxHour}/hr</span></div>
          <svg class="spark" viewBox="0 0 338 94" preserveAspectRatio="none">${sparkBars}</svg>
          <div class="spark-axis"><span>24h ago</span><span>12h ago</span><span>now</span></div>
        </div>
        <div class="side-stack">
          <div>
            <div class="band-title"><h2>Event Mix (24h)</h2></div>
            ${barList(eventMixRes.results.map(r => ({ label: r.event, c: r.c })), 'No events recorded in the last 24h.')}
          </div>
          <div>
            <div class="band-title"><h2>Regions &amp; States (30d)</h2></div>
            ${barList(countryRes.results.map(r => ({ label: fmtRegionKey(r.country, r.region), c: r.c })), 'No geo traffic recorded yet.')}
          </div>
        </div>
      </div>

      <div>
        <div class="band-title"><h2>Recent Bug Reports</h2><a href="#bugs" data-goto="bugs" class="band-link">Open full inbox</a></div>
        <div class="tbl-wrap"><table>
          <thead><tr><th>Bug ID</th><th>Category</th><th>Report</th><th>User ID</th><th>Status</th><th></th></tr></thead>
          <tbody>${recentBugPreview || `<tr><td colspan="6" class="empty-cell">No bug reports yet. Players can submit stamped BUG- IDs from the navbar icon.</td></tr>`}</tbody>
        </table></div>
      </div>
    </section>

    <section class="tab" id="tab-users">
      <div class="page-head"><div><div class="page-eyebrow">Directory</div><h1>Users &amp; Traffic</h1></div></div>
      <div class="controls">
        <div class="seg" data-filter="users">
          <button class="on" data-status="all">All</button>
          <button data-status="ok">OK</button>
          <button data-status="flagged">Flagged</button>
          <button data-status="banned">Banned</button>
        </div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
          <select id="region-filter" aria-label="Filter by state or region">
            <option value="all">All regions / states</option>
            ${regionOptions}
          </select>
          <input class="search" data-search="users" placeholder="Filter UID, IP, state, city, device…">
        </div>
      </div>
      <div class="tbl-wrap"><table id="tbl-users">
        <thead><tr><th>User ID</th><th>IP &amp; Network</th><th>Device Sig</th><th class="num-h">Sess</th><th class="num-h">Games</th><th class="num-h">Events</th><th class="num-h">Bugs</th><th>Last Seen</th><th>Status</th><th></th></tr></thead>
        <tbody>${userRows || `<tr><td colspan="10" class="empty-cell">No users logged yet. Visit the live app to populate telemetry.</td></tr>`}</tbody>
      </table></div>
    </section>

    <section class="tab" id="tab-bugs">
      <div class="page-head"><div><div class="page-eyebrow">Pipeline</div><h1>Bug Reports</h1></div></div>
      <div class="controls">
        <div class="seg" data-filter="bugs">
          <button class="on" data-status="all">All</button>
          <button data-status="open">Open</button>
          <button data-status="missing">Missing Answers</button>
          <button data-status="triaged">Triaged</button>
          <button data-status="resolved">Resolved</button>
          <button data-status="spam">Spam</button>
        </div>
        <input class="search" data-search="bugs" placeholder="Search BUG- ID, prompt, answer, UID…">
      </div>
      <div class="tbl-wrap"><table id="tbl-bugs">
        <thead><tr><th>Bug ID</th><th>Context</th><th>Description</th><th>Reporter</th><th>Status</th><th></th></tr></thead>
        <tbody>${bugRows || `<tr><td colspan="6" class="empty-cell">Bug inbox is clear.</td></tr>`}</tbody>
      </table></div>
    </section>

    <section class="tab" id="tab-abuse">
      <div class="page-head"><div><div class="page-eyebrow">Moderation</div><h1>Abuse &amp; Bans</h1></div></div>
      <form class="ban-bar" id="ban-form">
        <div class="field"><label>Identifier Type</label>
          <select name="kind"><option value="ip">IP Address</option><option value="uid">User ID (OK-)</option><option value="device">Device Sig (DEV-)</option></select>
        </div>
        <div class="field"><label>Target Value</label>
          <input class="txt" name="value" placeholder="e.g. 203.0.113.7 or OK-ABCD1234" required>
        </div>
        <div class="field"><label>Reason</label>
          <input class="txt" name="reason" placeholder="spam / abuse">
        </div>
        <button class="btn primary" type="submit">Add Ban</button>
      </form>

      <div class="cluster-grid">
        <div>
          <div class="band-title"><h2>Shared Devices</h2><span class="band-meta">multiple UIDs / same browser</span></div>
          <div class="tbl-wrap"><table><thead><tr><th>Device Sig</th><th class="num-h">UIDs</th><th>Accounts</th><th></th></tr></thead><tbody>${clusterRows(sharedDevRes.results, 'device')}</tbody></table></div>
        </div>
        <div>
          <div class="band-title"><h2>Shared IPs</h2><span class="band-meta">same network / alt devices</span></div>
          <div class="tbl-wrap"><table><thead><tr><th>IP Address</th><th class="num-h">UIDs</th><th>Accounts</th><th></th></tr></thead><tbody>${clusterRows(sharedIpRes.results, 'ip')}</tbody></table></div>
        </div>
      </div>

      <div>
        <div class="band-title"><h2>Active Bans</h2><span class="band-meta">${bansRes.results.length} rules enforced</span></div>
        <div class="tbl-wrap"><table><thead><tr><th>Type</th><th>Value</th><th>Reason</th><th>Created</th><th></th></tr></thead>
        <tbody>${banRows || `<tr><td colspan="5" class="empty-cell">No active bans.</td></tr>`}</tbody></table></div>
      </div>
    </section>

    <section class="tab" id="tab-events">
      <div class="page-head"><div><div class="page-eyebrow">Stream</div><h1>Recent Events</h1></div></div>
      <div class="controls">
        <span class="band-meta">Latest 80 telemetry events</span>
        <input class="search" data-search="events" placeholder="Filter by UID, event, country, payload…">
      </div>
      <div class="tbl-wrap"><table id="tbl-events">
        <thead><tr><th>Time</th><th>Event</th><th>User ID</th><th>Region</th><th>Payload</th></tr></thead>
        <tbody>${eventRows || `<tr><td colspan="5" class="empty-cell">No events logged yet.</td></tr>`}</tbody>
      </table></div>
    </section>
  </main>
</div>
<div id="drawer-bg"><div id="drawer"><div id="drawer-body"></div></div></div>
<div id="toast"></div>

<script>
const KEY = ${JSON.stringify(key).replace(/</g, '\\u003c')};
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

function toast(msg, err) {
  const t = $('#toast'); t.textContent = msg; t.className = 'show' + (err ? ' err' : '');
  clearTimeout(t._h); t._h = setTimeout(() => (t.className = ''), 2400);
}
function rel(ts) {
  const s = Math.max(0, Math.round((Date.now() - ts) / 1000));
  if (s < 60) return s + 's ago'; const m = Math.round(s / 60); if (m < 60) return m + 'm ago';
  const h = Math.round(m / 60); if (h < 48) return h + 'h ago'; return Math.round(h / 24) + 'd ago';
}
function tickTimes() {
  $$('.ts[data-ts]').forEach(el => { el.textContent = rel(Number(el.dataset.ts)); });
  const u = $('#upd'); if (u) u.textContent = 'synced ' + rel(Number(u.dataset.ts));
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
  const f = filters[name] || { q: '', status: 'all', region: 'all' };
  $$('tbody tr', tbl).forEach(tr => {
    if (!tr.dataset.search) return;
    const okQ = !f.q || tr.dataset.search.includes(f.q);
    const okS = f.status === 'all' || (f.status === 'missing' ? tr.dataset.search.includes('missing answer') : tr.dataset.status === f.status);
    const okR = !f.region || f.region === 'all' || tr.dataset.region === f.region;
    tr.style.display = okQ && okS && okR ? '' : 'none';
  });
}
$('#region-filter')?.addEventListener('change', e => {
  filters.users = { ...(filters.users || { q: '', status: 'all' }), region: e.target.value };
  applyFilter('users');
});
$$('input.search').forEach(inp => inp.addEventListener('input', () => {
  const n = inp.dataset.search; filters[n] = { ...(filters[n] || { status: 'all' }), q: inp.value.trim().toLowerCase() }; applyFilter(n);
}));
$$('.seg').forEach(group => group.addEventListener('click', e => {
  const c = e.target.closest('button'); if (!c) return;
  $$('button', group).forEach(x => x.classList.toggle('on', x === c));
  const n = group.dataset.filter; filters[n] = { ...(filters[n] || { q: '' }), status: c.dataset.status }; applyFilter(n);
}));

async function api(path, body) {
  const r = await fetch(path + '?key=' + encodeURIComponent(KEY), {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error('HTTP ' + r.status);
}
function reloadSoon() { setTimeout(() => location.reload(), 650); }

function escHtml(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
async function openUserDrawer(uid) {
  const bg = $('#drawer-bg'), body = $('#drawer-body');
  bg.classList.add('open');
  body.innerHTML = '<div class="empty-inline">Loading activity for ' + escHtml(uid) + '…</div>';
  try {
    const r = await fetch('/api/admin/user?uid=' + encodeURIComponent(uid) + '&key=' + encodeURIComponent(KEY));
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const data = await r.json();
    const u = data.user || {};
    const prompts = (data.events || []).filter(e => e.event === 'prompt_answer' || e.event === 'game_start' || e.event === 'game_complete');
    const bugs = data.bugs || [];
    const promptRows = prompts.length ? prompts.map(e => {
      let p = {}; try { p = JSON.parse(e.payload || '{}'); } catch {}
      let detail = '';
      if (e.event === 'prompt_answer') {
        detail = '<div class="mono primary-cell">' + escHtml(p.promptId || '') + '</div>' +
          (p.promptTitle ? '<div class="sub">' + escHtml(p.promptTitle) + '</div>' : '') +
          '<div class="sub">typed <code>' + escHtml(p.input || '—') + '</code>' + (p.canonical ? ' → <strong>' + escHtml(p.canonical) + '</strong> (' + escHtml(p.tier || '') + ')' : '') + '</div>';
      } else if (e.event === 'game_start') {
        const list = Array.isArray(p.prompts) && p.prompts.length ? '<div class="sub mono">' + p.prompts.map(escHtml).join(' · ') + '</div>' : '';
        detail = '<div>' + escHtml(p.label || 'Game Start') + '</div>' + list;
      } else {
        const resList = Array.isArray(p.results) && p.results.length
          ? '<div class="sub mono">' + p.results.map(r => escHtml(r.id) + (r.ans ? ' → ' + escHtml(r.ans) : ' (miss)')).join(' · ') + '</div>'
          : '';
        detail = '<div>' + escHtml(p.label || e.event) + (p.score !== undefined ? ' · score ' + escHtml(p.score) + '/' + escHtml(p.maxScore) : '') + '</div>' + resList;
      }
      const st = e.event === 'prompt_answer' ? (p.status || 'ok') : e.event;
      const cls = st === 'accepted' ? 'ok' : (st === 'rejected' || st === 'timeout' ? 'banned' : 'triaged');
      return '<tr><td class="mono muted">' + rel(Number(e.ts)) + '</td><td><span class="pill ' + cls + '">' + escHtml(st) + '</span></td><td>' + detail + '</td></tr>';
    }).join('') : '<tr><td colspan="3" class="empty-cell">No gameplay prompts logged for this user yet.</td></tr>';
    const bugList = bugs.length ? bugs.map(b =>
      '<tr><td class="mono primary-cell">' + escHtml(b.bug_id) + '<div class="sub">' + rel(Number(b.ts)) + '</div></td>' +
      '<td><div class="cat-lbl">' + escHtml(b.category) + '</div>' + (b.prompt_id ? '<div class="mono sub">' + escHtml(b.prompt_id) + '</div>' : '') + (b.typed_answer ? '<div class="sub">typed <code>' + escHtml(b.typed_answer) + '</code></div>' : '') + '</td>' +
      '<td class="msg">' + escHtml(b.message) + '</td>' +
      '<td><span class="pill ' + escHtml(b.status) + '">' + escHtml(b.status) + '</span></td></tr>'
    ).join('') : '<tr><td colspan="4" class="empty-cell">No bug or missing-answer reports submitted by this user.</td></tr>';
    body.innerHTML =
      '<div class="drawer-head"><div><div class="page-eyebrow">User Inspector</div><h2 class="mono">' + escHtml(u.uid || uid) + '</h2></div>' +
      '<button class="btn" id="close-drawer">Close</button></div>' +
      '<div class="drawer-meta">' +
        '<div><div class="kpi-lbl">IP &amp; Location</div><div class="mono">' + escHtml(u.last_ip || '—') + '</div><div class="sub">' + escHtml([u.city, u.region, u.country].filter(Boolean).join(', ') || '—') + ' · ' + escHtml(u.asn || '—') + '</div></div>' +
        '<div><div class="kpi-lbl">Device Sig</div><div class="mono">' + escHtml(u.device_sig || '—') + '</div><div class="sub">' + escHtml(u.last_handle || 'anonymous') + '</div></div>' +
        '<div><div class="kpi-lbl">Activity</div><div class="mono">' + escHtml(u.games ?? 0) + ' games · ' + escHtml(u.events ?? 0) + ' events</div><div class="sub">' + escHtml(u.bugs ?? 0) + ' reports · status ' + escHtml(u.status || 'ok') + '</div></div>' +
      '</div>' +
      '<div class="drawer-sec"><h3>Played Prompts &amp; Answers (' + prompts.length + ')</h3><div class="tbl-wrap"><table><thead><tr><th>When</th><th>Outcome</th><th>Prompt &amp; Input</th></tr></thead><tbody>' + promptRows + '</tbody></table></div></div>' +
      '<div class="drawer-sec"><h3>Submitted Reports &amp; Missing Answers (' + bugs.length + ')</h3><div class="tbl-wrap"><table><thead><tr><th>Bug ID</th><th>Context</th><th>Report</th><th>Status</th></tr></thead><tbody>' + bugList + '</tbody></table></div></div>';
    $('#close-drawer')?.addEventListener('click', () => bg.classList.remove('open'));
  } catch (err) {
    body.innerHTML = '<div class="empty-inline">Failed to load user: ' + escHtml(err.message) + '</div>';
  }
}
$('#drawer-bg').addEventListener('click', e => { if (e.target === e.currentTarget) e.currentTarget.classList.remove('open'); });

document.addEventListener('click', async e => {
  const b = e.target.closest('button.act'); if (!b) return;
  const d = b.dataset;
  try {
    if (d.action === 'inspect') {
      await openUserDrawer(d.uid);
      return;
    }
    if (d.action === 'ban') {
      if (!d.value || d.value === 'unknown') return toast('No valid value to ban', true);
      const reason = prompt('Ban ' + d.kind + ' ' + d.value + '? Reason:', 'manual');
      if (reason === null) return;
      await api('/api/admin/ban', { kind: d.kind, value: d.value, reason: reason || 'manual' });
      toast('Banned ' + d.kind + ' ' + d.value);
    } else if (d.action === 'unban') {
      await api('/api/admin/unban', { kind: d.kind, value: d.value });
      toast('Revoked ban for ' + d.value);
    } else if (d.action === 'bug') {
      await api('/api/admin/bug-status', { bugId: d.id, status: d.status });
      const row = b.closest('tr'); const pill = row && $('.pill', row);
      if (pill) { pill.className = 'pill ' + d.status; pill.textContent = d.status; row.dataset.status = d.status; }
      toast(d.id + ' marked ' + d.status);
      return;
    }
    b.closest('tr')?.classList.add('dim'); reloadSoon();
  } catch (err) { toast('Failed: ' + err.message, true); }
});

$('#ban-form').addEventListener('submit', async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  try {
    await api('/api/admin/ban', { kind: fd.get('kind'), value: String(fd.get('value')).trim(), reason: String(fd.get('reason') || 'manual') });
    toast('Ban rule added'); reloadSoon();
  } catch (err) { toast('Failed: ' + err.message, true); }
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
      if (req.method === 'GET' && url.pathname === '/api/admin/user') {
        const uid = url.searchParams.get('uid') || '';
        if (!uid) return jsonResp({ error: 'uid required' }, 400);
        const [user, eventsRes, bugsRes] = await Promise.all([
          env.DB.prepare(`SELECT * FROM users WHERE uid = ?`).bind(uid).first(),
          env.DB.prepare(`SELECT ts, event, country, payload FROM events WHERE uid = ? ORDER BY ts DESC LIMIT 120`).bind(uid).all(),
          env.DB.prepare(`SELECT * FROM bugs WHERE uid = ? ORDER BY ts DESC LIMIT 100`).bind(uid).all(),
        ]);
        return jsonResp({ user, events: eventsRes.results, bugs: bugsRes.results });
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
