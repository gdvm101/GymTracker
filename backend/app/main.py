from fastapi import FastAPI

from app.api import auth, exercises, health, programs, statistics, users, workouts
from app.core.config import get_settings
from app.core.errors import install_error_handlers


def create_app() -> FastAPI:
    get_settings()
    app = FastAPI(title="GymTracker", version="0.4.0", docs_url="/api/v1/docs",
                  redoc_url=None, openapi_url="/api/v1/openapi.json")
    install_error_handlers(app)
    for module in (health, auth, users, exercises, programs, workouts, statistics):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
