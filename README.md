# Smart Campus Intelligence Platform (SCIP)

**One Campus. One Platform. Infinite Possibilities.**  
*Developed by GVN Company.*

SCIP is a full-stack smart campus platform connecting physical IoT hardware (ESP32, RC522 RFID, PIR activity sensors) with role-based academic portals, explainable AI analytics, smart library workflows, constraint-based timetabling, and a Digital Twin campus map.

## Project Structure
- `backend/` — Python FastAPI + SQLAlchemy + Alembic + Argon2id + WebSockets + FPDF2
- `frontend/` — Next.js App Router + React + TypeScript + Tailwind CSS + Recharts + Lucide Icons
- `hardware/esp32/` — ESP32 Arduino/PlatformIO firmware (`scip_node.ino`) & wiring guide
- `docs/` — System architecture (`ARCHITECTURE.md`) & API documentation (`API_DOCS.md`)
- `docker-compose.yml` — Production stack (PostgreSQL, Redis, Mosquitto MQTT, FastAPI, Next.js)

---

## Local Installation & Setup

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env and set strong random values for SECRET_KEY and CSRF_SECRET_KEY
```

### 2. Backend Setup (Python FastAPI)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
```

#### Provision Initial Admin Account (Required — No Hardcoded Universal Credentials)
```bash
python -m app.cli provision-admin --email admin@yourcampus.edu --password "ChooseAStrongPassword123!" --name "Campus Admin"
```

#### Optional: Load Labeled Demonstration Dataset
```bash
python -m app.cli seed-demo
# Prints generated one-time demo faculty/student/device credentials to stdout.
```

#### Start Backend API Server
```bash
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

### 4. ESP32 Hardware Setup
1. Copy `hardware/esp32/config.h.example` to `hardware/esp32/config.h`.
2. Register your ESP32 node in **Admin Portal -> ESP32 Hardware** to receive its unique `X-Device-ID` and `X-Device-Key`.
3. Follow the SPI/I2C wiring diagram in `hardware/esp32/README.md` and flash `hardware/esp32/scip_node.ino`.

---

## Running Tests

### Backend Unit & Integration Tests
```bash
cd backend
pytest -v
```

### Frontend Lint, Typecheck & Production Build
```bash
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

---

## Production Deployment

1. Configure production environment variables (`.env`) with managed **PostgreSQL** (`postgresql+asyncpg://...`), **Redis**, `COOKIE_SECURE=true`, strong `SECRET_KEY` / `CSRF_SECRET_KEY`, and HTTPS `ALLOWED_ORIGINS`.
2. Place a TLS reverse proxy (Nginx / Caddy / Cloud Load Balancer) in front of `frontend:3000` and `backend:8000` with HTTPS enabled.
3. Launch services with Docker Compose:
```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.cli provision-admin --email admin@campus.edu --password "<strong-password>"
```
