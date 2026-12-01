export interface TelemetryContext {
  view?: string;
  promptId?: string;
  promptTitle?: string;
  lastInput?: string;
  mode?: string;
  roomCode?: string;
}

export interface BugReportPayload {
  bugId: string;
  uid: string;
  sid: string;
  deviceSig: string;
  category: string;
  message: string;
  promptId: string;
  promptTitle: string;
  typedAnswer: string;
  mode: string;
  buildTs: string;
  url: string;
  viewport: string;
}

export interface BugSubmitResult {
  bugId: string;
  savedRemotely: boolean;
  blocked?: boolean;
  error?: string;
}

const UID_KEY = 'oly_krillion_uid_v1';
const UID_COOKIE = 'oly_uid';
const ENDPOINT_OVERRIDE_KEY = 'oly_telemetry_endpoint';
const CODE_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

function randChars(len: number): string {
  let out = '';
  for (let i = 0; i < len; i++) {
    out += CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)];
  }
  return out;
}

function fnv1aHex(input: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < input.length; i++) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(16).toUpperCase().padStart(8, '0');
}

function readCookie(name: string): string | null {
  try {
    const m = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]+)`));
    return m ? decodeURIComponent(m[1]) : null;
  } catch {
    return null;
  }
}

function writeCookie(name: string, val: string): void {
  try {
    document.cookie = `${name}=${encodeURIComponent(val)}; max-age=31536000; path=/; SameSite=Lax`;
  } catch {
    /* ignore */
  }
}

let cachedUid: string | null = null;

/** Persistent anonymous user ID (OK-XXXXXXXX), mirrored in localStorage and cookie. */
export function getOrCreateUserId(): string {
  if (cachedUid) return cachedUid;
  let uid: string | null = null;
  try {
    uid = localStorage.getItem(UID_KEY);
  } catch {
    /* ignore */
  }
  if (!uid) uid = readCookie(UID_COOKIE);
  if (!uid || !/^OK-[A-Z0-9]{8}$/.test(uid)) {
    uid = `OK-${randChars(8)}`;
  }
  cachedUid = uid;
  try {
    localStorage.setItem(UID_KEY, uid);
  } catch {
    /* ignore */
  }
  writeCookie(UID_COOKIE, uid);
  return uid;
}

let cachedSessionId: string | null = null;
export function getSessionId(): string {
  if (!cachedSessionId) {
    cachedSessionId = `S-${randChars(8)}`;
  }
  return cachedSessionId;
}

/** Lightweight non-invasive device signature to help spot multi-tab / alt-account abuse. */
export function getDeviceSignature(): string {
  try {
    const parts = [
      navigator.platform || '',
      navigator.language || '',
      String(navigator.hardwareConcurrency || ''),
      String(screen.width || '') + 'x' + String(screen.height || ''),
      String(screen.colorDepth || ''),
      Intl.DateTimeFormat().resolvedOptions().timeZone || '',
    ];
    return `DEV-${fnv1aHex(parts.join('|'))}`;
  } catch {
    return 'DEV-00000000';
  }
}

/** Unique bug identifier: BUG-YYYYMMDD-XXXX */
export function generateBugId(now = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `BUG-${y}${m}${d}-${randChars(4)}`;
}

const DEFAULT_TELEMETRY_ENDPOINT = 'https://olympiad-krillion-telemetry.testx4201.workers.dev';

export function getTelemetryEndpoint(): string {
  try {
    const override = localStorage.getItem(ENDPOINT_OVERRIDE_KEY);
    if (override && /^https?:\/\//.test(override)) return override.replace(/\/+$/, '');
  } catch {
    /* ignore */
  }
  const envUrl = (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_TELEMETRY_ENDPOINT || DEFAULT_TELEMETRY_ENDPOINT;
  return envUrl.replace(/\/+$/, '');
}

declare const __BUILD_TS__: string | undefined;

export function getBuildStamp(): string {
  return typeof __BUILD_TS__ !== 'undefined' ? String(__BUILD_TS__) : 'dev';
}

export function trackEvent(event: string, payload: Record<string, unknown> = {}): void {
  const endpoint = getTelemetryEndpoint();
  if (!endpoint) return;
  const body = JSON.stringify({
    uid: getOrCreateUserId(),
    sid: getSessionId(),
    deviceSig: getDeviceSignature(),
    event,
    payload,
    buildTs: getBuildStamp(),
    ts: Date.now(),
  });
  try {
    if (typeof navigator !== 'undefined' && navigator.sendBeacon) {
      const blob = new Blob([body], { type: 'application/json' });
      navigator.sendBeacon(`${endpoint}/api/event`, blob);
      return;
    }
    void fetch(`${endpoint}/api/event`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true,
    }).catch(() => {});
  } catch {
    /* ignore */
  }
}

export async function submitBugReport(input: {
  category: string;
  message: string;
  context: TelemetryContext;
}): Promise<BugSubmitResult> {
  const bugId = generateBugId();
  const payload: BugReportPayload = {
    bugId,
    uid: getOrCreateUserId(),
    sid: getSessionId(),
    deviceSig: getDeviceSignature(),
    category: input.category,
    message: input.message.trim().slice(0, 2000),
    promptId: input.context.promptId || '',
    promptTitle: input.context.promptTitle || '',
    typedAnswer: (input.context.lastInput || '').slice(0, 200),
    mode: input.context.mode || input.context.view || 'home',
    buildTs: getBuildStamp(),
    url: typeof window !== 'undefined' ? window.location.href : '',
    viewport: typeof window !== 'undefined' ? `${window.innerWidth}x${window.innerHeight}` : '',
  };

  const endpoint = getTelemetryEndpoint();
  if (!endpoint) {
    return { bugId, savedRemotely: false };
  }

  try {
    const resp = await fetch(`${endpoint}/api/bug`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (resp.status === 403) {
      return { bugId, savedRemotely: false, blocked: true, error: 'Submissions are disabled for this account/IP.' };
    }
    if (resp.status === 429) {
      return { bugId, savedRemotely: false, error: 'Too many reports submitted recently — please wait a minute.' };
    }
    if (!resp.ok) {
      return { bugId, savedRemotely: false, error: `Server returned HTTP ${resp.status}` };
    }
    return { bugId, savedRemotely: true };
  } catch {
    return { bugId, savedRemotely: false, error: 'Could not reach telemetry collector.' };
  }
}

export function buildBugClipboardText(bugId: string, category: string, message: string, context: TelemetryContext): string {
  const lines = [
    `Bug ID: ${bugId}`,
    `User ID: ${getOrCreateUserId()} (${getDeviceSignature()})`,
    `Category: ${category}`,
    context.promptId ? `Prompt: ${context.promptId}${context.promptTitle ? ` — ${context.promptTitle}` : ''}` : null,
    context.lastInput ? `Typed answer: ${context.lastInput}` : null,
    `Mode: ${context.mode || context.view || 'home'}`,
    `Build: ${getBuildStamp()}`,
    `Details: ${message.trim()}`,
  ].filter(Boolean);
  return lines.join('\n');
}
