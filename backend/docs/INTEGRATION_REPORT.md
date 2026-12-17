# Backend integration report

## Frontend/API compatibility

The API provides 19 endpoints under `/api`; full methods, roles, payloads, responses, and status codes are in `API_CONTRACT.md`. Vite's `/api` proxy points to `http://localhost:5000` by default and forwards same-origin browser calls. The tested setup runs with `VITE_USE_MOCK=false` and relative `/api` base URL. The browser Origin must match the exact trusted `http://localhost:5173` value by default. Auth uses the Flask session cookie; the empty logout body used by the client is accepted.

The Batch 5 direct HTTP integration passed for health and the full role-scoped complaint workflow on isolated SQLite. The requested repeat through Vite could not be completed: Vite/esbuild failed to resolve `frontend/vite.config.js` because the restricted runtime denied access to its parent path (`../../..`). No frontend dependencies were installed and no `frontend/` files were modified. Batch 4 previously passed a proxy workflow, but the Batch 5 retry remains blocked. Browser automation was not run. One known UI gap remains: the cluster client/page should inspect `X-CivicPulse-Clustering-Available` and distinguish unavailable clustering (`false`, empty array) from a successful no-clusters result.

## AI engine and adapter

Adapter source was reviewed; `AI_ENABLED` is false in local configuration. The checked-out `ai_engine/engine.py`, `urgency.py`, and `summarizer.py` are zero-byte files, so the adapter cannot import `CivicPulseAI` or a standalone urgency function. The model artifact is present (139,721 bytes) and its embedded metadata identifies scikit-learn 1.9.1, but sklearn/joblib are not installed in the backend virtual environment. No model was loaded, inference was run, or AI package dependency installed. There are no AI engine changes in this batch.

When disabled or incompatible, submissions are persisted and marked `Under Review`, with no prediction/confidence, human-review reason, and provisional Medium priority. This is the current demo behavior; it must not be described as a model prediction. Test doubles exercise adapter handling only.

## Storage and recovery

SQLite schema initialization and department seed are idempotent. Foreign keys are enabled per connection, schema checks constrain role/status/priority/coordinates, and database files plus SQLite journal/WAL sidecars are ignored. A startup recovery pass sends stale pending analyses older than five minutes to human review. Back up the SQLite file while the app is stopped (or use SQLite's backup API); the project does not yet provide an automated backup/restore command or production migration framework.

## Handoff status

Backend routes and proxy contract are ready for hackathon integration in fallback mode. Frontend browser interaction was not automated. Real AI inference is not ready. See `BACKEND_HANDOFF.md` for owners and the cluster-header follow-up.
