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
