# CivicPulse AI API contract

All routes are prefixed with `/api`. Success responses are JSON `{ "success": true, "data": ... }`. Errors are JSON `{ "success": false, "message": "..." }`. State changes require an exact trusted `Origin` or `Referer`; JSON request bodies must be objects. Request size is limited to 1 MiB. Session-authenticated routes use the Flask cookie session.

## Endpoints (19)

| Method and path | Access | Request | Success |
|---|---|---|---|
| `GET /health` | Public | — | 200; `data.status: "ok"` |
| `POST /auth/register` | Public | `{name,email,password}` | 201; citizen user |
| `POST /auth/login` | Public | `{email,password}` | 200; user; sets session cookie |
| `POST /auth/logout` | Session optional | Empty body accepted | 200; `data: null`; clears session |
| `GET /auth/me` | Authenticated | — | 200; current DB user; otherwise 401 |
| `GET /departments` | Public | — | 200; ordered `{id,name}` rows |
| `POST /complaints` | Citizen | `{title,description,location_name,latitude?,longitude?}` | 201; complaint; fallback is Under Review |
| `GET /complaints/my` | Citizen | — | 200; own complaint array |
| `GET /complaints/{complaint_id}` | Authenticated | — | 200 if visible; otherwise 404 |
| `GET /admin/complaints` | Central admin | — | 200; complaint array |
| `GET /admin/review-queue` | Central admin | — | 200; Under Review array |
| `PATCH /admin/complaints/{complaint_id}/assign` | Central admin | `{department_id,remarks}` | 200; assigned complaint |
| `POST /admin/department-users` | Central admin | `{name,email,password,department_id}` | 201; department admin user |
| `GET /admin/department-users` | Central admin | — | 200; department admin array |
| `GET /department/complaints` | Department admin | — | 200; only that department's complaints |
| `PATCH /department/complaints/{complaint_id}/status` | Assigned department admin | `{status,remarks?}` | 200; updated complaint |
| `GET /admin/analytics` | Central admin | — | 200; database aggregates |
| `GET /admin/heatmap` | Central admin | — | 200; coordinate point array |
| `GET /admin/clusters` | Central admin | — | 200; cluster array and availability header |

## User and complaint data

User records returned by registration, login, `/auth/me`, and department-user administration contain `id`, `name`, `email`, `role`, `department_id`, and `department_name`. No password or password hash is serialized. Public registration ignores supplied role/department fields and always creates a citizen. Roles are `citizen`, `central_admin`, and `department_admin`; the current role and department are fetched from the database on authenticated requests.

Complaint fields include public complaint identity and text, location and optional coordinates, prediction/priority/review state, department and status, timestamps, status history, and resolution remarks as permitted by the serializer. Citizen views omit internal AI and duplicate-match details and redact administrative history details. Citizens can see only their own complaint. Department administrators see only complaints assigned to their database department. Unauthorized cross-owner details return 404.

Registration and department-account names are 1–120 characters; emails are at most 254 characters and must be email-shaped; passwords are 8–256 characters. Complaint title is 1–200, description 1–10,000, location name 1–250. Coordinates must be supplied together, finite, and within latitude −90..90/longitude −180..180. Assignment remarks are 1–500 characters. Resolution requires non-empty remarks up to 500 characters. Status transitions are `Under Review` → `Assigned` → `In Progress` → `Resolved`.

## Analytics and optional clusters

Analytics data contains `total_complaints`, `pending_review`, `assigned`, `in_progress`, `resolved`, `urgent_unresolved`, `by_department` (`department_id`, `department_name`, `count`), `by_status` (`status`, `count`), `by_priority` (`priority`, `count`), and `daily_trend` (`date`, `count`). Daily trend covers today and six preceding Asia/Kolkata dates. `urgent_unresolved` counts stored High/Critical records not Resolved; fallback Medium priority is provisional.

Heatmap point fields are `latitude`, `longitude`, `weight` (1), `department_id`, `priority`, and `status`; only valid stored coordinates are included. Clusters are an array with `cluster_id`, `label`, `department_name`, `complaint_count`, `highest_priority`, `latitude`, `longitude`, and `complaint_ids`. Header `X-CivicPulse-Clustering-Available` is `true` only when compatible clustering output is available and validated. Empty data with `false` means unavailable, not zero detected clusters.

## Status codes and errors

Common status codes: 200 success; 201 created; 400 invalid input; 401 missing/invalid authentication; 403 role or trusted-origin denied; 404 missing or not visible; 409 duplicate account/stale transition; 413 request exceeds 1 MiB; 500 unexpected/internal persistence error. Error text is safe and does not contain stack traces. Login failure is intentionally generic. The error handler uses the same JSON envelope for Werkzeug HTTP errors.

## Browser session

Login sets a Flask signed session cookie (HttpOnly, SameSite=Lax; Secure is configurable) with an eight-hour lifetime. Axios/Vite should call relative `/api` through Vite's proxy to the backend. Browser mutations must preserve their same-origin Origin header. Empty logout POST is supported.
