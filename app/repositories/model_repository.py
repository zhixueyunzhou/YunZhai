from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.collection import Collection

from app.core.config import Settings
from app.utils.model_identity import repo_id_key
from app.utils.model_tags import (
    MODEL_METADATA_VERSION,
    empty_model_facets,
    merge_model_tags,
    model_facets_to_tags,
    normalize_model_facets,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _isoformat(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat() if value else None


def serialize_model(document: dict[str, Any]) -> dict[str, Any]:
    raw_tags = document.get("tags")
    facets = normalize_model_facets(document.get("facets"))
    tags = (
        merge_model_tags(raw_tags)
        if isinstance(raw_tags, list) and raw_tags
        else model_facets_to_tags(facets)
    )
    raw_parameter_count = document.get("parameter_count")
    return {
        "id": document["_id"],
        "name": document["name"],
        "source_folder": document.get("source_folder") or document["name"],
        "bucket": document["bucket"],
        "prefix": document["prefix"],
        "status": document.get("status", "uploading"),
        "file_count": document.get("file_count", 0),
        "size_bytes": document.get("size_bytes", 0),
        "error": document.get("error"),
        "tags": tags,
        "facets": facets,
        "parameter_count": (
            int(raw_parameter_count)
            if isinstance(raw_parameter_count, (int, float))
            and raw_parameter_count > 0
            else None
        ),
        "tags_indexed": bool(document.get("tags_indexed", False)),
        "metadata_version": int(document.get("metadata_version") or 0),
        "created_at": _isoformat(document.get("created_at")),
        "updated_at": _isoformat(document.get("updated_at")),
    }


def serialize_file(document: dict[str, Any]) -> dict[str, Any]:
    return {
        "relative_path": document["relative_path"],
        "object_key": document["object_key"],
        "size_bytes": document.get("size_bytes", 0),
        "content_type": document.get("content_type"),
        "etag": document.get("etag"),
        "uploaded_at": _isoformat(document.get("uploaded_at")),
    }


class ModelRepository:
    def __init__(self, config: Settings) -> None:
        self._client = MongoClient(
            config.mongo_uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
        )
        self._database = self._client[config.mongo_db]
        self._models: Collection[dict[str, Any]] = self._database["models"]
        self._files: Collection[dict[str, Any]] = self._database["model_files"]
        self._uploads: Collection[dict[str, Any]] = self._database["upload_sessions"]

    def initialize(self) -> None:
        self._client.admin.command("ping")
        for document in self._models.find(
            {"name_key": {"$exists": False}},
            {"_id": 1, "name": 1},
        ):
            self._models.update_one(
                {"_id": document["_id"]},
                {"$set": {"name_key": repo_id_key(document["name"])}},
            )
        self._models.create_index([("created_at", DESCENDING)])
        self._models.create_index([("name_key", ASCENDING)], unique=True)
        self._files.create_index(
            [("model_id", ASCENDING), ("relative_path", ASCENDING)],
            unique=True,
        )
        self._uploads.create_index(
            [("model_id", ASCENDING), ("created_at", DESCENDING)]
        )

    def ping(self) -> None:
        self._client.admin.command("ping")

    def close(self) -> None:
        self._client.close()

    def create_model(self, name: str, source_folder: str, bucket: str) -> dict[str, Any]:
        model_id = uuid4().hex
        now = _utcnow()
        document = {
            "_id": model_id,
            "name": name,
            "name_key": repo_id_key(name),
            "source_folder": source_folder,
            "bucket": bucket,
            "prefix": f"models/{model_id}",
            "status": "uploading",
            "file_count": 0,
            "size_bytes": 0,
            "error": None,
            "tags": [],
            "facets": empty_model_facets(),
            "parameter_count": None,
            "tags_indexed": False,
            "metadata_version": 0,
            "created_at": now,
            "updated_at": now,
        }
        self._models.insert_one(document)
        return serialize_model(document)

    def get_model(self, model_id: str) -> dict[str, Any] | None:
        document = self._models.find_one({"_id": model_id})
        return serialize_model(document) if document else None

    def get_model_by_name_key(self, name_key: str) -> dict[str, Any] | None:
        document = self._models.find_one({"name_key": name_key})
        return serialize_model(document) if document else None

    def list_models(self) -> list[dict[str, Any]]:
        cursor = self._models.find({}).sort("created_at", DESCENDING)
        return [serialize_model(document) for document in cursor]

    def rename_model(self, model_id: str, name: str) -> dict[str, Any] | None:
        document = self._models.find_one_and_update(
            {"_id": model_id},
            {
                "$set": {
                    "name": name,
                    "name_key": repo_id_key(name),
                    "updated_at": _utcnow(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return serialize_model(document) if document else None

    def set_model_tags(
        self,
        model_id: str,
        tags: list[str],
    ) -> dict[str, Any] | None:
        return self.set_model_metadata(
            model_id,
            tags,
            empty_model_facets(),
            None,
        )

    def set_model_metadata(
        self,
        model_id: str,
        tags: list[str],
        facets: dict[str, list[str]],
        parameter_count: int | None,
    ) -> dict[str, Any] | None:
        normalized_facets = normalize_model_facets(facets)
        document = self._models.find_one_and_update(
            {"_id": model_id},
            {
                "$set": {
                    "tags": merge_model_tags(
                        tags,
                        model_facets_to_tags(normalized_facets),
                    ),
                    "facets": normalized_facets,
                    "parameter_count": parameter_count,
                    "tags_indexed": True,
                    "metadata_version": MODEL_METADATA_VERSION,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return serialize_model(document) if document else None

    def get_model_files(self, model_id: str) -> list[dict[str, Any]] | None:
        if not self._models.find_one({"_id": model_id}, {"_id": 1}):
            return None
        cursor = self._files.find({"model_id": model_id}).sort("relative_path", ASCENDING)
        return [serialize_file(document) for document in cursor]

    def get_model_file(self, model_id: str, relative_path: str) -> dict[str, Any] | None:
        document = self._files.find_one(
            {"model_id": model_id, "relative_path": relative_path}
        )
        return serialize_file(document) if document else None

    def record_file(
        self,
        model_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        content_type: str,
        etag: str | None,
    ) -> dict[str, Any] | None:
        now = _utcnow()
        self._files.replace_one(
            {"model_id": model_id, "relative_path": relative_path},
            {
                "model_id": model_id,
                "relative_path": relative_path,
                "object_key": object_key,
                "size_bytes": size_bytes,
                "content_type": content_type,
                "etag": etag,
                "uploaded_at": now,
            },
            upsert=True,
        )

        totals = list(
            self._files.aggregate(
                [
                    {"$match": {"model_id": model_id}},
                    {
                        "$group": {
                            "_id": None,
                            "file_count": {"$sum": 1},
                            "size_bytes": {"$sum": "$size_bytes"},
                        }
                    },
                ]
            )
        )
        summary = totals[0] if totals else {"file_count": 0, "size_bytes": 0}
        result = self._models.find_one_and_update(
            {"_id": model_id},
            {
                "$set": {
                    "file_count": summary["file_count"],
                    "size_bytes": summary["size_bytes"],
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return serialize_model(result) if result else None

    def create_upload_session(
        self,
        *,
        upload_token: str,
        model_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        content_type: str,
        mode: str,
        s3_upload_id: str | None,
        part_size: int | None,
        part_count: int,
    ) -> None:
        self._uploads.insert_one(
            {
                "_id": upload_token,
                "model_id": model_id,
                "relative_path": relative_path,
                "object_key": object_key,
                "size_bytes": size_bytes,
                "content_type": content_type,
                "mode": mode,
                "s3_upload_id": s3_upload_id,
                "part_size": part_size,
                "part_count": part_count,
                "created_at": _utcnow(),
            }
        )

    def get_upload_session(
        self,
        upload_token: str,
        model_id: str,
    ) -> dict[str, Any] | None:
        document = self._uploads.find_one(
            {"_id": upload_token, "model_id": model_id}
        )
        if not document:
            return None
        session = dict(document)
        session["upload_token"] = session.pop("_id")
        return session

    def delete_upload_session(self, upload_token: str, model_id: str) -> bool:
        result = self._uploads.delete_one(
            {"_id": upload_token, "model_id": model_id}
        )
        return result.deleted_count > 0

    def delete_model(self, model_id: str) -> bool:
        self._files.delete_many({"model_id": model_id})
        self._uploads.delete_many({"model_id": model_id})
        result = self._models.delete_one({"_id": model_id})
        return result.deleted_count > 0

    def complete_model(self, model_id: str) -> tuple[dict[str, Any] | None, bool]:
        document = self._models.find_one_and_update(
            {"_id": model_id},
            {
                "$set": {
                    "status": "ready",
                    "error": None,
                    "tags_indexed": False,
                    "metadata_version": 0,
                    "updated_at": _utcnow(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if not document:
            return None, False
        return serialize_model(document), document.get("file_count", 0) > 0

    def fail_model(self, model_id: str, error: str) -> dict[str, Any] | None:
        document = self._models.find_one_and_update(
            {"_id": model_id},
            {
                "$set": {
                    "status": "failed",
                    "error": error[:1000],
                    "updated_at": _utcnow(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return serialize_model(document) if document else None
