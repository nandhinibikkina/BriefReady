from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError
from .config import settings
from .database import close_mongo_connection, connect_to_mongo, ping_db
from .services.llm import llm_service
from .routers import (
    activity,
    auth,
    briefs,
    budget_estimations,
    clarifications,
    dashboard,
    deliverables,
    freelancers,
    llm_analysis,
    notifications,
    project_requests,
    projects,
    proposals,
    scope_changes,
    versions,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="BriefReady — From Project Clarity to Continuous Scope Management.",
    lifespan=lifespan,
)

_LOCAL_CORS_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$"
_extra_cors_regex = settings.cors_origin_regex.strip()
_combined_cors_regex = (
    f"(?:{_LOCAL_CORS_ORIGIN_REGEX})|(?:{_extra_cors_regex})"
    if _extra_cors_regex
    else _LOCAL_CORS_ORIGIN_REGEX
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=_combined_cors_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(PyMongoError)
async def pymongo_exception_handler(request: Request, exc: PyMongoError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "detail": "Database connection unavailable. Please ensure MongoDB is running on port 27017.",
        },
    )


app.include_router(auth.router)
app.include_router(freelancers.router)
app.include_router(project_requests.router)
app.include_router(dashboard.router)
app.include_router(projects.router)
app.include_router(briefs.router)
app.include_router(budget_estimations.router)
app.include_router(llm_analysis.router)
app.include_router(clarifications.router)
app.include_router(deliverables.router)
app.include_router(proposals.router)
app.include_router(scope_changes.router)
app.include_router(versions.router)
app.include_router(notifications.router)
app.include_router(activity.router)


@app.get("/api/health", tags=["Health"])
async def health_check():
    ai_configured = llm_service.is_live_enabled()
    db_connected = await ping_db()
    return {
        "status": "ok" if db_connected else "degraded",
        "service": "BriefReady API",
        "version": settings.app_version,
        "database": "connected" if db_connected else "disconnected",
        "ai_mode": "live_llm" if ai_configured else "rule_based",
        "ai_provider": llm_service.active_provider(),
    }


FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
FRONTEND_INDEX = FRONTEND_DIST_DIR / "index.html"

if FRONTEND_INDEX.is_file():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_spa_root():
        return FileResponse(FRONTEND_INDEX)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_routes(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
        resolved_dist = FRONTEND_DIST_DIR.resolve()
        candidate = (resolved_dist / full_path).resolve()
        if candidate.is_relative_to(resolved_dist) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_INDEX)
else:

    @app.get("/", tags=["Health"])
    async def root():
        return {
            "service": "BriefReady API",
            "version": settings.app_version,
            "status": "ok",
            "docs": "/docs",
            "health": "/api/health",
        }
