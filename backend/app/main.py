"""FastAPI application entrypoint for MindVault."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.config import Settings, get_settings
from app.database import db_manager
from app.routers import (
    assistant,
    auth,
    documents,
    graph,
    integrations,
    knowledge,
    search,
    settings as settings_router,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        db_manager.connect(cfg)
        yield
        db_manager.disconnect()

    app = FastAPI(
        title="MindVault API",
        description="AI-Powered Personal Knowledge Management & Intelligence System",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RuntimeError)
    async def database_unavailable_handler(_request: Request, exc: RuntimeError) -> JSONResponse:
        if "Database connection" in str(exc):
            return JSONResponse(
                status_code=503,
                content={"detail": "Database service is temporarily unavailable. Verify MONGODB_URI."},
            )
        logger.error("Unhandled runtime error: %s", exc)
        return JSONResponse(status_code=500, content={"detail": "An unexpected error occurred."})

    @app.exception_handler(PyMongoError)
    async def pymongo_error_handler(_request: Request, exc: PyMongoError) -> JSONResponse:
        logger.error("MongoDB operation error: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"detail": "Database request failed temporarily. Please try again."},
        )

    @app.get("/health", tags=["System"])
    @app.get("/api/health", tags=["System"])
    def health_check() -> dict[str, object]:
        db_ok = db_manager.is_connected()
        return {
            "status": "ok" if db_ok else "degraded",
            "app": cfg.app_name,
            "database_connected": db_ok,
            "nvidia_configured": cfg.nvidia_configured,
        }

    app.include_router(auth.router)
    app.include_router(knowledge.router)
    app.include_router(documents.router)
    app.include_router(search.router)
    app.include_router(assistant.router)
    app.include_router(graph.router)
    app.include_router(integrations.router)
    app.include_router(settings_router.router)

    return app


app = create_app()
