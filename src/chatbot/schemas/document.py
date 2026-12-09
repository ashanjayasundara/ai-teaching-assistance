from pydantic import BaseModel


class FolderIngestRequest(BaseModel):
    folder: str = "."


class FileIngestRequest(BaseModel):
    file_path: str


class DocumentDeleteRequest(BaseModel):
    file_path: str


class DocumentUpdateRequest(BaseModel):
    file_path: str