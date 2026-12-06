# SCIP System Architecture

## 1. High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Edge["Physical Campus Edge (ESP32 Nodes)"]
        RC522["RC522 RFID Reader (SPI)"] --> ESP32["ESP32 DevKit v1 + LittleFS Buffer"]
        PIR["HC-SR501 PIR Sensor (Motion/Activity)"] --> ESP32
        ESP32 --> OLED["SSD1306 OLED + Buzzer"]
    end

    subgraph Client["Next.js 16 + React + TypeScript Frontend"]
        PUB["Public & Portal Auth (/login/admin, /faculty, /student)"]
        ADM["Admin Command Portal"]
        FAC["Faculty Teaching Portal"]
        STU["Student Intelligence Portal"]
    end

    subgraph Backend["Python FastAPI Backend"]
        AUTH["Auth & RBAC (Argon2id, HTTP-only JWT, CSRF, TOTP 2FA)"]
        IOT["IoT Gateway (/api/iot/* + MQTT)"]
        ATT["Transactional Attendance + SHA-256 Hash Chain"]
        TT["Constraint Timetable Solver"]
        AI["Explainable AI Analytics & Scoped Campus Assistant"]
        WS["WebSocket Hub (/ws/campus)"]
    end

    subgraph Data["Persistence & Messaging"]
        DB["PostgreSQL (Prod) / SQLite (Dev) + Alembic"]
        REDIS["Redis Cache & Rate Limit"]
        MQTT["Mosquitto MQTT Broker"]
        LLM["OpenAI / Gemini API (Server-side only)"]
    end

    ESP32 <-->|"HTTPS REST / X-Device-ID + X-Device-Key"| IOT
    ESP32 -.->|"Optional MQTT"| MQTT
    MQTT -.-> IOT
    Client <-->|"HTTPS + HTTP-only Cookie + CSRF"| Backend
    Client <-->|"WebSocket Live Updates"| WS
    Backend <--> DB
    Backend <--> REDIS
    AI -.->|"Server-side API Key"| LLM
```

## 2. Security & Privacy Architecture
- **Password Hashing**: Argon2id via `argon2-cffi` (`time_cost=2, memory_cost=65536, parallelism=2`).
- **Session Strategy**: HTTP-only `scip_access_token` JWT cookie backed by revocable `user_sessions` table + double-submit `scip_csrf` / `X-CSRF-Token` validation on mutating requests.
- **Role Enforcement**: Separate `/api/auth/login/{portal}` endpoints enforce portal-role alignment; server-side `require_roles` and `require_permission` dependencies guard every endpoint.
- **Tamper-Evident Logs**: `attendance_records` and `audit_logs` chain `SHA-256` hashes from `GENESIS` so modifications require an audited reason and remain verifiable via `/api/admin/system/audit-logs`.
- **IoT Honesty & Verification**:
  - RFID card scans confirm card presence, not physical identity; sessions can enforce `requires_supervised_verification=true` so faculty verify physical presence.
  - PIR motion sensors report `activity_detected` / `idle`, never exact student headcount.
