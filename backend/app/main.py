from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import close_db, init_db
from .routers import account, auth, catalog, health
from .state import seed

STATIC_MEDIA = Path(__file__).resolve().parent.parent / "static" / "media"


def create_app() -> FastAPI:
    seed()
    init_db()
    STATIC_MEDIA.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="TeaCinema API", version="1.0.0")
    app.add_event_handler("shutdown", close_db)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.mount(
        "/media",
        StaticFiles(directory=str(STATIC_MEDIA)),
        name="media",
    )
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(account.router)
    return app


app = create_app()
