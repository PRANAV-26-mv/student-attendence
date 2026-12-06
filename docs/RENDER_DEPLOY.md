# Deploying SCIP on Render

This repository includes a Render Blueprint ([render.yaml](../render.yaml)) that provisions:
1. **`scip-postgres`** — Managed PostgreSQL database
2. **`scip-backend`** — Python FastAPI + Alembic migrations (`backend/`)
3. **`scip-frontend`** — Next.js App Router with same-origin `/api/*` proxy (`frontend/`)

---

## Option A: Single-Service Docker Deploy (Default Root Web Service)

If you create a **Web Service** in Render pointing directly at `PRANAV-26-mv/student-attendence` with Root Directory `.` and Language **Docker**, Render uses the root [Dockerfile](../Dockerfile), which runs both FastAPI (`127.0.0.1:8000`) and Next.js (`0.0.0.0:$PORT`) with same-origin `/api/*` proxying.

Recommended Environment Variables on the Render Web Service:
- `SECRET_KEY`: random 64-char secret
- `CSRF_SECRET_KEY`: random 64-char secret
- `COOKIE_SECURE`: `true`
- `SCIP_INITIAL_ADMIN_EMAIL`: e.g. `admin@gmail.com`
- `SCIP_INITIAL_ADMIN_PASSWORD`: your chosen admin password
- `SCIP_AUTO_SEED_DEMO`: `true` *(optional: seeds Sunflower/Mechanical/AS/IB blocks + Digital Library + demo Faculty/Student)*
- `SCIP_DEMO_FACULTY_EMAIL`: `faculty@gmail.com`
- `SCIP_DEMO_FACULTY_PASSWORD`: `faculty`
- `SCIP_DEMO_STUDENT_EMAIL`: `student@gmail.com`
- `SCIP_DEMO_STUDENT_PASSWORD`: `student`
- `DATABASE_URL`: *(optional)* attach a Render PostgreSQL External/Internal URL for persistent database storage across redeploys.

---

## Option B: Multi-Service Blueprint Deploy (`render.yaml`)

1. Push your latest code to GitHub (`https://github.com/PRANAV-26-mv/student-attendence`).
2. Log in to [Render Dashboard](https://dashboard.render.com).
3. Click **New +** -> **Blueprint**.
4. Connect your GitHub repository `PRANAV-26-mv/student-attendence`.
5. Render automatically detects `render.yaml` and prompts you for:
   - `SCIP_INITIAL_ADMIN_EMAIL`: e.g. `admin@gmail.com` (or your institutional admin email)
   - `SCIP_INITIAL_ADMIN_PASSWORD`: your chosen strong admin password
6. *(Optional)* If you also want the sample 4 blocks (`Sunflower`, `Mechanical`, `AS`, `IB`), `Digital Library`, and demo Faculty/Student accounts created automatically on first boot, set:
   - `SCIP_AUTO_SEED_DEMO=true`
   - `SCIP_DEMO_FACULTY_EMAIL=faculty@gmail.com`
   - `SCIP_DEMO_FACULTY_PASSWORD=<password>`
   - `SCIP_DEMO_STUDENT_EMAIL=student@gmail.com`
   - `SCIP_DEMO_STUDENT_PASSWORD=<password>`
7. Click **Apply** and wait for `scip-postgres`, `scip-backend`, and `scip-frontend` to finish building.
8. Open your `https://scip-frontend.onrender.com` URL and sign in at `/login`.

---

## Option B: Manual Service Setup on Render

If creating services manually in Render Dashboard:

### 1. PostgreSQL
- Create a **PostgreSQL** instance (`scip_db`). Copy the **Internal Database URL**.

### 2. Backend Web Service (`scip-backend`)
- **Root Directory**: `backend`
- **Runtime**: Python 3 (`PYTHON_VERSION=3.12.8`)
- **Build Command**: `pip install -r requirements-postgres.txt`
- **Start Command**: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/api/health`
- **Environment Variables**:
  - `DATABASE_URL=<Internal PostgreSQL URL>`
  - `SECRET_KEY=<random 64-char string>`
  - `CSRF_SECRET_KEY=<random 64-char string>`
  - `COOKIE_SECURE=true`
  - `COOKIE_SAMESITE=lax`
  - `ALLOWED_ORIGINS=https://<your-frontend>.onrender.com`
  - `SCIP_INITIAL_ADMIN_EMAIL=<your-admin-email>`
  - `SCIP_INITIAL_ADMIN_PASSWORD=<your-admin-password>`

### 3. Frontend Web Service (`scip-frontend`)
- **Root Directory**: `frontend`
- **Runtime**: Node (`NODE_VERSION=22`)
- **Build Command**: `npm ci && npm run build`
- **Start Command**: `npm run start -- -p $PORT`
- **Environment Variables**:
  - `NEXT_PUBLIC_USE_PROXY=true`
  - `BACKEND_INTERNAL_URL=https://<your-backend>.onrender.com`
  - `NEXT_PUBLIC_WS_URL=wss://<your-backend>.onrender.com/ws/campus`

---

## Notes for Render Free Tier
- Free web services spin down after 15 minutes of inactivity; the first request after idle takes ~30–50 seconds to wake up.
- Because `NEXT_PUBLIC_USE_PROXY=true` routes `/api/*` through Next.js on the same origin, `HttpOnly` auth cookies and CSRF protection work cleanly across browsers without third-party cookie blocking.
