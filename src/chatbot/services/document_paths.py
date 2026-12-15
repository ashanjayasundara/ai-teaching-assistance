"""Safe resolution of user-supplied paths against the documents root."""

from pathlib import Path

from chatbot.core.exceptions import DocumentNotFoundError, InvalidDocumentPathError


class DocumentPathResolver:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def resolve(self, relative_path: str) -> Path:
        """Resolve an existing path under the root, rejecting traversal attempts."""
        resolved = (self._root / relative_path).resolve()

        if not resolved.is_relative_to(self._root):
            raise InvalidDocumentPathError("Invalid document path")
        if not resolved.exists():
            raise DocumentNotFoundError("Document not found")
        return resolved

    def resolve_file(self, relative_path: str) -> Path:
        resolved = self.resolve(relative_path)
        if not resolved.is_file():
            raise InvalidDocumentPathError("Path must be a file")
        return resolved

    def resolve_folder(self, relative_path: str) -> Path:
        resolved = self.resolve(relative_path)
        if not resolved.is_dir():
            raise InvalidDocumentPathError("Path must be a directory")
        return resolved
