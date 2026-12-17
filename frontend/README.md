# CivicPulse AI — FiveStack
React/Vite frontend for HackNorth. Student prototype with fictional mock data or Flask API mode. No backend included.

## Windows PowerShell
From the extracted frontend directory:
```powershell
npm install
Copy-Item .env.example .env
npm run dev
```
Open http://localhost:5173. npm install downloads dependencies and generates package-lock.json (not included because registry access failed in the creation environment). npm run dev starts Vite. For production validation use `npm run build` and `npm run preview`. Preview needs a separately configured API proxy in real mode; use dev for local integration.

Demo accounts: citizen@demo.test / DemoCitizen123!, admin@demo.test / DemoAdmin123!, water@demo.test / DemoWater123!. Only fictional data and passwords should be entered in mock mode; browser storage is not secure. Reset demo data from sidebar.

Real mode: set VITE_USE_MOCK=false in .env, start Flask on port 5000, restart Vite. Axios sends session cookies; no mock fallback. Backend must enforce permissions and redact citizen data. CSRF delivery and mandatory password change are not implemented pending backend agreement.

## Collaboration
Copy into the existing repository only after inspecting existing frontend files. Monisha owns public/citizen components; Siddika owns admin/department/maps/charts. Current prototype groups page components in App.jsx; split into role-specific files before parallel editing. Coordinate shared API/context/styles. Use feature/frontend-citizen and feature/frontend-admin branches, pull requests, no force push. No Git operations were performed here.

## Limitations
Dependency install/build/browser testing blocked by network. Mock scenarios are illustrative rules, not AI. Cluster seed is static. Map tiles need internet. Some requested finer-grained modules and dashboard previews are consolidated or absent. No production security claim. AI-assisted source generation; review and test before submission.
