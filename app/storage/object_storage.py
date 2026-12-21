from __future__ import annotations

from threading import Lock
from typing import Any, BinaryIO

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import Settings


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

        response = self._client.head_object(Bucket=self.bucket, Key=object_key)
        return response.get("ETag")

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
