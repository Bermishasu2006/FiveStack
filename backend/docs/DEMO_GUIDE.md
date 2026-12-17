# CivicPulse AI backend demo guide

## Preparation

1. Start the backend with a configured private `SECRET_KEY` and `AI_ENABLED=false`.
2. Provision a central administrator through `python -m backend.cli`; use a temporary fictional account and do not project or share its password.
3. Start the frontend with mock mode disabled and its Vite `/api` proxy targeting the local backend.
4. Use fictional names, email addresses, complaint text, and a generalized public test location. Avoid personal data and precise private-home coordinates.

## Demonstration flow

1. Register a fictional citizen. Show the resulting account has the `citizen` role and contains no password/hash fields.
2. Log in and submit a sample road, water, or lighting complaint. Because the AI engine is not implemented in this checkout, the response is explicitly in `Under Review`, without a department prediction, and with provisional Medium priority.
3. Log in as the central administrator. Show the review queue and create a fictional department administrator for the relevant department.
4. Assign the complaint to that department with a short administrative remark.
5. Log in as the department administrator. Show that only assigned department complaints are listed, then update from `Assigned` to `In Progress` and to `Resolved` with resolution remarks.
6. Return to the citizen account and show the status/history tracking.
7. Show central-admin analytics and heatmap derived from the actual sample records. Heatmap data appears only if the submitted sample has valid coordinates.
8. If presenting clustering, call it unavailable when `X-CivicPulse-Clustering-Available: false` and the response array is empty. Do not infer that this means the system found no related complaints.

## What the demo proves

It demonstrates backend sessions, role and department boundaries, complaint persistence, human review fallback, assignment/status workflow, and database-backed analytics. It does not demonstrate trained AI classification, urgency, summarization, duplicate detection, or clustering. The frontend does not yet display the cluster availability header, so explain that API limitation if the cluster screen is shown.
