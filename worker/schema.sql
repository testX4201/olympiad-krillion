-- Cloudflare D1 schema for Olympiad Krillion telemetry, bug pipeline, and abuse moderation

CREATE TABLE IF NOT EXISTS users (
  uid TEXT PRIMARY KEY,
  first_seen INTEGER NOT NULL,
  last_seen INTEGER NOT NULL,
  last_ip TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  region TEXT NOT NULL DEFAULT '',
  city TEXT NOT NULL DEFAULT '',
  asn TEXT NOT NULL DEFAULT '',
  device_sig TEXT NOT NULL DEFAULT '',
  last_handle TEXT NOT NULL DEFAULT '',
  sessions INTEGER NOT NULL DEFAULT 0,
  games INTEGER NOT NULL DEFAULT 0,
  bugs INTEGER NOT NULL DEFAULT 0,
  events INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'ok',      -- ok | flagged | banned
  flag_reason TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_users_last_seen ON users(last_seen DESC);
CREATE INDEX IF NOT EXISTS idx_users_last_ip ON users(last_ip);
CREATE INDEX IF NOT EXISTS idx_users_device_sig ON users(device_sig);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,
  uid TEXT NOT NULL,
  sid TEXT NOT NULL,
  event TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}',
  ip TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  region TEXT NOT NULL DEFAULT '',
  city TEXT NOT NULL DEFAULT '',
  device_sig TEXT NOT NULL DEFAULT '',
  ua TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts DESC);
CREATE INDEX IF NOT EXISTS idx_events_uid_ts ON events(uid, ts DESC);
CREATE INDEX IF NOT EXISTS idx_events_ip_ts ON events(ip, ts DESC);

CREATE TABLE IF NOT EXISTS bugs (
  bug_id TEXT PRIMARY KEY,
  ts INTEGER NOT NULL,
  uid TEXT NOT NULL,
  sid TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT '',
  prompt_id TEXT NOT NULL DEFAULT '',
  prompt_title TEXT NOT NULL DEFAULT '',
  typed_answer TEXT NOT NULL DEFAULT '',
  message TEXT NOT NULL,
  mode TEXT NOT NULL DEFAULT '',
  build_ts TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  viewport TEXT NOT NULL DEFAULT '',
  ip TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  device_sig TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open'     -- open | triaged | resolved | spam
);

CREATE INDEX IF NOT EXISTS idx_bugs_ts ON bugs(ts DESC);
CREATE INDEX IF NOT EXISTS idx_bugs_status ON bugs(status, ts DESC);

CREATE TABLE IF NOT EXISTS bans (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,                     -- ip | uid | device
  value TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT '',
  created_at INTEGER NOT NULL,
  UNIQUE(kind, value)
);

CREATE INDEX IF NOT EXISTS idx_bans_lookup ON bans(kind, value);
