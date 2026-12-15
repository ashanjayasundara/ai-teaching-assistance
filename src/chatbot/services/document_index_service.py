"""Indexing of documents into the Qdrant vector store."""

import hashlib
import logging
import uuid
from pathlib import Path

from langchain_core.embeddings import Embeddings
from langchain_qdrant import QdrantVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    VectorParams,
)

from chatbot.schemas.document import IndexedDocument, SyncResult
from chatbot.services.document_loader import DocumentLoader

logger = logging.getLogger(__name__)

_SCROLL_PAGE_SIZE = 256


class DocumentIndexService:
    def __init__(
        self,
        *,
        client: QdrantClient,
        embeddings: Embeddings,
        collection_name: str,
        chunk_size: int,
        chunk_overlap: int,
        loader: DocumentLoader | None = None,
    ) -> None:
        self._client = client
        self._embeddings = embeddings
        self._collection_name = collection_name
        self._loader = loader or DocumentLoader()
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        self._ensure_collection()
        self.vector_store = QdrantVectorStore(
            client=client,
            collection_name=collection_name,
            embedding=embeddings,
        )

    # ------------------------------------------------------------------ setup
    def _ensure_collection(self) -> None:
        if self._client.collection_exists(self._collection_name):
            return

        dimensions = len(self._embeddings.embed_query("Initialize embedding dimensions"))
        self._client.create_collection(
            collection_name=self._collection_name,
            vectors_config=VectorParams(size=dimensions, distance=Distance.COSINE),
        )
        logger.info("Created Qdrant collection %r (%d dims)", self._collection_name, dimensions)

    # ---------------------------------------------------------------- queries
    @staticmethod
    def _source_filter(source: str) -> Filter:
        return Filter(must=[FieldCondition(key="metadata.source", match=MatchValue(value=source))])

    def _stored_hash(self, source: str) -> str | None:
        points, _ = self._client.scroll(
            collection_name=self._collection_name,
            scroll_filter=self._source_filter(source),
            limit=1,
            with_payload=True,
            with_vectors=False,
        )
        if not points:
            return None
        return (points[0].payload or {}).get("metadata", {}).get("file_hash")

    def _indexed_sources(self) -> set[str]:
        sources: set[str] = set()
        offset = None
        while True:
            points, offset = self._client.scroll(
                collection_name=self._collection_name,
                offset=offset,
                limit=_SCROLL_PAGE_SIZE,
                with_payload=True,
                with_vectors=False,
            )
            for point in points:
                source = (point.payload or {}).get("metadata", {}).get("source")
                if source:
                    sources.add(source)
            if offset is None:
                return sources

    # --------------------------------------------------------------- commands
    def delete_document(self, source: str) -> None:
        self._client.delete(
            collection_name=self._collection_name,
            points_selector=self._source_filter(source),
            wait=True,
        )

    def index_file(
        self,
        file_path: Path,
        source: str,
        *,
        replace: bool = False,
        skip_unchanged: bool = False,
    ) -> IndexedDocument:
        """Chunk and index a file.

        ``replace`` removes existing chunks for ``source`` first (so a shorter
        file leaves no stale chunks). ``skip_unchanged`` is a no-op when the
        stored content hash matches the file on disk.
        """
        file_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()

        if skip_unchanged and self._stored_hash(source) == file_hash:
            return IndexedDocument(source=source, chunks=0, file_hash=file_hash, status="unchanged")

        documents = self._loader.load_file(file_path)
        for document in documents:
            document.metadata["source"] = source
            document.metadata["file_hash"] = file_hash

        chunks = self._splitter.split_documents(documents)
        ids = []
        for index, chunk in enumerate(chunks):
            chunk.metadata["chunk_index"] = index
            ids.append(str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source}:{index}")))

        if replace:
            self.delete_document(source)

        if chunks:
            self.vector_store.add_documents(documents=chunks, ids=ids)

        logger.info("Indexed %s (%d chunks)", source, len(chunks))
        return IndexedDocument(source=source, chunks=len(chunks), file_hash=file_hash)

    def ingest_folder(self, folder: Path) -> list[IndexedDocument]:
        return [
            self.index_file(path, str(path.resolve()), replace=True)
            for path in self._loader.discover(folder)
        ]

    def sync_folder(self, folder: Path) -> SyncResult:
        """Make the index match ``folder``: add/update changed files, drop removed ones."""
        folder = folder.resolve()
        current = {str(path.resolve()): path for path in self._loader.discover(folder)}

        folder_prefix = str(folder) + str(Path("/"))
        stale = {
            source
            for source in self._indexed_sources()
            if source.startswith(folder_prefix) and source not in current
        }

        results = [
            self.index_file(path, source, replace=True, skip_unchanged=True)
            for source, path in current.items()
        ]

        for source in stale:
            self.delete_document(source)

        return SyncResult(
            indexed=sum(1 for r in results if r.status == "indexed"),
            unchanged=sum(1 for r in results if r.status == "unchanged"),
            deleted=len(stale),
            results=results,
        )
