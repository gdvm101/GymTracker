from fastapi import FastAPI

from app.api import (
    achievements, admin, ai, auth, exercises, groups, health, measurements, notifications, programs,
    social, statistics, users, workouts,
)
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.services.notifications_service import enabled_notification_kinds


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="GymTracker", version="0.24.0", docs_url="/api/v1/docs",
                  redoc_url=None, openapi_url="/api/v1/openapi.json")
    install_error_handlers(app)
    for module in (health, auth, users, programs, statistics):
        app.include_router(module.router, prefix="/api/v1")
    app.include_router(exercises.create_router(
        search=settings.feature_enabled("exercise_search"),
        details=settings.feature_enabled("exercise_details"),
    ), prefix="/api/v1")
    if settings.feature_enabled("program_delete"):
        app.include_router(programs.delete_router, prefix="/api/v1")
    records = settings.feature_enabled("records")
    awards = settings.feature_enabled("achievements")
    app.include_router(workouts.create_router(
        records=records, achievements=awards, edit=settings.feature_enabled("workout_edit"),
        delete=settings.feature_enabled("workout_delete"),
        history_filters=settings.feature_enabled("history_filters"),
    ), prefix="/api/v1")
    if awards:
        app.include_router(achievements.router, prefix="/api/v1")
    if settings.feature_enabled("friends"):
        app.include_router(social.router, prefix="/api/v1")
    if settings.feature_enabled("groups"):
        app.include_router(groups.router, prefix="/api/v1")
    if settings.ai_enabled:
        app.include_router(ai.router, prefix="/api/v1")
    if enabled_notification_kinds(settings):
        app.include_router(notifications.router, prefix="/api/v1")
    if settings.feature_enabled("privacy"):
        app.include_router(users.settings_router, prefix="/api/v1")
    if settings.feature_enabled("admin"):
        app.include_router(admin.router, prefix="/api/v1")
    if records:
        app.include_router(statistics.records_router, prefix="/api/v1")
    if settings.feature_enabled("volume"):
        app.include_router(statistics.volume_router, prefix="/api/v1")
    if settings.feature_enabled("weight_history"):
        app.include_router(statistics.weight_router, prefix="/api/v1")
        app.include_router(measurements.router, prefix="/api/v1")
    return app


app = create_app()
