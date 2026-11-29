"""MEDRAS AI FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.core import router as core_router
from app.core.config import ensure_directories, get_settings
from app.core.http_policy import apply_http_policy
from app.db.database import async_session_maker, close_db, init_db
from app.db.seed import seed_demo_profiles


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.APP_ENV == "production" and (
        not settings.PUBLIC_DEMO or not settings.DEMO_MODE
        or len(settings.SECRET_KEY) < 32 or settings.SECRET_KEY == "medras-development-only-change-before-use"
        or settings.LLM_PROVIDER != "none"
    ):
        raise RuntimeError("Production requires synthetic demo mode, a private signing key and keyless evidence processing.")
    ensure_directories()
    await init_db()
    async with async_session_maker() as db:
        await seed_demo_profiles(db)
    yield
    await close_db()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Medical Evidence-driven Document Retrieval and Action Support (Experimental Prototype)",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.TRUSTED_WEB_ORIGINS.split(",") if origin.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    apply_http_policy(app, settings)
    app.include_router(core_router)
    return app


app = create_app()
