"""Domain interfaces package for Julius Ports & Adapters architecture."""

from julius.domain.interfaces.analyzer import ISemanticAnalyzer
from julius.domain.interfaces.billing_repository import IBillingRepository
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.renderer import IRenderEngine
from julius.domain.interfaces.repository import IJobRepository, IUserRepository
from julius.domain.interfaces.storage import IStorageService
from julius.domain.interfaces.transcriber import ITranscriptionService

__all__ = [
    "IBillingRepository",
    "IJobRepository",
    "IRenderEngine",
    "ISemanticAnalyzer",
    "IStorageService",
    "ITaskQueue",
    "ITranscriptionService",
    "IUserRepository",
]
