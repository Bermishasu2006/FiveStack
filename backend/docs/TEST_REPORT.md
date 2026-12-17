# Batch 5 backend test and verification report

**Run date:** 2026-12-17 (local environment date)
**Environment:** Windows, Python 3.11.8, pytest 9.2.0
**Command:** `.\.venv\Scripts\python.exe -m pytest backend/tests -v`

## Automated tests

The complete backend suite collected and passed **86 tests**: analytics (19), authentication and department accounts (20), complaint workflow (37), database integrity/recovery (8), and health (2). Result: **86 passed in 289.52 seconds**. Tests use temporary SQLite databases; no production/default application database is overwritten.

Coverage includes session login persistence, configured eight-hour cookie expiry, logout and empty-body compatibility; Werkzeug password hashes and secret-safe user serialization; database-reloaded roles; public citizen-only registration; administrator account creation; role/department access boundaries; trusted-origin and Referer validation; request-size rejection; complaint ownership; SQL parameterization; review fallback and status workflow; integrity constraints; analytics and cluster validation.

## Live HTTP integration

The live verification used a temporary SQLite DB, fictional users, and an actual Flask HTTP server. It passed direct health, auth/session persistence, role denial, central department-admin creation, complaint submission/fallback, assignment, department status progression, citizen tracking, analytics, heatmap and cluster availability. All 19 API routes were inventoried. A separate direct attempt to run Vite failed before it could serve: the available Vite/esbuild process could not resolve `frontend/vite.config.js` because access to parent directory `../../..` was denied by the restricted environment. Therefore the Batch 5 proxy recheck is **blocked**; Batch 4 had passed an HTTP proxy workflow, but this report does not count it as a Batch 5 pass. No frontend files or dependencies were changed. No browser automation was run.

No real administrator credentials were used or included. `SECRET_KEY` was confirmed configured by printing only the boolean `True`, never the value. The live DB directory was temporary and removed after the server shut down.

## Security and integrity checks

- `SECRET_KEY` configuration is checked as a boolean only; its value is not printed.
- Werkzeug password hashing; password/hash fields excluded from API serialization.
- Public registration cannot elevate roles.
- Authenticated role and department are loaded from SQLite for each request.
- Session cookie is HttpOnly, SameSite=Lax, eight-hour expiry; logout clears it.
- Mutations reject absent/untrusted origins; Referer fallback compares normalized exact origins and rejects hostname-prefix tricks.
- Payload limit is 1 MiB and oversized JSON receives a JSON 413.
- SQL values use bound parameters; dynamic complaint filters are internal route constants, and schema upgrade table/column names are internal constants.
- Generic unexpected errors avoid logging exception strings/tracebacks; AI failure messages are generic.
- SQLite foreign keys and checks are enabled; startup is idempotent and has a stale-analysis recovery path.

## Limits and remaining work

No login throttling or API rate limit exists. Flask's signed client-side cookie has no server-side revocation; logout clears the browser cookie and eight-hour expiry bounds its lifetime. The bundled development server is not for production. AI engine modules are empty and AI dependencies are not installed, so no trained inference was tested. Vite proxy compatibility was checked over HTTP; a real browser flow was not automated. Frontend cluster UI still needs to read the availability header.
