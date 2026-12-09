from pathlib import Path

from langchain_core.documents import Document
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
)


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
}


class DocumentLoader:

    def load_file(self, file_path: Path) -> list[Document]:

        extension = file_path.suffix.lower()

        if extension == ".pdf":
            loader = PyPDFLoader(str(file_path))

        elif extension == ".docx":
            loader = Docx2txtLoader(str(file_path))

        elif extension in {".txt", ".md"}:
            loader = TextLoader(
                str(file_path),
                encoding="utf-8",
            )

        else:
            raise ValueError(
                f"Unsupported file extension: {extension}"
            )

        documents = loader.load()

        for document in documents:
            document.metadata["source"] = str(file_path)
            document.metadata["file_name"] = file_path.name

        return documents

    def load_folder(self, folder_path: Path) -> list[Document]:

        documents = []

        for file_path in folder_path.rglob("*"):

            if not file_path.is_file():
                continue

            if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue

            documents.extend(self.load_file(file_path))

        return documents