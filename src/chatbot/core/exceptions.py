"""Domain exceptions. The API layer maps these to HTTP responses."""


class ChatbotError(Exception):
    """Base class for all expected, application-level errors."""


class ConfigurationError(ChatbotError):
    """A required setting is missing or invalid."""


class FeatureUnavailableError(ChatbotError):
    """A feature is not configured / enabled in this deployment."""


class InvalidDocumentPathError(ChatbotError):
    """The requested path is outside the documents root or of the wrong type."""


class DocumentNotFoundError(ChatbotError):
    """The requested document or folder does not exist."""


class UnsupportedFileTypeError(ChatbotError):
    """The file extension is not supported by the document loader."""


class UnsafeSQLError(ChatbotError):
    """The generated SQL is not a single, read-only statement."""


class AuthenticationError(ChatbotError):
    """Missing, invalid or expired credentials."""


class PermissionDeniedError(ChatbotError):
    """The authenticated user may not perform this action."""


class ConflictError(ChatbotError):
    """The request conflicts with existing data (e.g. duplicate username)."""


class ResourceNotFoundError(ChatbotError):
    """A requested record does not exist (or is not visible to the user)."""


class QuotaExceededError(ChatbotError):
    """The user has used up their daily or monthly token allowance."""
