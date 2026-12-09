import hashlib
import uuid

from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)

from langchain_qdrant import QdrantVectorStore

from chatbot.core.config import settings
from chatbot.providers.embedding_factory import create_embeddings
from chatbot.services.document_loader import DocumentLoader


class DocumentIndexService:

    def __init__(self):

        self.embeddings = create_embeddings()

        self.client = QdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY or None,
        )

        self.collection_name = settings.QDRANT_COLLECTION

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
        )

        self.loader = DocumentLoader()

        self.vector_store = self._initialize_vector_store()

    def _initialize_vector_store(self):

        if not self.client.collection_exists(
            self.collection_name
        ):

            sample_vector = self.embeddings.embed_query(
                "Initialize embedding dimensions"
            )

            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=len(sample_vector),
                    distance=Distance.COSINE,
                ),
            )

        return QdrantVectorStore(
            client=self.client,
            collection_name=self.collection_name,
            embedding=self.embeddings,
        )

    def _document_hash(self, file_path: Path) -> str:

        return hashlib.sha256(
            file_path.read_bytes()
        ).hexdigest()

    def _document_filter(self, source: str):

        return Filter(
            must=[
                FieldCondition(
                    key="metadata.source",
                    match=MatchValue(value=source),
                )
            ]
        )

    def delete_document(self, source: str):

        self.client.delete(
            collection_name=self.collection_name,
            points_selector=self._document_filter(source),
            wait=True,
        )

    def index_file(
        self,
        file_path: Path,
        source: str,
        replace: bool = False,
    ):

        documents = self.loader.load_file(file_path)

        for document in documents:

            document.metadata["source"] = source

            document.metadata["file_hash"] = (
                self._document_hash(file_path)
            )

        chunks = self.splitter.split_documents(documents)

        if replace:
            self.delete_document(source)

        ids = []

        for index, chunk in enumerate(chunks):

            chunk.metadata["chunk_index"] = index

            chunk_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"{source}:{index}",
                )
            )

            ids.append(chunk_id)

        self.vector_store.add_documents(
            documents=chunks,
            ids=ids,
        )

        return {
            "source": source,
            "chunks": len(chunks),
            "file_hash": self._document_hash(file_path),
        }

    def ingest_folder(self, folder_path: Path):

        results = []

        for file_path in folder_path.rglob("*"):

            if not file_path.is_file():
                continue

            if file_path.suffix.lower() not in {
                ".pdf",
                ".docx",
                ".txt",
                ".md",
            }:
                continue

            source = str(file_path.resolve())

            results.append(
                self.index_file(
                    file_path=file_path,
                    source=source,
                    replace=True,
                )
            )

        return results

    def sync_folder(self, folder_path: Path):

        folder_path = folder_path.resolve()

        current_files = {
            str(file.resolve())
            for file in folder_path.rglob("*")
            if file.is_file()
            and file.suffix.lower() in {".pdf", ".docx", ".txt", ".md"}
        }

        existing_sources = set()

        offset = None

        while True:

            points, offset = self.client.scroll(
                collection_name=self.collection_name,
                offset=offset,
                limit=256,
                with_payload=True,
                with_vectors=False,
            )

            for point in points:

                source = (
                    point.payload.get("metadata", {}).get("source")
                )

                if source:
                    existing_sources.add(source)

            if offset is None:
                break

        folder_prefix = str(folder_path) + str(Path("/"))

        existing_folder_sources = {
            source
            for source in existing_sources
            if source.startswith(folder_prefix)
        }

        deleted = existing_folder_sources - current_files

        added_or_updated = []

        for file_path in current_files:

            file = Path(file_path)

            result = self.index_file(
                file_path=file,
                source=file_path,
                replace=True,
            )

            added_or_updated.append(result)

        for source in deleted:

            self.delete_document(source)

        return {
            "indexed": len(added_or_updated),
            "deleted": len(deleted),
            "results": added_or_updated,
        }