# DoseMate Backend API Documentation

Base URL (local): `http://127.0.0.1:8000`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`

All protected endpoints require a Bearer token in the header:

```text
Authorization: Bearer <access_token>
```

## Authorization Rules
- **PATIENT**: Accesses only their own `patient_id` resources.
- **CAREGIVER**: Accesses a patient's resources only when an `APPROVED` record exists in `caregiver_connections`.
- **ADMIN**: Accesses `/admin/*` endpoints and can manage users and inspect audit logs. Actions are recorded in `admin_audit_logs`.

## Endpoints

### System
- `GET /` — API welcome message (public).
- `GET /health` — Health/readiness check (public; returns `503` if DB is down).
- `GET /test-db` — MySQL connectivity check (public; returns `503` if DB is down).

### Authentication
- `POST /auth/register` — Register a `PATIENT` or `CAREGIVER` (public; `409` on duplicate email/phone).
- `POST /auth/login` — Authenticate and receive signed HS256 Bearer token (`401` invalid credentials, `403` inactive).
- `POST /auth/logout` — Revoke current Bearer token server-side (protected).
- `GET /auth/me` — Fetch current authenticated user details (protected).

### Medical Reports & Protected Files
- `POST /reports/upload` — Multipart upload (`PDF`, `JPG`, `JPEG`, `PNG`, magic-byte validated, max 10 MB, optional `report_date`).
- `GET /reports?patient_id=` — List reports for a patient.
- `GET /reports/{report_id}` — Get report metadata.
- `PATCH /reports/{report_id}` — Update `report_date` and/or `report_type`.
- `GET /reports/{report_id}/file` — Protected file download (auth + ownership + path-traversal safe).

### OCR & Medical Data Extraction
- `POST /reports/{report_id}/process` — Run PyMuPDF / EasyOCR text extraction (upsert safe; sets `FAILED` on OCR error).
- `GET /reports/{report_id}/extracted-data` — Retrieve OCR text and status.
- `POST /reports/{report_id}/extract-test-results` — Parse & save lab test results (deduplicated).
- `GET /reports/{report_id}/test-results` — Retrieve parsed/verified test results.
- `POST /reports/{report_id}/extract-medicines` — Parse & save medicines (ignores lab units like `mg/dL`, deduplicated).
- `GET /reports/{report_id}/extracted-medicines` — Retrieve parsed/verified medicines.

### Verification Workflow
- `PUT /reports/test-results/{result_id}/verify` — Confirm/edit a test result (auto-marks report `VERIFIED` when complete).
- `PUT /reports/extracted-medicines/{extracted_medicine_id}/verify` — Confirm/edit/reject an extracted medicine.

### AI Report Explanations (Gemini)
- `POST /reports/{report_id}/explanation` — Generate & store explanation in `EN`, `HI`, or `MR` from confirmed results only.
- `GET /reports/{report_id}/explanations?language_code=` — List saved explanations.

### Medicine Management
- `POST /medicines` — Add a medicine manually (`201`).
- `POST /medicines/from-extracted/{extracted_medicine_id}` — Promote confirmed extracted medicine (`409` if already added).
- `GET /medicines?patient_id=&status=` — List patient medicines.
- `GET /medicines/{medicine_id}` — Retrieve single medicine.
- `PUT /medicines/{medicine_id}` — Update medicine details or status.
- `DELETE /medicines/{medicine_id}` — Delete medicine (cascades schedules/reminders).

### Schedules & Reminders
- `POST /medicines/{medicine_id}/schedules` — Create schedule for an active medicine.
- `GET /medicines/{medicine_id}/schedules` — List schedules for a medicine.
- `PUT /schedules/{schedule_id}` — Update/toggle schedule.
- `DELETE /schedules/{schedule_id}` — Delete schedule.
- `POST /schedules/{schedule_id}/generate-reminders?start_date=&end_date=` — Generate idempotent reminders (max 366 days/call).
- `GET /reminders/today?patient_id=` — Get today's active reminders.
- `PUT /reminders/{reminder_id}/status` — Mark `TAKEN`, `SNOOZED`, or `SKIPPED` (with optional `notes`; `409` if already completed).
- `GET /reminders/history?patient_id=&limit=&action=` — Retrieve reminder event history.

### Health Trends
- `GET /health-trends/tests?patient_id=` — List confirmed dated numeric tests.
- `GET /health-trends?patient_id=&test_name=&start_date=&end_date=` — Historical series, comparison summary (`change`, `percent_change`, `trend_direction`, `reference_status`), and `missing_data` counts.

### Caregiver Connections
- `POST /caregivers/connections` — Create `PENDING` caregiver-patient connection (`409` duplicate).
- `GET /caregivers/connections` — List connections visible to the current user.
- `PUT /caregivers/connections/{connection_id}/status` — Patient/admin approves, rejects, or revokes; caregiver may revoke.

### Admin
- `GET /admin/users` — List all users (admin only).
- `PUT /admin/users/{user_id}/status` — Activate/deactivate user and log audit entry (admin only).
- `GET /admin/audit-logs?limit=` — View admin audit logs (admin only).

## Backup & Deployment
- **Backup database**: `python backend/scripts/backup_db.py` (uses `mysqldump` when available, else Python/SQLAlchemy SQL dump fallback).
- **Docker Compose**: `docker compose up --build` (runs MySQL 8.0 + FastAPI with healthchecks and persistent volumes).
- **Environment variables**: See `backend/.env.example`.
