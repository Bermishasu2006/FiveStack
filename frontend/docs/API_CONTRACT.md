## 25. Exact shared API contract

Use the following contract as the integration baseline.

The backend base URL during local development is:

`http://localhost:5000`

The frontend development URL is:

`http://localhost:5173`

Use relative `/api` requests with a Vite development proxy forwarding requests to Flask.

Configure Axios with credentials enabled.

Do not scatter Axios requests throughout React components.

Create a central API client and separate service modules.

All successful JSON responses should use:

`{ "success": true, "data": ... }`

All error responses should use:

`{ "success": false, "message": "Readable error message" }`

Handle HTTP status codes:

- 400: Invalid input.
- 401: Not authenticated.
- 403: Permission denied.
- 404: Resource not found.
- 409: Duplicate or conflicting resource.
- 500: Server error.

The following endpoints must be supported by the frontend service layer.

### Authentication

POST `/api/auth/register`

Request:

`{ "name": "Citizen Name", "email": "citizen@example.com", "password": "example-password" }`

Response data: Public user object.

Registration must create a citizen account only. Redirect to login after successful registration.

POST `/api/auth/login`

Request:

`{ "email": "citizen@example.com", "password": "example-password" }`

Response data: Public user object.

POST `/api/auth/logout`

Request: Empty body.

Response data: Null.

GET `/api/auth/me`

Response data: Current public user object.

Public user object:

`{ "id": 1, "name": "Citizen Name", "email": "citizen@example.com", "role": "citizen", "department_id": null, "department_name": null }`

Allowed role values:

- citizen
- central_admin
- department_admin

### Departments

GET `/api/departments`

Response data:

`[{ "id": 1, "name": "Water Supply" }]`

Department IDs are numeric.

### Complaint submission

POST `/api/complaints`

Request:

`{ "title": "Water leakage", "description": "A water pipe burst near a school.", "location_name": "School Road", "latitude": 12.84, "longitude": 80.15 }`

Response data: Complaint object.

Example complaint object:

```
{
  "complaint_id": "CP-0001",
  "title": "Water leakage",
  "description": "A water pipe burst near a school.",
  "location_name": "School Road",
  "latitude": 12.84,
  "longitude": 80.15,
  "predicted_department": "Water Supply",
  "department_id": 1,
  "department_name": "Water Supply",
  "confidence": 0.91,
  "priority": "High",
  "urgency_reason": "Potential safety risk near school",
  "summary": "Burst water pipe near school",
  "status": "Assigned",
  "review_reason": null,
  "resolution_remarks": null,
  "duplicate_matches": [],
  "status_history": [
    {
      "status": "Submitted",
      "remarks": "Complaint received",
      "created_at": "2026-12-17T10:30:00Z"
    },
    {
      "status": "Assigned",
      "remarks": "Assigned to Water Supply",
      "created_at": "2026-12-17T10:30:01Z"
    }
  ],
  "created_at": "2026-12-17T10:30:00Z",
  "updated_at": "2026-12-17T10:30:01Z"
}
```

This is illustrative sample data, not a real model prediction.

Priority values:

- Low.
- Medium.
- High.
- Critical.

Confidence is a number from 0 to 1 or null when unavailable.

Department ID and department name are null when no department has been assigned.

Predicted department is separate from the final assigned department.

The backend may omit or redact internal AI fields for citizen users.

Handle optional and null fields safely.

Duplicate match objects:

`{ "complaint_id": "CP-0002", "title": "Related complaint", "similarity": 0.85 }`

Duplicate information must be restricted to authorised administrator users.

### Citizen complaint history

GET `/api/complaints/my`

Response data: Array of authorised complaint objects.

### Complaint details

GET `/api/complaints/:id`

Use the public complaint ID, such as CP-0001, in the URL.

Response data: Authorised complaint object.

### Central administrator complaints

GET `/api/admin/complaints`

Response data: Array of complaint objects.

GET `/api/admin/review-queue`

Response data: Array of complaints requiring manual review.

### Manual assignment

PATCH `/api/admin/complaints/:id/assign`

Request:

`{ "department_id": 1, "remarks": "Reviewed and assigned to Water Supply" }`

Response data: Updated complaint object.

### Department administrator account creation

POST `/api/admin/department-users`

Request:

`{ "name": "Department Officer", "email": "officer@example.com", "password": "temporary-password", "department_id": 1 }`

Response data: Public user object.

GET `/api/admin/department-users`

Response data: Array of public department administrator objects.

### Department complaints

GET `/api/department/complaints`

Response data: Array of complaints belonging to the authenticated administrator's department.

### Department status update

PATCH `/api/department/complaints/:id/status`

Request:

`{ "status": "Resolved", "remarks": "Damaged water pipe repaired." }`

Response data: Updated complaint object.

### Analytics

GET `/api/admin/analytics`

Response data:

```
{
  "total_complaints": 0,
  "pending_review": 0,
  "assigned": 0,
  "in_progress": 0,
  "resolved": 0,
  "urgent_unresolved": 0,
  "by_department": [
    {
      "department_id": 1,
      "department_name": "Water Supply",
      "count": 0
    }
  ],
  "by_status": [
    { "status": "Assigned", "count": 0 }
  ],
  "by_priority": [
    { "priority": "High", "count": 0 }
  ],
  "daily_trend": [
    { "date": "2026-12-17", "count": 0 }
  ]
}
```

### Heatmap

GET `/api/admin/heatmap`

Response data:

```
[
  {
    "latitude": 12.84,
    "longitude": 80.15,
    "weight": 1,
    "department_id": 1,
    "priority": "High",
    "status": "Assigned"
  }
]
```

### Smart clusters

GET `/api/admin/clusters`

Response data:

```
[
  {
    "cluster_id": "CL-001",
    "label": "Related water leakage reports",
    "department_name": "Water Supply",
    "complaint_count": 2,
    "highest_priority": "High",
    "latitude": 12.84,
    "longitude": 80.15,
    "complaint_ids": ["CP-0001", "CP-0002"]
  }
]
```

### Backend health check

GET `/api/health`

Response data:

`{ "status": "ok" }`

### Integration rules

Use ISO 8601 timestamps.

Format dates for Indian users using the Asia/Kolkata timezone.

Use consistent field names.

Use `complaint_id` as the public complaint identifier.

Do not create additional API endpoints without coordination.

For profile pages, display existing user information from AuthContext. Do not implement profile editing without an agreed endpoint.

Perform simple search and filtering on returned lists for the hackathon prototype.

Document any necessary API contract changes and communicate them to the backend developers before implementing them.

For session-based security, support a CSRF token header if the backend team enables CSRF protection. Agree on the token delivery mechanism before integration.

