from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, auth, campus, faculty, iot, student
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, init_db
from app.core.rate_limit import client_ip, rate_limiter
from app.services.provisioning import ensure_roles_and_permissions
from app.services.realtime import realtime_hub

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await ensure_roles_and_permissions(db)
        await db.commit()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Smart Campus Intelligence Platform (SCIP) REST & WebSocket API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        rate_limiter.check(f"api:{client_ip(request)}", settings.RATE_LIMIT_API_PER_MINUTE, 60)

    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(faculty.router)
app.include_router(student.router)
app.include_router(iot.router)
app.include_router(campus.router)


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "scip-backend",
        "version": "1.0.0",
    }


@app.websocket("/ws/campus")
async def campus_websocket(websocket: WebSocket):
    await realtime_hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await realtime_hub.disconnect(websocket)
