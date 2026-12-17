# CivicPulse AI backend

Flask API and SQLite persistence for the CivicPulse AI hackathon prototype. `create_app()` initializes the schema and six approved departments. The default local database is `backend/instance/civicpulse.db` and is Git-ignored.

## Local setup (Windows PowerShell)

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

If PowerShell activation is unavailable, use `.\.venv\Scripts\python.exe` in place of `python`; there is no need to change the machine execution policy. `python-dotenv` reads `backend/.env`. Create it only if one does not already exist:

```powershell
Copy-Item backend\.env.example backend\.env
```

Generate a fresh key locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it in the private, ignored `backend/.env`. Do not paste it into chat, source control, or logs. The application refuses to start without `SECRET_KEY`. The development configuration currently reports that the key is configured; its value is never printed in reports.

Start the API:

```powershell
python -m backend.app
```

It binds to `127.0.0.1:5000`. `create_app()` creates/updates tables and seeds departments at startup; there is no separate database migration command. Startup recovery moves abandoned `pending` complaint analyses older than five minutes to `Under Review` for human review.

## Frontend development proxy

From another PowerShell window, keep frontend configuration process-local (these commands do not edit `.env` files):

```powershell
$env:VITE_USE_MOCK = 'false'
$env:VITE_API_BASE_URL = '/api'
$env:VITE_BACKEND_PROXY_TARGET = 'http://localhost:5000'
npm run dev
```

Run the commands in `frontend/`. Vite proxies `/api` to the backend. The backend trusts the exact default origin `http://localhost:5173`; set `TRUSTED_ORIGINS` to comma-separated exact origins if your browser uses another origin. Mutations require a matching `Origin`, or exact-origin `Referer` fallback. The session cookie is HttpOnly, SameSite=Lax and expires after eight hours. Set `SESSION_COOKIE_SECURE=true` under HTTPS.

## Authentication and accounts

Public registration always creates a `citizen`, regardless of submitted role fields. Passwords are stored using Werkzeug's password hashing and never returned by APIs. Login creates a signed Flask session; `/api/auth/me` reloads the role and department from SQLite on every authenticated request. Logout accepts the frontend's empty-body POST. Role and department checks are enforced on the server.

Create a central administrator interactively after setting the key:

```powershell
python -m backend.cli
```

The CLI prompts for an administrator name, email, then password twice without echoing it. It prints no credentials. Central administrators create department administrators through the protected API. Do not use real citizen or administrator details in a demo.

## Test and API documentation

```powershell
python -m pytest backend/tests -v
```

Tests use temporary SQLite databases, not the default application database. See [API_CONTRACT.md](docs/API_CONTRACT.md) for the 19 endpoint contract, [TEST_REPORT.md](docs/TEST_REPORT.md) for Batch 5 verification, [INTEGRATION_REPORT.md](docs/INTEGRATION_REPORT.md) for frontend/AI fit, [BACKEND_HANDOFF.md](docs/BACKEND_HANDOFF.md) for teammate integration, and [DEMO_GUIDE.md](docs/DEMO_GUIDE.md) for the fallback-mode demo flow.

All successful endpoints use `{"success": true, "data": ...}`. Errors use `{"success": false, "message": ...}`. Requests are limited to 1 MiB. The backend does not currently implement login throttling or API rate limiting. Flask's default session is a signed client-side cookie containing the user id, without server-side revocation; logout clears that browser cookie and the configured lifetime is eight hours. This prototype is not a production deployment; use an appropriate production WSGI server, HTTPS, secret management, operational monitoring and abuse controls before public use.

## Complaint workflow and AI fallback

Complaint submission is saved with a `Submitted` history entry before the optional AI adapter runs. If AI is disabled, missing, invalid, or raises an error, the complaint is retained in `Under Review` with null department prediction and confidence, an explicit review reason, and a clearly provisional Medium priority. A startup recovery pass moves submissions left in the pending-analysis state for more than five minutes to `Under Review`; this handles a process interruption without running inference inside a database write transaction.

Enable `AI_ENABLED=true` only when a compatible `CivicPulseAI` interface is available from `ai_engine.engine` and its dependencies are verified. The current engine module does not expose that class and is empty; required model dependencies are not installed. Keep AI disabled: normal operation uses human review. Test-double routing tests are labelled and are not trained-model results.

## Analytics, heatmap, and clustering

Analytics are calculated from stored complaint rows. The daily trend covers the current day and previous six calendar days in Asia/Kolkata (fixed UTC+05:30), including zero-count days. `urgent_unresolved` counts stored High and Critical priorities that are not Resolved. A fallback complaint's provisional Medium priority has not undergone an urgency assessment; a low urgent count does not show that other complaints are safe.


Heatmap records use only valid coordinates actually stored on complaints, with weight 1. Clustering is optional and validates model membership against real complaint rows. `GET /api/admin/clusters` keeps an array response and adds `X-CivicPulse-Clustering-Available: true|false`. An unavailable engine returns an empty array with `false`; that means clustering could not run, not that no related complaints exist. The current frontend does not read this header. Its cluster page should show an availability message when the header is `false`; this small frontend client/page update has not been made.
