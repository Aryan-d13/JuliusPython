"""API routes package."""

from julius.api.routes.auth import auth_router
from julius.api.routes.credits import router as credits_router
from julius.api.routes.events import router as events_router
from julius.api.routes.health import router as health_router
from julius.api.routes.jobs import router as jobs_router
from julius.api.routes.metrics import router as metrics_router
from julius.api.routes.payments import admin_credits_router, payments_router

__all__ = [
    "admin_credits_router",
    "auth_router",
    "credits_router",
    "events_router",
    "health_router",
    "jobs_router",
    "metrics_router",
    "payments_router",
]
