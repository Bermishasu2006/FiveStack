# CivicPulse AI

### AI-Powered Citizen Grievance Intelligence and Resolution Platform

**Team:** FiveStack | **Event:** HackNorth – Polar Edition | **Problem Statement:** 1.3

> Progress submission — 17 December 2026. This repository contains a development prototype, not a production-ready public grievance service.

## Problem Overview

Citizen grievances can be delayed by manual classification, incorrect departmental routing, fragmented tracking and limited visibility into recurring civic issues. CivicPulse AI proposes a unified platform to streamline complaint submission, departmental coordination and transparent resolution tracking.

## Proposed Solution

Citizens submit complaints with descriptions and optional geographic coordinates. An AI-assisted classification engine recommends the relevant department. Uncertain predictions are routed to a central administrator for human review. Department administrators manage assigned complaints, while citizens track their resolution status. Geographic analytics help administrators identify recurring issues and complaint hotspots.

## Key Features and Innovations

- AI-assisted complaint classification and department routing.
- Confidence-based human review for uncertain predictions.
- Central administrator management of department-specific accounts.
- Role-based citizen, central administrator and department administrator dashboards.
- Complaint lifecycle tracking and resolution remarks.
- Priority assessment, complaint summaries and duplicate detection as proposed intelligence features.
- Geographic heatmaps and smart complaint clustering for administrative insights.
- Mock-mode frontend for independent development and demonstration.

## System Architecture

```mermaid
flowchart TD
    C[Citizen] --> UI[React frontend]
    A[Central administrator] --> UI
    D[Department administrator] --> UI
    UI --> API[Flask REST API - in development]
    API --> DB[(SQLite)]
    API --> ML[Python AI engine]
    ML --> R{Routing confidence}
    R -->|Sufficient| DA[Department assignment]
    R -->|Uncertain| HR[Central admin review]
    HR --> DA
    DA --> S[Status updates and resolution]
    S --> DB
    DB --> API
```

The diagram represents the intended integrated architecture. Live backend and AI integration are not yet verified.

## Complaint Lifecycle

`Submitted → Assigned → In Progress → Resolved`

Complaints requiring manual review follow `Submitted → Under Review → Assigned`. Resolution requires remarks. Citizens can track their own complaints; department administrators are intended to access only complaints assigned to their department.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, Vite, JavaScript, Bootstrap, CSS |
| Navigation and API client | React Router, Axios |
| Visualisation | Chart.js, Leaflet, React Leaflet |
| Backend (in development) | Python, Flask, REST APIs |
| Database (planned integration) | SQLite |
| AI/ML | Python, scikit-learn; TF-IDF and classification approach |
| Collaboration | Git, GitHub, feature branches |

## Repository Structure

```text
FiveStack/
├── README.md
├── .gitignore
├── frontend/
│   ├── README.md
│   ├── package.json
│   ├── package-lock.json
│   ├── .env.example
│   ├── src/
│   └── docs/
│       ├── API_CONTRACT.md
│       ├── FRONTEND_HANDOFF.md
│       └── TEST_REPORT.md
└── ai_engine/
```

The Flask backend is being developed separately on `feature/backend` and is not represented as a completed module in this snapshot.

## Getting Started — Frontend Demo

Prerequisites: Git and Node.js with npm. The frontend has been built successfully using Node.js 22 in the development environment.

```bash
git clone https://github.com/Bermishasu2006/FiveStack.git
cd FiveStack/frontend
npm ci
```

Create a local `.env` file from `.env.example`.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS/Linux:

```bash
cp .env.example .env
```

Ensure the local configuration contains:

```dotenv
VITE_USE_MOCK=true
VITE_API_BASE_URL=/api
VITE_BACKEND_PROXY_TARGET=http://localhost:5000
```

Start the frontend:

```bash
npm run dev
```

Open http://localhost:5173 (or the URL displayed by Vite).

To generate a production build:

```bash
npm run build
```

### Mock Demo Accounts

| Role | Email | Demo password |
| --- | --- | --- |
| Citizen | citizen@demo.test | DemoCitizen123! |
| Central administrator | admin@demo.test | DemoAdmin123! |
| Department administrator | water@demo.test | DemoWater123! |

These are demonstration-only credentials, not real user accounts. Mock data and simulated AI predictions must not be interpreted as live backend or model results.

## API and Integration

The frontend is designed to communicate with Flask REST endpoints under `/api`. The agreed contract covers authentication, departments, complaints, manual assignment, department user management, status updates and administrative analytics.

See [API contract](frontend/docs/API_CONTRACT.md) and [frontend handoff](frontend/docs/FRONTEND_HANDOFF.md).

Backend startup instructions and real-mode verification will be added after integration. The AI engine source is available in [ai_engine](ai_engine/); its testing is ongoing.

## Implementation Status — Progress Submission

| Component | Status |
| --- | --- |
| React frontend | Implemented; mock workflows reported working by team |
| Frontend production build | Passed |
| Initial AI engine | Committed and merged; testing ongoing |
| Shared GitHub main branch | Established |
| Flask backend and SQLite | In development |
| Real authentication and API integration | Pending verification |
| Live AI classification and routing | Pending integration and verification |
| End-to-end testing | Pending |

## Testing and Evaluation

The frontend production build completed successfully with Vite 6.0.5 (1,681 modules transformed). A non-blocking bundle-size warning was reported. Mock workflows were reported working by the team; this does not establish live API functionality.

Planned evaluation includes classification accuracy, precision, recall, F1-score, uncertain-prediction handling, role-based access, complaint lifecycle transitions and end-to-end integration. No unverified model accuracy or performance results are claimed.

See [frontend test report](frontend/docs/TEST_REPORT.md).

## Team FiveStack

| Member | Assigned responsibility |
| --- | --- |
| Bermisha | Flask backend, database and API integration |
| Buvaneshwari | AI/ML engine and evaluation |
| Monisha | Citizen interface and frontend development |
| Siddika | Administrative interfaces, maps and analytics |
| Pooja | Testing and documentation |
## 🚀 Live Demo

CivicPulse AI is deployed and accessible online.

**[Launch CivicPulse AI](https://civicpulse-ai-fivestack.onrender.com/)**

Developed by Team FiveStack for HackNorth – Polar Edition.

> Hosted on Render's free tier. The first request may take longer after inactivity. This application is a hackathon prototype intended for fictional demonstration data.

## Next Milestones

- Complete Flask APIs and database persistence.
- Validate the AI engine and integrate it with complaint routing.
- Connect the frontend to real APIs and verify role-based permissions.
- Complete end-to-end tests and document actual evaluation results.
- Refine the demonstration and final submission.

## Responsible Use

CivicPulse AI is a hackathon prototype. AI recommendations should support, not replace, accountable human decisions. Use fictional complaints and demonstration data during testing. Do not submit sensitive personal information or real emergency reports to this prototype.

---

Developed by **Team FiveStack** for **HackNorth – Polar Edition**.
