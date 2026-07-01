"""
ClassGuard AI — application entry point.

A real-time classroom monitoring backend that uses Google Gemini to
detect controversial statements in live class transcripts.

Run with:
    uvicorn main:app --reload --port 8000
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.logging_config import configure_logging, get_logger
from database import init_db, ping
from prompts.moderation import PROMPT_VERSION
from routes import analyze_routes, auth_routes, moderation_routes, session_routes

configure_logging()
logger = get_logger("classguard.startup")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify the MongoDB connection and ensure indexes exist on startup."""
    try:
        await ping()
        await init_db()
        logger.info(
            "Connected to MongoDB and ensured indexes (prompt v%s).", PROMPT_VERSION
        )
    except Exception as exc:  # noqa: BLE001
        # Surface connection problems loudly rather than failing per-request.
        logger.error("MongoDB initialization failed: %s", exc)
    yield


app = FastAPI(
    lifespan=lifespan,
    title="ClassGuard AI",
    description=(
        "Real-time classroom monitoring system that uses Google Gemini AI "
        "to detect controversial statements in live class transcripts."
    ),
    version="1.0.0",
)

# --------------------------------------------------------------------------- #
# CORS — permissive for development.
# --------------------------------------------------------------------------- #
origins = ["http://localhost:3000", "http://localhost:5173", "*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------------------------------- #
# Routers
# --------------------------------------------------------------------------- #
app.include_router(auth_routes.router)
app.include_router(analyze_routes.router)
app.include_router(session_routes.router)
app.include_router(moderation_routes.router)


@app.get("/", tags=["Health"])
def health_check():
    """Simple health check / welcome endpoint."""
    return {"status": "ok", "service": "ClassGuard AI", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
