# Production Deployment

The production topology is a static React frontend behind Nginx plus a FastAPI service bound to localhost.

## Build

```bash
python -m pytest -q
cd web
npm ci
VITE_SITE_URL=https://your-domain.example npm run build
```

Replace the example with the public origin of your site. Omit `VITE_SITE_URL` for an unbranded local build without a sitemap. Serve both `/` and `/guide/` using their index files and return 404 for unknown paths. See [SEO](SEO.md).

## Backend

Install the Python package in a virtual environment, store runtime secrets outside the repository, and run:

```bash
uvicorn human_design.web_api:app --host 127.0.0.1 --port 8000
```

Use systemd or another process supervisor. The environment file should be readable only by the service account.

Production starts only when **both** `HD_ARCHIVE_DB_PATH` and `HD_ARCHIVE_KEY` are set. The database path must be absolute and outside every release (for example `/var/lib/guichu-human-design/archive.sqlite3`); its parent directory must have mode `0700`. Generate one stable key with `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'`. Back up the database and key securely. Changing or losing the key makes existing records unreadable. `GUICHU_AUTH_BASE_URL` defaults to `http://127.0.0.1:3014`; the product backend calls only `/api/auth/me` there and derives ownership from `user.id`. Missing or invalid production archive settings stop the service at startup. For intentional local guest-only development, set `HD_ARCHIVE_MODE=guest-dev` and leave both archive variables unset; this mode has no account persistence.

## Frontend And Nginx

Upload `web/dist/` to a versioned release directory and atomically switch a `current` symlink. Serve the SPA from that directory and proxy `/api/` to `http://127.0.0.1:8000`.

Route `/api/auth/` to the shared auth service before the broader `/api/` route. The auth service currently offers `send-code`, `verify`, `me`, and `logout`; it does not provide a hosted login page. This product renders its own phone and verification-code form. Example Nginx locations:

```nginx
location ^~ /api/auth/ {
    proxy_pass http://127.0.0.1:3014;
    proxy_set_header Host guichu.chat;
    proxy_set_header Cookie $http_cookie;
    proxy_set_header X-Forwarded-Proto $scheme;
}
location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header Cookie $http_cookie;
    proxy_read_timeout 180s;
}
```

The shared session cookie is currently host-only. A user verifies the same phone number separately on each product domain; true cross-domain single sign-on needs a separate cookie/session design. Never pass identity headers from the browser to this product as an authentication source.

The HTML entry must not be cached across releases. Use `Cache-Control: no-cache, no-store, must-revalidate` for `/` and `/index.html`; hashed assets under `/assets/` may use long-lived immutable caching. This prevents an old public version badge and bundle from surviving a deployment.

Set the API proxy timeout to at least 180 seconds because model-backed readings can take longer than ordinary JSON requests.

## Verification

Verify all of the following after every release:

- `GET /api/health`
- `GET /api/product/providers` without exposing keys
- guest requests to `POST /api/charts` and `POST /api/time-window` with a synthetic nickname in `user_name`. Verify that omitting it returns HTTP 422 on both routes.
- a main reading and a deep topic report with nonempty `essay.chapters`. Open a saved chart without a nickname and check that its original chart remains available.
- the nine-center selector, a chapter follow-up and a Markdown download without the nickname or birth details
- one real chat request when a provider is configured
- sign in through this domain, create a chart, report, and conversation, restart the backend, then reopen them from **我的内容**
- verify a second account cannot open the first account's chart, SVG, report, or conversation URLs
- create a guest chart and confirm it appears in the account only after **保存到账号** is pressed
- desktop and mobile page rendering with no console errors

Records created before this archive feature lived only in the old process memory; those cannot be reconstructed after that process has stopped. Guest charts created after this feature use encrypted server storage plus a random claim token kept in the current browser. Release changes must preserve the archive database and key.

Never put server passwords, panel credentials, database passwords, or model API keys in this file or in deployment logs committed to Git.

## Guest access

With an encrypted archive enabled, a guest receives a private `claim_token` on chart creation. Supply it as the `X-Chart-Token` request header to reopen that chart or its related resources. Never put it in a URL or a log. Older visitors can reuse the token previously stored by this site in the same browser. Clearing browser data removes this access. The existing authenticated claim endpoint still requires the explicit token in its request body. After claiming, use the account session.

For a reproducible browser check, run `HD_TEST_ORIGIN=http://127.0.0.1:5173 node scripts/flows.mjs` from `web/` with Google Chrome installed. The test uses synthetic data and keeps external AI off.
