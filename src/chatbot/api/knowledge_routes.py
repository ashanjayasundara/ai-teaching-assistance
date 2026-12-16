"""Knowledge-base management endpoints (ingest, update, delete, sync).

The services are synchronous (Qdrant client, file I/O), so these are plain
``def`` endpoints that FastAPI runs in its threadpool.
"""

from fastapi import APIRouter, Depends

from chatbot.api.dependencies import IndexServiceDep, PathResolverDep, get_admin_user
from chatbot.schemas.document import (
    DocumentDeleteRequest,
    DocumentDeleteResponse,
    DocumentUpdateRequest,
    FileIngestRequest,
    FileIngestResponse,
    FolderIngestRequest,
    FolderIngestResponse,
    SyncResponse,
)

# Managing the shared knowledge base is restricted to administrators.
router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge Base"],
    dependencies=[Depends(get_admin_user)],
)


@router.post("/ingest-folder", response_model=FolderIngestResponse)
def ingest_folder(
    request: FolderIngestRequest,
    index_service: IndexServiceDep,
    resolver: PathResolverDep,
) -> FolderIngestResponse:
    folder = resolver.resolve_folder(request.folder)
    results = index_service.ingest_folder(folder)
    return FolderIngestResponse(documents=len(results), results=results)


@router.post("/ingest-file", response_model=FileIngestResponse)
def ingest_file(
    request: FileIngestRequest,
    index_service: IndexServiceDep,
    resolver: PathResolverDep,
) -> FileIngestResponse:
    file_path = resolver.resolve_file(request.file_path)
    result = index_service.index_file(file_path, str(file_path), replace=False)
    return FileIngestResponse(status="completed", result=result)


@router.put("/documents", response_model=FileIngestResponse)
def update_document(
    request: DocumentUpdateRequest,
    index_service: IndexServiceDep,
    resolver: PathResolverDep,
) -> FileIngestResponse:
    file_path = resolver.resolve_file(request.file_path)
    result = index_service.index_file(file_path, str(file_path), replace=True)
    return FileIngestResponse(status="updated", result=result)


@router.delete("/documents", response_model=DocumentDeleteResponse)
def delete_document(
    request: DocumentDeleteRequest,
    index_service: IndexServiceDep,
    resolver: PathResolverDep,
) -> DocumentDeleteResponse:
    file_path = resolver.resolve_file(request.file_path)
    index_service.delete_document(str(file_path))
    return DocumentDeleteResponse(source=str(file_path))


@router.post("/sync-folder", response_model=SyncResponse)
def sync_folder(
    request: FolderIngestRequest,
    index_service: IndexServiceDep,
    resolver: PathResolverDep,
) -> SyncResponse:
    folder = resolver.resolve_folder(request.folder)
    return SyncResponse(result=index_service.sync_folder(folder))
