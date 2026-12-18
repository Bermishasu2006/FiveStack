# CivicPulse AI backend

Flask API and SQLite persistence for the CivicPulse AI hackathon prototype. `create_app()` initializes the schema and six approved departments. The default local database is `backend/instance/civicpulse.db` and is Git-ignored.

## Local setup (Windows PowerShell)

From the repository root:

```powershell
py -3.11 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m pip install -r ai_engine\requirements.txt
```

If PowerShell activation is unavailable, use `backend\.venv\Scripts\python.exe` in place of `python`; there is no need to change the machine execution policy. `python-dotenv` reads `backend/.env`. Create it only if one does not already exist:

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

The repository contains `ai_engine.engine.CivicPulseAI` and the trusted TF-IDF + Logistic Regression artifact. Verify its SHA-256 against `ai_engine/models/model_metadata.json` before loading it. The backend integration environment uses `backend\.venv\Scripts\python.exe`; run `-m pip install -r ai_engine\requirements.txt` only when evaluation extras are needed and after checking package resolution preserves the pinned core versions. AI remains off by default; enable it only in an explicit local/demo configuration with a temporary or designated demo database. Test-double routing checks are not trained-model results. The confidence cutoff is 0.65 and the 0.15 margin check is redundant for normalized probabilities at that cutoff; confidence is not calibrated.

## Analytics, heatmap, and clustering

Analytics are calculated from stored complaint rows. The daily trend covers the current day and previous six calendar days in Asia/Kolkata (fixed UTC+05:30), including zero-count days. `urgent_unresolved` counts stored High and Critical priorities that are not Resolved. A fallback complaint's provisional Medium priority has not undergone an urgency assessment; a low urgent count does not show that other complaints are safe.


Heatmap records use only valid coordinates actually stored on complaints, with weight 1. Clustering is optional and validates model membership against real complaint rows. `GET /api/admin/clusters` keeps an array response and adds `X-CivicPulse-Clustering-Available: true|false`. An unavailable engine returns an empty array with `false`; that means clustering could not run, not that no related complaints exist. The frontend cluster page reads this header through a backward-compatible header-aware Axios helper and shows distinct unavailable, empty, results, loading, and error states.


## AI verification commands

From the repository root, use the approved integration interpreter:

```powershell
backend\.venv\Scripts\python.exe -m pytest ai_engine\tests -v
backend\.venv\Scripts\python.exe -m ai_engine.demo
backend\.venv\Scripts\python.exe -m ai_engine.evaluate_heldout
backend\.venv\Scripts\python.exe -m pytest backend\tests ai_engine\tests -v
```

The held-out evaluator checks the approved model checksum before deserialization, reproduces the group split with seed 42, performs inference only (no fitting or tuning), and writes `ai_engine/reports/heldout_test_metrics.json` separately from validation outputs. These measurements use a synthetic dataset and must not be presented as real-world performance.


## Isolated AI-enabled demonstration

For a disposable local database, set these process-local values in the PowerShell window used for provisioning and Flask startup. `DATABASE` overrides the normal ignored local database path; no existing application data is opened:

```powershell
New-Item -ItemType Directory -Force "$env:TEMP\civicpulse-demo" | Out-Null
$env:DATABASE = "$env:TEMP\civicpulse-demo\demo.sqlite"
$env:AI_ENABLED = 'true'
python -m backend.cli
python -m backend.app
```

The CLI interactively provisions the central administrator and does not echo the password. Use the same configured `SECRET_KEY` in the CLI and Flask process; never print or share it. In a second PowerShell window, set the same `DATABASE` and `AI_ENABLED` values if provisioning there, and start the frontend:

```powershell
$env:VITE_USE_MOCK = 'false'
$env:VITE_API_BASE_URL = '/api'
$env:VITE_BACKEND_PROXY_TARGET = 'http://localhost:5000'
npm run dev
```

Open `http://localhost:5173`; Flask binds to `http://localhost:5000`. This local demo setup is not a production deployment. When finished, stop both processes and remove only the explicitly created `$env:TEMP\civicpulse-demo` directory.

The frozen model's validation accuracy is 89.63%. On the 270-record held-out synthetic test split, accuracy is 87.78%, macro precision 89.28%, macro recall 87.78%, macro F1 87.65%, and weighted F1 87.65%. At the unchanged 0.65 confidence threshold, 0 of 270 held-out items qualify for automatic routing; the validation split has 4 of 270 qualify (1.48%), all 4 correctly classified. Classification accuracy and routing coverage measure different behavior. Human review is expected for low-confidence complaints. The 0.15 probability-margin rule is mathematically redundant at a 0.65 top probability for normalized class probabilities, because the runner-up cannot exceed 0.35 and the margin must therefore be at least 0.30. These synthetic results do not establish calibrated confidence or real-world performance. Direct production-engine comparisons found zero prediction, confidence, or review-decision mismatches on either split. Validation top confidence ranged 0.2121?0.6971 (mean 0.4000, median 0.3867); held-out top confidence ranged 0.1992?0.5791 (mean 0.3623, median 0.3619). The smoke-test water complaint is a specific example outside the held-out rows, so its 0.7358 confidence does not imply test-set routing coverage. See the held-out metrics JSON for percentiles and confidence bins.


