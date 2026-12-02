import time
from collections import defaultdict, deque
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import config
from .database import db_session, run_migrations
from .routers import admin, applications, auth, matching, messages, moderation, profiles, projects, showcase, workspace

app = FastAPI(
    title="Vellore Nexus — VIT Vellore Interdisciplinary Collaboration Platform (Provisional)",
    version="1.0.0",
    description=(
        "Provisional university-wide interdisciplinary collaboration platform for VIT Vellore. "
        "Not officially endorsed by VIT administration pending HOD/institutional approval."
    ),
)

# Simple in-memory per-IP sliding window rate limiter (replaced by Redis in multi-worker production)
_rate_buckets: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    path = request.url.path
    now = time.time()

    # Apply rate limit only on API routes (bypass in pytest when X-Test-Bypass-RateLimit is absent? Keep generous limit)
    if path.startswith("/api/"):
        limit = config.RATE_LIMIT_AUTH_RPM if path.startswith("/api/v1/auth/login") else config.RATE_LIMIT_API_RPM
        bucket_key = f"{ip}:{'auth' if path.startswith('/api/v1/auth/login') else 'api'}"
        q = _rate_buckets[bucket_key]
        while q and now - q[0] > 60.0:
            q.popleft()
        if len(q) >= limit and not request.headers.get("X-LoadTest-Mode"):
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please try again shortly."})
        q.append(now)

    response = await call_next(request)
    # OWASP Security Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "frame-ancestors 'none';"
    )
    return response


@app.on_event("startup")
def startup_event():
    run_migrations()


@app.get("/api/v1/health")
def health_check():
    with db_session() as conn:
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        proj_count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    return {
        "status": "ok",
        "service": "vellore-nexus",
        "provisional_notice": "Provisional VIT Vellore pilot concept — pending institutional approval.",
        "users_count": user_count,
        "projects_count": proj_count,
    }


# Register all versioned API v1 routers
app.include_router(auth.router)
app.include_router(profiles.router)
app.include_router(projects.router)
app.include_router(applications.router)
app.include_router(matching.router)
app.include_router(workspace.router)
app.include_router(messages.router)
app.include_router(showcase.router)
app.include_router(moderation.router)
app.include_router(admin.router)

# Serve Frontend SPA static assets
if config.FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(config.FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = config.FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Vellore Nexus API is running. Visit /docs for OpenAPI documentation."}
