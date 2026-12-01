# Olympiad Krillion — Cloudflare Worker + D1 Telemetry & Bug Pipeline

Free-tier traffic monitoring (`#users`, DAU/WAU/MAU), unique bug tracking (`BUG-YYYYMMDD-XXXX`), burst rate limiting, auto-spam flagging, and 1-click IP / UID / Device Signature bans.

## 5-Minute Deploy

```bash
cd worker
npx wrangler login
npx wrangler d1 create olympiad-krillion-db
# Copy the returned database_id into worker/wrangler.toml

npx wrangler d1 execute olympiad-krillion-db --remote --file=./schema.sql
npx wrangler secret put ADMIN_KEY      # choose any strong password
npx wrangler deploy
```

Then set `VITE_TELEMETRY_ENDPOINT=https://olympiad-krillion-telemetry.<your-subdomain>.workers.dev` when building the frontend (or test live in your browser console via `localStorage.setItem('oly_telemetry_endpoint', 'https://...')`).

## Admin Dashboard

Open:
```
https://olympiad-krillion-telemetry.<your-subdomain>.workers.dev/admin?key=<YOUR_ADMIN_KEY>
```

Shows live `#Users`, DAU/WAU/MAU, every unique `OK-XXXXXXXX` user with IP/country/ASN/device signature, open bug reports, and 1-click **Ban IP**, **Ban UID**, **Ban Device**, and **Resolve Bug** buttons.
