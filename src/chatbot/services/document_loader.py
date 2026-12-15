"""Loading of supported file types into LangChain documents."""

from collections.abc import Callable, Iterator
from pathlib import Path

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

from chatbot.core.exceptions import UnsupportedFileTypeError


def _text_loader(path: str) -> BaseLoader:
    return TextLoader(path, encoding="utf-8")


_LOADERS: dict[str, Callable[[str], BaseLoader]] = {
    ".pdf": PyPDFLoader,
    ".docx": Docx2txtLoader,
    ".txt": _text_loader,
    ".md": _text_loader,
}

SUPPORTED_EXTENSIONS = frozenset(_LOADERS)


class DocumentLoader:
    @staticmethod
    def is_supported(file_path: Path) -> bool:
        return file_path.suffix.lower() in SUPPORTED_EXTENSIONS

    def discover(self, folder: Path) -> Iterator[Path]:
        """Yield every supported file below ``folder``, in a stable order."""
        for path in sorted(folder.rglob("*")):
            if path.is_file() and self.is_supported(path):
                yield path

    def load_file(self, file_path: Path) -> list[Document]:
        extension = file_path.suffix.lower()
        factory = _LOADERS.get(extension)
        if factory is None:
            raise UnsupportedFileTypeError(f"Unsupported file extension: {extension or '(none)'}")

        documents = factory(str(file_path)).load()
        for document in documents:
            document.metadata["source"] = str(file_path)
            document.metadata["file_name"] = file_path.name
        return documents
