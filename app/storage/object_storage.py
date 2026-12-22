from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Any, BinaryIO

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import Settings

MIB = 1024 * 1024
GIB = 1024 * MIB
TIB = 1024 * GIB
SINGLE_UPLOAD_THRESHOLD = 64 * MIB
DEFAULT_PART_SIZE = 64 * MIB
MAX_PART_SIZE = 5 * GIB
MAX_PARTS = 10_000
MAX_OBJECT_SIZE = 5 * TIB
PRESIGN_EXPIRES_SECONDS = 6 * 60 * 60


@dataclass(frozen=True, slots=True)
class PresignedUploadPart:
    part_number: int
    size_bytes: int
    url: str


@dataclass(frozen=True, slots=True)
class PresignedUpload:
    mode: str
    url: str | None
    s3_upload_id: str | None
    part_size: int | None
    parts: tuple[PresignedUploadPart, ...]


def calculate_upload_part_size(size_bytes: int) -> int | None:
    if size_bytes <= SINGLE_UPLOAD_THRESHOLD:
        return None
    if size_bytes > MAX_OBJECT_SIZE:
        raise ValueError("单个文件不能超过 5 TB")

    required = (size_bytes + MAX_PARTS - 1) // MAX_PARTS
    part_size = max(DEFAULT_PART_SIZE, required)
    part_size = ((part_size + MIB - 1) // MIB) * MIB
    if part_size > MAX_PART_SIZE:
        raise ValueError("单个文件分片过大，无法上传")
    return int(part_size)


class ObjectStorage:
    def __init__(self, config: Settings) -> None:
        self.bucket = config.s3_bucket
        self.endpoint_url = config.s3_endpoint_url
        self._client = boto3.client(
            "s3",
            endpoint_url=config.s3_endpoint_url,
            aws_access_key_id=config.s3_access_key,
            aws_secret_access_key=config.s3_secret_key,
            region_name=config.s3_region,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=300,
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )
        self._transfer_config = TransferConfig(
            multipart_threshold=8 * 1024 * 1024,
            multipart_chunksize=8 * 1024 * 1024,
            max_concurrency=4,
            use_threads=True,
        )
        self._bucket_lock = Lock()
        self._bucket_ready = False

    def ensure_bucket(self) -> None:
        with self._bucket_lock:
            if self._bucket_ready:
                return

            try:
                self._client.head_bucket(Bucket=self.bucket)
            except ClientError as exc:
                error = exc.response.get("Error", {})
                status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
                code = str(error.get("Code", ""))
                if status == 404 or code in {"404", "NoSuchBucket", "NotFound"}:
                    self._client.create_bucket(Bucket=self.bucket)
                else:
                    raise

            self._bucket_ready = True

    def ping(self) -> None:
        try:
            self._client.head_bucket(Bucket=self.bucket)
            self._bucket_ready = True
        except ClientError:
            self._bucket_ready = False
            raise

    def close(self) -> None:
        self._client.close()

    def upload_file(
        self,
        file_object: BinaryIO,
        object_key: str,
        content_type: str,
    ) -> str | None:
        self.ensure_bucket()
        try:
            self._client.upload_fileobj(
                file_object,
                self.bucket,
                object_key,
                ExtraArgs={"ContentType": content_type},
                Config=self._transfer_config,
            )
        except ClientError:
            self._bucket_ready = False
            raise

        return self.head_object(object_key).get("ETag")

    def create_direct_upload(
        self,
        object_key: str,
        content_type: str,
        size_bytes: int,
    ) -> PresignedUpload:
        self.ensure_bucket()
        part_size = calculate_upload_part_size(size_bytes)
        if part_size is None:
            url = self._client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": object_key,
                    "ContentType": content_type,
                },
                ExpiresIn=PRESIGN_EXPIRES_SECONDS,
            )
            return PresignedUpload(
                mode="single",
                url=url,
                s3_upload_id=None,
                part_size=None,
                parts=(),
            )

        response = self._client.create_multipart_upload(
            Bucket=self.bucket,
            Key=object_key,
            ContentType=content_type,
        )
        upload_id = response.get("UploadId")
        if not upload_id:
            raise ClientError(
                {
                    "Error": {"Code": "InvalidResponse"},
                    "ResponseMetadata": {"HTTPStatusCode": 502},
                },
                "CreateMultipartUpload",
            )

        part_count = (size_bytes + part_size - 1) // part_size
        parts: list[PresignedUploadPart] = []
        try:
            for part_number in range(1, part_count + 1):
                offset = (part_number - 1) * part_size
                part_size_bytes = min(part_size, size_bytes - offset)
                url = self._client.generate_presigned_url(
                    "upload_part",
                    Params={
                        "Bucket": self.bucket,
                        "Key": object_key,
                        "UploadId": upload_id,
                        "PartNumber": part_number,
                    },
                    ExpiresIn=PRESIGN_EXPIRES_SECONDS,
                )
                parts.append(
                    PresignedUploadPart(
                        part_number=part_number,
                        size_bytes=part_size_bytes,
                        url=url,
                    )
                )
        except Exception:
            try:
                self._client.abort_multipart_upload(
                    Bucket=self.bucket,
                    Key=object_key,
                    UploadId=upload_id,
                )
            except Exception:
                pass
            raise

        return PresignedUpload(
            mode="multipart",
            url=None,
            s3_upload_id=str(upload_id),
            part_size=part_size,
            parts=tuple(parts),
        )

    def complete_direct_upload(
        self,
        object_key: str,
        upload_id: str,
        parts: list[tuple[int, str]],
    ) -> None:
        self._client.complete_multipart_upload(
            Bucket=self.bucket,
            Key=object_key,
            UploadId=upload_id,
            MultipartUpload={
                "Parts": [
                    {"PartNumber": part_number, "ETag": etag}
                    for part_number, etag in parts
                ]
            },
        )

    def abort_multipart_upload(self, object_key: str, upload_id: str) -> None:
        self._client.abort_multipart_upload(
            Bucket=self.bucket,
            Key=object_key,
            UploadId=upload_id,
        )

    def head_object(self, object_key: str) -> dict[str, Any]:
        self.ensure_bucket()
        return self._client.head_object(Bucket=self.bucket, Key=object_key)

    def list_objects(
        self,
        prefix: str = "",
        delimiter: str = "/",
        max_keys: int = 1000,
        continuation_token: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_bucket()
        kwargs: dict[str, Any] = {
            "Bucket": self.bucket,
            "Delimiter": delimiter,
            "MaxKeys": max_keys,
        }
        if prefix:
            kwargs["Prefix"] = prefix
        if continuation_token:
            kwargs["ContinuationToken"] = continuation_token
        return self._client.list_objects_v2(**kwargs)

    def delete_object(self, object_key: str) -> None:
        self.ensure_bucket()
        self._client.delete_object(Bucket=self.bucket, Key=object_key)

    def delete_prefix(self, prefix: str) -> int:
        self.ensure_bucket()
        normalized_prefix = prefix.rstrip("/") + "/"
        paginator = self._client.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(
            Bucket=self.bucket,
            Prefix=normalized_prefix,
        ):
            keys.extend(
                str(item["Key"])
                for item in page.get("Contents", [])
                if item.get("Key")
            )

        try:
            upload_paginator = self._client.get_paginator(
                "list_multipart_uploads"
            )
            for page in upload_paginator.paginate(
                Bucket=self.bucket,
                Prefix=normalized_prefix,
            ):
                for upload in page.get("Uploads", []):
                    key = str(upload.get("Key") or "")
                    upload_id = str(upload.get("UploadId") or "")
                    if key.startswith(normalized_prefix) and upload_id:
                        self._client.abort_multipart_upload(
                            Bucket=self.bucket,
                            Key=key,
                            UploadId=upload_id,
                        )
        except ClientError as exc:
            status_code = exc.response.get("ResponseMetadata", {}).get(
                "HTTPStatusCode"
            )
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            if status_code not in {405, 501} and error_code not in {
                "405",
                "501",
                "MethodNotAllowed",
                "NotImplemented",
            }:
                raise

        for offset in range(0, len(keys), 1000):
            chunk = keys[offset : offset + 1000]
            response = self._client.delete_objects(
                Bucket=self.bucket,
                Delete={
                    "Objects": [{"Key": key} for key in chunk],
                    "Quiet": False,
                },
            )
            errors = response.get("Errors", [])
            if errors:
                raise ClientError(
                    {
                        "Error": errors[0],
                        "ResponseMetadata": {"HTTPStatusCode": 500},
                    },
                    "DeleteObjects",
                )

        return len(keys)

    def get_object(
        self,
        object_key: str,
        byte_range: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_bucket()
        kwargs: dict[str, Any] = {}
        if byte_range:
            kwargs["Range"] = byte_range
        return self._client.get_object(Bucket=self.bucket, Key=object_key, **kwargs)
