from __future__ import annotations

from app.repositories.model_repository import DatabaseRepository
from app.schemas.database import (
    CreateDatabaseRequest,
    DatabaseDetailsResponse,
    DatabaseFileResponse,
    DatabaseListResponse,
    DatabaseResponse,
    DeleteDatabaseRequest,
    DeleteDatabaseResponse,
    StartDatabaseFileUploadRequest,
    StartDatabaseFileUploadResponse,
    UpdateDatabaseRequest,
    UploadDatabaseFileResponse,
)
from app.services.model_service import ModelService
from app.storage.object_storage import ObjectStorage


class DatabaseService(ModelService):
    RESOURCE_LABEL = "数据库"
    FILE_LABEL = "数据库文件"
    RESPONSE_MODEL = DatabaseResponse
    LIST_RESPONSE_MODEL = DatabaseListResponse
    DETAILS_RESPONSE_MODEL = DatabaseDetailsResponse
    FILE_RESPONSE_MODEL = DatabaseFileResponse

    def __init__(
        self,
        repository: DatabaseRepository,
        storage: ObjectStorage,
    ) -> None:
        super().__init__(repository, storage)

    def _list_repository_resources(self) -> list[dict]:
        return self._repository.list_databases()

    def _get_repository_resource(self, resource_id: str) -> dict | None:
        return self._repository.get_database(resource_id)

    def _get_repository_resource_by_name_key(
        self,
        name_key: str,
    ) -> dict | None:
        return self._repository.get_database_by_name_key(name_key)

    def _create_repository_resource(
        self,
        name: str,
        source_folder: str,
        bucket: str,
    ) -> dict:
        return self._repository.create_database(name, source_folder, bucket)

    def _rename_repository_resource(
        self,
        resource_id: str,
        name: str,
    ) -> dict | None:
        return self._repository.rename_database(resource_id, name)

    def _list_repository_files(
        self,
        resource_id: str,
    ) -> list[dict] | None:
        return self._repository.get_database_files(resource_id)

    def _get_repository_file(
        self,
        resource_id: str,
        relative_path: str,
    ) -> dict | None:
        return self._repository.get_database_file(resource_id, relative_path)

    def _delete_repository_resource(self, resource_id: str) -> bool:
        return self._repository.delete_database(resource_id)

    def _complete_repository_resource(
        self,
        resource_id: str,
    ) -> tuple[dict | None, bool]:
        return self._repository.complete_database(resource_id)

    def _fail_repository_resource(
        self,
        resource_id: str,
        error: str,
    ) -> dict | None:
        return self._repository.fail_database(resource_id, error)

    def _index_model_tags(
        self,
        model: dict,
        files: list[dict] | None = None,
    ) -> dict:
        return model

    def _resource_response(self, resource: dict) -> DatabaseResponse:
        return DatabaseResponse.model_validate(resource)

    def _list_response(self, resources: list[dict]) -> DatabaseListResponse:
        items = [self._resource_response(resource) for resource in resources]
        return DatabaseListResponse(
            items=items,
            total=len(items),
            total_bytes=sum(item.size_bytes for item in items),
        )

    def _details_response(
        self,
        resource: dict,
        files: list[dict] | None,
    ) -> DatabaseDetailsResponse:
        return DatabaseDetailsResponse(
            **resource,
            files=[
                DatabaseFileResponse.model_validate(file_record)
                for file_record in (files or [])
            ],
        )

    def _upload_response(
        self,
        *,
        resource_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        etag: str | None,
        resource: dict | None,
    ) -> UploadDatabaseFileResponse:
        return UploadDatabaseFileResponse(
            database_id=resource_id,
            relative_path=relative_path,
            object_key=object_key,
            size_bytes=size_bytes,
            etag=etag,
            database=self._resource_response(resource) if resource else None,
        )

    def _delete_response(
        self,
        *,
        resource_id: str,
        name: str,
        deleted_objects: int,
    ) -> DeleteDatabaseResponse:
        return DeleteDatabaseResponse(
            id=resource_id,
            name=name,
            deleted_objects=deleted_objects,
        )

    def list_databases(self) -> DatabaseListResponse:
        return self.list_models()

    def create_database(
        self,
        payload: CreateDatabaseRequest,
    ) -> DatabaseResponse:
        return self.create_model(payload)

    def rename_database(
        self,
        database_id: str,
        payload: UpdateDatabaseRequest,
    ) -> DatabaseResponse:
        return self.rename_model(database_id, payload)

    def get_database_details(self, database_id: str) -> DatabaseDetailsResponse:
        return self.get_model_details(database_id)

    def start_file_upload(
        self,
        database_id: str,
        payload: StartDatabaseFileUploadRequest,
    ) -> StartDatabaseFileUploadResponse:
        response = super().start_file_upload(database_id, payload)
        return StartDatabaseFileUploadResponse.model_validate(response.model_dump())

    def delete_database(
        self,
        database_id: str,
        payload: DeleteDatabaseRequest,
    ) -> DeleteDatabaseResponse:
        return self.delete_model(database_id, payload)

    def complete_database(self, database_id: str) -> DatabaseResponse:
        return self.complete_model(database_id)

    def fail_database(
        self,
        database_id: str,
        reason: str | None = None,
    ) -> DatabaseResponse:
        return self.fail_model(database_id, reason)
