from pathlib import Path

from fastapi import APIRouter, HTTPException

from chatbot.core.config import settings

from chatbot.core.dependencies import get_document_index_service
from chatbot.schemas.document import (
    FolderIngestRequest,
    FileIngestRequest,
    DocumentDeleteRequest,
    DocumentUpdateRequest,
)

# from chatbot.services.document_index_service import (
#     DocumentIndexService,
# )


router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge Base"],
)

index_service = get_document_index_service()

DOCUMENTS_ROOT = Path(
    settings.DOCUMENTS_ROOT
).resolve()


def resolve_path(path: str) -> Path:

    resolved = (DOCUMENTS_ROOT / path).resolve()

    if not resolved.is_relative_to(DOCUMENTS_ROOT):
        raise HTTPException(
            status_code=400,
            detail="Invalid document path",
        )

    if not resolved.exists():
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return resolved


@router.post("/ingest-folder")
def ingest_folder(request: FolderIngestRequest):

    folder = resolve_path(request.folder)

    if not folder.is_dir():
        raise HTTPException(
            status_code=400,
            detail="Path must be a directory",
        )

    results = index_service.ingest_folder(folder)

    return {
        "status": "completed",
        "documents": len(results),
        "results": results,
    }


@router.post("/ingest-file")
def ingest_file(request: FileIngestRequest):

    file_path = resolve_path(request.file_path)

    result = index_service.index_file(
        file_path=file_path,
        source=str(file_path),
        replace=False,
    )

    return {
        "status": "completed",
        "result": result,
    }


@router.put("/documents")
def update_document(request: DocumentUpdateRequest):

    file_path = resolve_path(request.file_path)

    result = index_service.index_file(
        file_path=file_path,
        source=str(file_path),
        replace=True,
    )

    return {
        "status": "updated",
        "result": result,
    }


@router.delete("/documents")
def delete_document(request: DocumentDeleteRequest):

    file_path = resolve_path(request.file_path)

    index_service.delete_document(
        source=str(file_path),
    )

    return {
        "status": "deleted",
        "source": str(file_path),
    }

@router.post("/sync-folder")
def sync_folder(request: FolderIngestRequest):

    folder = resolve_path(request.folder)

    if not folder.is_dir():
        raise HTTPException(
            status_code=400,
            detail="Path must be a directory",
        )

    result = index_service.sync_folder(folder)

    return {
        "status": "synchronized",
        "result": result,
    }