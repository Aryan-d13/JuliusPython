"""API routes package."""

from julius.api.routes.events import router as events_router
from julius.api.routes.health import router as health_router
from julius.api.routes.jobs import router as jobs_router
from julius.api.routes.metrics import router as metrics_router

__all__ = ["events_router", "health_router", "jobs_router", "metrics_router"]
