from __future__ import annotations

from fastapi import APIRouter, File, Form, Header, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import DatabaseServiceDep
from app.schemas.database import (
    CompleteDatabaseFileUploadRequest,
    CreateDatabaseRequest,
    DatabaseDetailsResponse,
    DatabaseListResponse,
    DatabaseResponse,
    DeleteDatabaseRequest,
    DeleteDatabaseResponse,
    StartDatabaseFileUploadRequest,
    StartDatabaseFileUploadResponse,
    UpdateDatabaseRequest,
    UploadDatabaseFileResponse,
)
from app.utils.files import attachment_disposition

router = APIRouter(tags=["databases"])


@router.get("/databases", response_model=DatabaseListResponse)
def list_databases(service: DatabaseServiceDep) -> DatabaseListResponse:
    return service.list_databases()


@router.post(
    "/databases",
    status_code=status.HTTP_201_CREATED,
    response_model=DatabaseResponse,
)
def create_database(
    payload: CreateDatabaseRequest,
    service: DatabaseServiceDep,
) -> DatabaseResponse:
    return service.create_database(payload)


@router.get("/databases/{database_id}", response_model=DatabaseDetailsResponse)
def get_database(
    database_id: str,
    service: DatabaseServiceDep,
) -> DatabaseDetailsResponse:
    return service.get_database_details(database_id)


@router.patch("/databases/{database_id}", response_model=DatabaseResponse)
def update_database(
    database_id: str,
    payload: UpdateDatabaseRequest,
    service: DatabaseServiceDep,
) -> DatabaseResponse:
    return service.rename_database(database_id, payload)


@router.delete("/databases/{database_id}", response_model=DeleteDatabaseResponse)
def delete_database(
    database_id: str,
    payload: DeleteDatabaseRequest,
    service: DatabaseServiceDep,
) -> DeleteDatabaseResponse:
    return service.delete_database(database_id, payload)


@router.get("/databases/{database_id}/files/{relative_path:path}")
def download_database_file(
    database_id: str,
    relative_path: str,
    service: DatabaseServiceDep,
    download: bool = Query(default=False),
    range_header: str | None = Header(default=None, alias="Range"),
) -> StreamingResponse:
    stream = service.get_download_stream(
        database_id,
        relative_path,
        range_header,
    )

    def iterate_object():
        try:
            while chunk := stream.body.read(1024 * 1024):
                yield chunk
        finally:
            stream.body.close()

    headers: dict[str, str] = {"Accept-Ranges": "bytes"}
    if stream.content_length is not None:
        headers["Content-Length"] = str(stream.content_length)
    if stream.content_range:
        headers["Content-Range"] = stream.content_range
    if stream.etag:
        headers["ETag"] = stream.etag
    if download:
        headers["Content-Disposition"] = attachment_disposition(stream.filename)

    response_status = (
        status.HTTP_206_PARTIAL_CONTENT
        if stream.content_range
        else status.HTTP_200_OK
    )

    return StreamingResponse(
        iterate_object(),
        media_type=stream.content_type,
        headers=headers,
        status_code=response_status,
    )


@router.post(
    "/databases/{database_id}/files",
    response_model=UploadDatabaseFileResponse,
)
def upload_database_file(
    database_id: str,
    service: DatabaseServiceDep,
    relative_path: str = Form(...),
    file: UploadFile = File(...),
) -> UploadDatabaseFileResponse:
    try:
        return service.upload_file(
            database_id,
            relative_path,
            file.file,
            file.content_type,
        )
    finally:
        file.file.close()


@router.post(
    "/databases/{database_id}/file-uploads",
    response_model=StartDatabaseFileUploadResponse,
)
def start_file_upload(
    database_id: str,
    payload: StartDatabaseFileUploadRequest,
    service: DatabaseServiceDep,
) -> StartDatabaseFileUploadResponse:
    return service.start_file_upload(database_id, payload)


@router.post(
    "/databases/{database_id}/file-uploads/{upload_token}/complete",
    response_model=UploadDatabaseFileResponse,
)
def complete_file_upload(
    database_id: str,
    upload_token: str,
    payload: CompleteDatabaseFileUploadRequest,
    service: DatabaseServiceDep,
) -> UploadDatabaseFileResponse:
    return service.complete_file_upload(database_id, upload_token, payload)


@router.delete(
    "/databases/{database_id}/file-uploads/{upload_token}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def abort_file_upload(
    database_id: str,
    upload_token: str,
    service: DatabaseServiceDep,
) -> Response:
    service.abort_file_upload(database_id, upload_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/databases/{database_id}/complete",
    response_model=DatabaseResponse,
)
def complete_database(
    database_id: str,
    service: DatabaseServiceDep,
) -> DatabaseResponse:
    return service.complete_database(database_id)


@router.post(
    "/databases/{database_id}/fail",
    response_model=DatabaseResponse,
)
def fail_database(
    database_id: str,
    service: DatabaseServiceDep,
    reason: str | None = Query(default=None, max_length=500),
) -> DatabaseResponse:
    return service.fail_database(database_id, reason)
