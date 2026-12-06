# SCIP API Reference

Base URL: `http://localhost:8000` (OpenAPI/Swagger UI available at `/docs`)

## Authentication (`/api/auth`)
- `POST /api/auth/login/{portal}` (`admin` | `faculty` | `student`): Authenticate with email, password, and optional `totp_code`. Sets HTTP-only `scip_access_token` + `scip_csrf` cookies.
- `POST /api/auth/logout`: Revokes active session and clears cookies.
- `GET /api/auth/me`: Returns authenticated user profile, permissions, and preferences.
- `POST /api/auth/2fa/setup` & `POST /api/auth/2fa/enable` & `POST /api/auth/2fa/disable`: Manage TOTP two-factor authentication.
- `POST /api/auth/forgot-password` & `POST /api/auth/reset-password`: Email-verified token password reset.
- `GET /api/auth/login-activity`: Inspect recent login attempts and IP logs.

## IoT & ESP32 Hardware (`/api/iot`)
All `/api/iot/*` endpoints require `X-Device-ID` and `X-Device-Key` headers.
- `POST /api/iot/rfid/scan`: `{ "card_uid": "A1:B2:C3:D4", "scanned_at": "...", "offline_buffered": false }` -> Returns `recorded`, `duplicate`, `blocked`, `invalid_card`, or `no_session`.
- `POST /api/iot/rfid/sync-batch`: `{ "scans": [...] }` -> Synchronizes buffered offline scans from ESP32 LittleFS storage.
- `POST /api/iot/heartbeat`: Updates device online state, RFID/PIR health, RSSI, and broadcasts over `/ws/campus`.
- `POST /api/iot/sensors/event`: Ingests PIR motion/activity (`activity_detected` / `idle`) and optional temperature/light readings.

## Admin Portal (`/api/admin`, role: `admin`)
- `GET /api/admin/overview`: KPIs and department attendance analytics.
- `GET /api/admin/students`, `POST /api/admin/students`, `PATCH /api/admin/students/{id}`, `POST /api/admin/students/import-csv`
- `GET /api/admin/faculty`, `POST /api/admin/faculty`, `POST /api/admin/faculty/assign-subject`
- `GET /api/admin/rfid/cards`, `POST /api/admin/rfid/cards`, `POST /api/admin/rfid/cards/{id}/block`, `POST /api/admin/rfid/cards/{id}/replace`, `GET /api/admin/rfid/history`
- `GET /api/admin/devices`, `POST /api/admin/devices` (returns one-time `device_api_key`)
- `GET /api/admin/attendance`, `PATCH /api/admin/attendance/{id}/correct`, `GET /api/admin/reports/attendance.pdf`
- `GET /api/admin/academics/catalog`, `POST /api/admin/academics/departments`, `POST /api/admin/academics/courses`, `POST /api/admin/academics/subjects`, `POST /api/admin/classrooms`
- `POST /api/admin/timetables`, `POST /api/admin/timetables/auto-generate/{semester_id}`
- `GET /api/admin/system/audit-logs`, `GET /api/admin/system/roles`, `POST /api/admin/system/backup`

## Faculty Portal (`/api/faculty`, role: `faculty`)
- `GET /api/faculty/dashboard`, `GET /api/faculty/students`, `GET /api/faculty/timetable`
- `POST /api/faculty/attendance/sessions`, `POST /api/faculty/attendance/sessions/{id}/close`
- `GET /api/faculty/attendance/records`, `POST /api/faculty/attendance/records/{id}/verify-supervised`, `PATCH /api/faculty/attendance/records/{id}/correct`
- `GET /api/faculty/assignments`, `POST /api/faculty/assignments`, `POST /api/faculty/submissions/{id}/grade`, `POST /api/faculty/results`
- `POST /api/faculty/notices`, `POST /api/faculty/ai-assistant`, `GET /api/faculty/reports/attendance.pdf`

## Student Portal (`/api/student`, role: `student`)
- `GET /api/student/dashboard`, `GET /api/student/attendance`, `GET /api/student/academics`, `POST /api/student/assignments/{id}/submit`
- `GET /api/student/timetable`, `GET /api/student/library`, `POST /api/student/library/borrow`, `POST /api/student/library/return/{tx_id}`
- `POST /api/student/ai-assistant`
- `GET /api/student/notifications`, `POST /api/student/notifications/{id}/read`, `PUT /api/student/notification-preferences`, `PATCH /api/student/parent-consent`
- `GET /api/student/team-matching`, `POST /api/student/team-matching`

## Smart Campus Services (`/api/campus`, authenticated)
- `GET /api/campus/digital-twin`, `GET /api/campus/navigation`
- `GET /api/campus/labs`, `POST /api/campus/labs/bookings`
- `GET /api/campus/queues`, `POST /api/campus/queues/join`
- `GET /api/campus/lost-found`, `POST /api/campus/lost-found`
- `GET /api/campus/notices`, `POST /api/campus/emergency-alerts`, `POST /api/campus/emergency-alerts/{id}/resolve`
- `POST /api/campus/simulator/what-if`

## WebSocket (`/ws/campus`)
Streams JSON events: `attendance.recorded`, `device.heartbeat`, `sensor.activity`, `emergency.alert`.
