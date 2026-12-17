# Backend handoff

## Ownership and current responsibilities

The project handoff roster from the CivicPulse development plan is:

- **Monisha** — citizen-facing application and complaint submission experience.
- **Siddika** — backend/API and integration coordination.
- **Buvaneshwari** — AI/ML engine and model integration.
- **Pooja** — validation, demo coordination, and project documentation.

Coordinate contract questions through the team's normal channel; this report does not send messages or change teammate files. The Flask backend owns authentication, server-side role/department authorization, SQLite records, complaint workflow, and database-backed analytics. The AI engine remains optional and is not functional in this checkout.

## Integrating the frontend

Start Flask at `http://localhost:5000`, then run Vite with `VITE_USE_MOCK=false`, `VITE_API_BASE_URL=/api`, and `VITE_BACKEND_PROXY_TARGET=http://localhost:5000`. Set these in the process environment or the developer's private frontend env file. The default trusted browser origin is `http://localhost:5173`.

The API uses a session cookie after login. Keep Axios requests same-origin through Vite; do not send API mutations directly from a browser to a different origin without configuring credentials, CORS, and trusted origins. Logout with a POST and an empty body is supported. See `API_CONTRACT.md` for the endpoints and serializer scope.

The clustering API exposes `X-CivicPulse-Clustering-Available`. The current frontend does not inspect it. The cluster page should check this header and show an unavailable notice when it is `false`; otherwise an empty array can be mistaken for a valid no-cluster result. That frontend change was intentionally left for its owning teammate.

## AI integration status

`ai_engine/engine.py`, `ai_engine/urgency.py`, and `ai_engine/summarizer.py` are empty in the reviewed checkout. `CivicPulseAI` is therefore not importable. A model artifact exists, but its embedded metadata refers to scikit-learn 1.9.1; the backend environment does not have scikit-learn/joblib installed. The artifact has not been loaded or evaluated. Keep `AI_ENABLED=false`; complaints are retained and routed to human review with provisional Medium priority. Do not describe adapter test doubles as trained model results.

Before enabling AI, Buvaneshwari should provide the compatible engine interface, verified dependency lock/install, safe model-loading behavior, and representative inference tests. The backend adapter validates output before using it. Clustering likewise remains unavailable until a compatible implementation is present.

## Local backend start and tests

See the setup and secret handling in `README.md`. Provision the central administrator using `python -m backend.cli`, which prompts without echoing credentials. Use only fictional data in a demo. The test suite uses isolated temporary SQLite databases. No teammate data or existing database should be overwritten.
