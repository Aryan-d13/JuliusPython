"""Typed Exceptions for LLM Semantic Intelligence and Analysis."""


class SemanticAnalysisError(Exception):
    """Base exception for all semantic analysis and LLM operations."""


class MissingApiKeyError(SemanticAnalysisError):
    """Raised when an LLM provider is invoked without a configured API key."""


class RateLimitError(SemanticAnalysisError):
    """Raised when an LLM provider enforces rate limits or quota exhaustion."""


class InvalidLlmResponseError(SemanticAnalysisError):
    """Raised when the LLM produces unparseable or schema-violating output."""


class EmptyTranscriptError(SemanticAnalysisError):
    """Raised when analysis is requested on a transcript containing no speech segments."""
