from typing import Literal

from pydantic import BaseModel, Field


class FolderIngestRequest(BaseModel):
    folder: str = Field(default=".", description="Folder relative to the documents root")


class FileIngestRequest(BaseModel):
    file_path: str = Field(min_length=1, description="File relative to the documents root")


class DocumentDeleteRequest(BaseModel):
    file_path: str = Field(min_length=1)


class DocumentUpdateRequest(BaseModel):
    file_path: str = Field(min_length=1)


class IndexedDocument(BaseModel):
    source: str
    chunks: int
    file_hash: str
    status: Literal["indexed", "unchanged"] = "indexed"


class SyncResult(BaseModel):
    indexed: int
    unchanged: int
    deleted: int
    results: list[IndexedDocument]


class FolderIngestResponse(BaseModel):
    status: str = "completed"
    documents: int
    results: list[IndexedDocument]


class FileIngestResponse(BaseModel):
    status: str
    result: IndexedDocument


class DocumentDeleteResponse(BaseModel):
    status: str = "deleted"
    source: str


class SyncResponse(BaseModel):
    status: str = "synchronized"
    result: SyncResult
