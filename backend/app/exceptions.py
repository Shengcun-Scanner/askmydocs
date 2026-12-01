"""Typed application errors and HTTP mappings."""


class AppError(Exception):
    """Base error carrying a safe client message and HTTP status."""

    status_code = 400
    code = "application_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AuthenticationError(AppError):
    """Missing, invalid, or expired authentication credentials."""

    status_code = 401
    code = "authentication_error"


class DuplicateEmailError(AppError):
    """Registration attempted with an already-registered email."""

    status_code = 409
    code = "email_exists"


class NotFoundError(AppError):
    """Requested owned resource does not exist."""

    status_code = 404
    code = "not_found"


class UnsupportedDocumentError(AppError):
    """Uploaded document type is not supported."""

    status_code = 415
    code = "unsupported_document"


class DocumentProcessingError(AppError):
    """Document extraction or indexing failed."""

    status_code = 422
    code = "document_processing_error"


class LLMProviderError(AppError):
    """Configured language-model provider request failed."""

    status_code = 502
    code = "llm_provider_error"


class RateLimitError(AppError):
    """The requester exceeded the configured request allowance."""

    status_code = 429
    code = "rate_limit_exceeded"
