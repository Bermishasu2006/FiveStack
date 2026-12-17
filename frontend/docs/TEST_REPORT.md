# Test report

Dependency installation blocked by DNS (EAI_AGAIN registry.npmjs.org). Browser, production build and all functional scenarios are NOT TESTED. Real integration is waiting for backend.

## 31. Mandatory testing

Run:

```
npm install
npm run dev
npm run build
```

Ensure the application compiles successfully.

If an npm lint script exists, run it and fix relevant errors.

Test the following scenarios:

1. Landing page opens.
2. Citizen registration works in mock mode.
3. Valid login redirects to the correct role.
4. Invalid login displays an error.
5. Citizen submits a complaint.
6. Complaint ID is displayed.
7. Complaint appears in citizen history.
8. Confident mock prediction routes to the correct department.
9. Ambiguous mock complaint appears in the central review queue.
10. Central admin creates a department administrator account.
11. New mock department administrator can log in.
12. Central admin manually assigns a complaint.
13. Assigned complaint appears in the correct department dashboard.
14. Department administrator cannot view other department records.
15. Department administrator updates status to In Progress.
16. Department administrator resolves the complaint with remarks.
17. Citizen sees the updated status.
18. Heatmap renders sample locations.
19. Cluster page displays related incident candidates.
20. Dashboard charts update when complaint data changes.
21. Logout clears authenticated state.
22. Protected routes reject unauthorised roles.
23. Browser refresh restores the correct mock or real session.
24. Mobile layout remains usable.
25. Real mode does not silently display mock data.
26. Missing backend displays a connection error.
27. Production build succeeds.

Document each test as:

- Passed.
- Failed.
- Not tested.
- Waiting for backend integration.

Do not mark real backend integration tests as passed when only mock mode has been tested.

