from __future__ import annotations

from fastapi import APIRouter, File, Form, Header, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import ModelServiceDep
from app.schemas.model import (
    CompleteFileUploadRequest,
    CreateModelRequest,
    DeleteModelRequest,
    DeleteModelResponse,
    ModelDetailsResponse,
    ModelListResponse,
    ModelResponse,
    StartFileUploadRequest,
    StartFileUploadResponse,
    UpdateModelRequest,
    UploadModelFileResponse,
)
from app.utils.files import attachment_disposition

router = APIRouter(tags=["models"])


@router.get("/models", response_model=ModelListResponse)
def list_models(service: ModelServiceDep) -> ModelListResponse:
    return service.list_models()


@router.post(
    "/models",
    status_code=status.HTTP_201_CREATED,
    response_model=ModelResponse,
)
def create_model(
    payload: CreateModelRequest,
    service: ModelServiceDep,
) -> ModelResponse:
    return service.create_model(payload)


@router.get("/models/{model_id}", response_model=ModelDetailsResponse)
def get_model(
    model_id: str,
    service: ModelServiceDep,
) -> ModelDetailsResponse:
    return service.get_model_details(model_id)


@router.patch("/models/{model_id}", response_model=ModelResponse)
def update_model(
    model_id: str,
    payload: UpdateModelRequest,
    service: ModelServiceDep,
) -> ModelResponse:
    return service.rename_model(model_id, payload)


@router.delete("/models/{model_id}", response_model=DeleteModelResponse)
def delete_model(
    model_id: str,
    payload: DeleteModelRequest,
    service: ModelServiceDep,
) -> DeleteModelResponse:
    return service.delete_model(model_id, payload)


@router.get("/models/{model_id}/files/{relative_path:path}")
def download_model_file(
    model_id: str,
    relative_path: str,
    service: ModelServiceDep,
    download: bool = Query(default=False),
    range_header: str | None = Header(default=None, alias="Range"),
) -> StreamingResponse:
    stream = service.get_download_stream(
        model_id,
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
    "/models/{model_id}/files",
    response_model=UploadModelFileResponse,
)
def upload_model_file(
    model_id: str,
    service: ModelServiceDep,
    relative_path: str = Form(...),
    file: UploadFile = File(...),
) -> UploadModelFileResponse:
    try:
        return service.upload_file(
            model_id,
            relative_path,
            file.file,
            file.content_type,
        )
    finally:
        file.file.close()


@router.post(
    "/models/{model_id}/file-uploads",
    response_model=StartFileUploadResponse,
)
def start_file_upload(
    model_id: str,
    payload: StartFileUploadRequest,
    service: ModelServiceDep,
) -> StartFileUploadResponse:
    return service.start_file_upload(model_id, payload)


@router.post(
    "/models/{model_id}/file-uploads/{upload_token}/complete",
    response_model=UploadModelFileResponse,
)
def complete_file_upload(
    model_id: str,
    upload_token: str,
    payload: CompleteFileUploadRequest,
    service: ModelServiceDep,
) -> UploadModelFileResponse:
    return service.complete_file_upload(model_id, upload_token, payload)


@router.delete(
    "/models/{model_id}/file-uploads/{upload_token}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def abort_file_upload(
    model_id: str,
    upload_token: str,
    service: ModelServiceDep,
) -> Response:
    service.abort_file_upload(model_id, upload_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/models/{model_id}/complete",
    response_model=ModelResponse,
)
def complete_model(
    model_id: str,
    service: ModelServiceDep,
) -> ModelResponse:
    return service.complete_model(model_id)


@router.post(
    "/models/{model_id}/fail",
    response_model=ModelResponse,
)
def fail_model(
    model_id: str,
    service: ModelServiceDep,
    reason: str | None = Query(default=None, max_length=500),
) -> ModelResponse:
    return service.fail_model(model_id, reason)
