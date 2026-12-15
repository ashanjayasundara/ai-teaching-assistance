from pathlib import Path

import pytest

from chatbot.core.exceptions import DocumentNotFoundError, InvalidDocumentPathError
from chatbot.services.document_paths import DocumentPathResolver


@pytest.fixture
def resolver(tmp_path: Path) -> DocumentPathResolver:
    (tmp_path / "folder").mkdir()
    (tmp_path / "folder" / "a.md").write_text("hello")
    return DocumentPathResolver(tmp_path)


def test_resolves_file_and_folder(resolver: DocumentPathResolver) -> None:
    assert resolver.resolve_file("folder/a.md").name == "a.md"
    assert resolver.resolve_folder("folder").name == "folder"
    assert resolver.resolve_folder(".").is_dir()


def test_rejects_path_traversal(resolver: DocumentPathResolver) -> None:
    with pytest.raises(InvalidDocumentPathError):
        resolver.resolve("../outside.txt")


def test_missing_path(resolver: DocumentPathResolver) -> None:
    with pytest.raises(DocumentNotFoundError):
        resolver.resolve("nope.md")


def test_type_mismatch(resolver: DocumentPathResolver) -> None:
    with pytest.raises(InvalidDocumentPathError):
        resolver.resolve_file("folder")
    with pytest.raises(InvalidDocumentPathError):
        resolver.resolve_folder("folder/a.md")
