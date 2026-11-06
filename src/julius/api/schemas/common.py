"""Common presentation DTO schemas and response structures."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured error payload for consistent JSON error responses."""

    code: str = Field(..., description="Machine-readable error classification code")
    message: str = Field(..., description="Human-readable error description")
    details: Any = Field(
        default=None, description="Optional contextual diagnostics or validation errors"
    )


class ErrorResponse(BaseModel):
    """Top-level error response envelope."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """System health check status response."""

    status: str = Field(
        default="ok", description="Overall service status (ok, degraded, unhealthy)"
    )
    app_name: str = Field(..., description="Application name")
    version: str = Field(..., description="Application semantic version")
    environment: str = Field(..., description="Runtime environment")
    timestamp: datetime = Field(..., description="Current UTC server timestamp")
    database: str = Field(..., description="Database connection health status")


class QueueHealthResponse(BaseModel):
    """Redis task broker and worker pool health response."""

    status: str = Field(default="ok", description="Queue status")
    stream_key: str = Field(..., description="Primary Redis Stream key")
    group_name: str = Field(..., description="Consumer group name")
    queued_tasks: int = Field(..., description="Total unconsumed tasks in stream")
    pending_tasks: int = Field(..., description="Unacknowledged in-flight tasks")
    dead_letter_count: int = Field(..., description="Count of permanently failed tasks in DLQ")
    active_workers: int = Field(
        ..., description="Currently active worker nodes reporting heartbeat"
    )
