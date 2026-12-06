# Stage 1: Build Next.js frontend with same-origin /api proxy enabled
FROM node:22-bookworm-slim AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
ENV NEXT_PUBLIC_USE_PROXY=true
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000
ENV NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8000/ws/campus
RUN npm run build

# Stage 2: Final runtime image with Python 3.12 (FastAPI) + Node 22 (Next.js)
FROM python:3.12-slim-bookworm

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Bring Node.js 22 runtime binary from builder (matches Debian Bookworm glibc)
COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node

# Install backend dependencies (including PostgreSQL drivers)
COPY backend/requirements.txt backend/requirements-postgres.txt /app/backend/
RUN pip install --no-cache-dir -r /app/backend/requirements-postgres.txt

# Copy backend source
COPY backend/ /app/backend/

# Copy built frontend from builder stage
COPY --from=frontend-builder /app/frontend/.next /app/frontend/.next
COPY --from=frontend-builder /app/frontend/public /app/frontend/public
COPY --from=frontend-builder /app/frontend/package*.json /app/frontend/
COPY --from=frontend-builder /app/frontend/node_modules /app/frontend/node_modules
COPY --from=frontend-builder /app/frontend/next.config.ts /app/frontend/next.config.ts

# Copy startup script and normalize line endings
COPY start.sh /app/start.sh
RUN sed -i 's/\r$//' /app/start.sh && chmod +x /app/start.sh

ENV PORT=3000
ENV PYTHONUNBUFFERED=1
# Initial first-boot defaults when database is empty (override in Render Environment tab)
ENV SCIP_INITIAL_ADMIN_EMAIL=admin@gmail.com
ENV SCIP_INITIAL_ADMIN_PASSWORD=admin
ENV SCIP_AUTO_SEED_DEMO=true
ENV SCIP_DEMO_FACULTY_EMAIL=faculty@gmail.com
ENV SCIP_DEMO_FACULTY_PASSWORD=faculty
ENV SCIP_DEMO_STUDENT_EMAIL=student@gmail.com
ENV SCIP_DEMO_STUDENT_PASSWORD=student
EXPOSE 3000

CMD ["/app/start.sh"]