## Hackathon demonstration sequence

1. Run `backend\.venv\Scripts\python.exe -m ai_engine.demo` to show actual model loading, the clear water-leak example, the ambiguous example, urgency, extractive summary, duplicate suggestion, and a nearby cluster. Values are computed from the frozen model and current rules.
2. In the local AI-enabled web app, register and sign in as a fictional citizen. Submit the clear complaint text from `ai_engine/demo.py` at the demo coordinates and confirm its actual prediction and assignment in the citizen receipt and administrator queue.
3. Submit the demo's vague complaint; confirm it enters the central review queue. A central administrator manually assigns it.
4. Sign in as the matching department administrator, move the complaint to In Progress, then resolve it with remarks.
5. Return to the citizen account and inspect the complaint status timeline and resolution remarks.
6. As central administrator, inspect database-backed analytics, heatmap points, duplicate candidates, and smart clusters. Submit a similar incident far from the demo coordinates to show the location constraint.

All examples use fictional information. A specific smoke example may route automatically even though the held-out synthetic set had zero automatic-routing coverage at the production threshold. Officers retain review and resolution authority; duplicate and cluster outputs are suggestions only.
# Multilingual complaint handling (English, Tamil, Hindi)

The existing classifier remains an English model. English complaints use it directly. Tamil and Hindi are detected conservatively, then require an explicitly configured translation provider to create the separate `processed_title` and `processed_description` used by AI. The citizen's original `title` and `description` are never replaced. If language detection is uncertain, translation is unavailable, or provider output is invalid, the submitted complaint is retained and sent to Under Review with no department prediction or confidence.

The default is disabled. Copy the settings below into `backend/.env` only when a provider has been selected and approved for the deployment:

```dotenv
CIVICPULSE_TRANSLATION_ENABLED=false
CIVICPULSE_TRANSLATION_PROVIDER=disabled
CIVICPULSE_TRANSLATION_HTTP_URL=
CIVICPULSE_TRANSLATION_HTTP_TOKEN=
CIVICPULSE_TRANSLATION_ALLOW_LOCAL_HTTP=false
CIVICPULSE_TRANSLATION_TIMEOUT_SECONDS=8
CIVICPULSE_INDIC_EN_MODEL_PATH=
```

`http_json` is an adapter contract, not an included hosted service. It sends each complaint title and description to the explicitly configured endpoint as separate requests over HTTPS, with a bearer token, 15-second maximum request timeout and one retry. This transmits sensitive complaint content to that operator and may incur costs; do not enable it without privacy, retention and quota review. Plain HTTP is refused except for explicitly allowed loopback development endpoints.

`indictrans2_local` is implemented as a lazy CPU INT8 CTranslate2 adapter, using IndicTrans2's IndicProcessor preprocessing/postprocessing and SentencePiece vocabularies. It does not import model-supplied Python or enable `trust_remote_code`. The configured model directory must contain `model.bin` and `vocab/model.SRC` plus `vocab/model.TGT`. One inference is serialized at a time; inputs over 10,000 characters or 160 source tokens are rejected and sent to review instead of being truncated. The application never fetches weights at runtime.

This checkout does not include CTranslate2 dependencies or converted model weights. The available system memory measured during integration was about 0.98 GiB; the gated full precision HF checkpoint is about 913 MiB before Python/runtime overhead, so it was not loaded or converted. The adapter remains unready until an official-compatible CTranslate2 artifact and reviewed package environment are provisioned. Keep runtime files outside Git. The upstream IndicTrans2 project documents CTranslate2 inference and Fairseq checkpoint ports; validate the exact artifact provenance and model revision before use. [IndicTrans2](https://github.com/AI4Bharat/IndicTrans2), [Indic-En model card](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M), [CTranslate2 Fairseq guide](https://opennmt.net/CTranslate2/guides/fairseq.html).

For later provisioning, use a separate environment and cache on D: after local Hugging Face access and network connectivity are confirmed. Authenticate interactively with `hf auth login` (never place a token in a command or file), then download only the approved CTranslate2 inference artifact at a pinned revision. Exact artifact download commands depend on the verified repository layout and are intentionally not provided until its contents and provenance can be inspected. Do not deserialize the gated Transformers checkpoint in this application.

The complaint schema migration adds nullable processed fields and language/status metadata with additive `ALTER TABLE` operations. Existing rows receive `und` / `not_assessed`; the migration does not infer language for old text or rewrite source statements, histories, IDs, or relations. Startup migration is idempotent.

The interface offers a persistent English/Tamil/Hindi preference and locale-aware dates, and the static application interface now uses matching resource keys for the three locales. User-entered text, model-generated content, and server error strings are not automatically translated. Reverse translation and translated summaries/remarks are not implemented. Resource parity and key usage are checked by `npm run check:i18n`; this static check does not replace visual browser review. Mock providers verify workflow only, not translation quality. Genuine Tamil/Hindi inference remains unverified because no runtime weights were provisioned.

To run the focused deterministic checks without installing anything:

```powershell
backend\.venv\Scripts\python.exe -m pytest ai_engine/tests/test_multilingual.py backend/tests/test_complaints.py -q
```
