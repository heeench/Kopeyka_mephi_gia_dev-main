"""S3/MinIO storage gateway for presigned uploads."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlencode
from urllib.parse import quote
from uuid import uuid4

from app.core.security import create_access_token


@dataclass(slots=True)
class PresignUploadResult:
    upload_url: str
    file_url: str
    object_key: str
    expires_in_seconds: int
    headers: dict[str, str]


class StorageGateway:
    def create_presigned_upload(
        self,
        *,
        account_id: str,
        content_type: str,
        extension: str,
        expires_in_seconds: int,
    ) -> PresignUploadResult:
        raise NotImplementedError


class S3CompatibleStorageGateway(StorageGateway):
    def __init__(self, settings) -> None:
        self.settings = settings

    def create_presigned_upload(
        self,
        *,
        account_id: str,
        content_type: str,
        extension: str,
        expires_in_seconds: int,
    ) -> PresignUploadResult:
        client = self._build_client(endpoint_url=self.settings.storage_presign_endpoint or self.settings.storage_endpoint)
        object_key = self._build_object_key(account_id, extension)
        upload_url = client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self.settings.storage_bucket_source,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_in_seconds,
            HttpMethod="PUT",
        )
        file_url = self._build_file_url(self.settings.storage_bucket_source, object_key)
        return PresignUploadResult(
            upload_url=upload_url,
            file_url=file_url,
            object_key=object_key,
            expires_in_seconds=expires_in_seconds,
            headers={"Content-Type": content_type},
        )

    def _build_client(self, *, endpoint_url: str | None = None):
        try:
            import boto3
        except ModuleNotFoundError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("boto3 is required for s3/minio storage provider") from exc

        kwargs: dict[str, object] = {
            "service_name": "s3",
            "region_name": self.settings.storage_region,
            "aws_access_key_id": self.settings.storage_access_key,
            "aws_secret_access_key": self.settings.storage_secret_key,
        }
        config_kwargs: dict[str, object] = {"signature_version": "s3v4"}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if self.settings.storage_force_path_style:
            config_kwargs["s3"] = {"addressing_style": "path"}
        try:
            from botocore.config import Config
        except ModuleNotFoundError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("botocore is required for s3/minio storage provider") from exc
        kwargs["config"] = Config(**config_kwargs)
        return boto3.client(**kwargs)

    def _build_object_key(self, account_id: str, extension: str) -> str:
        now = datetime.now(UTC)
        safe_ext = extension.lower().lstrip(".")
        return (
            f"accounts/{account_id}/source/"
            f"{now.year:04d}/{now.month:02d}/{now.day:02d}/"
            f"{uuid4().hex}.{safe_ext}"
        )

    def _build_file_url(self, bucket: str, object_key: str) -> str:
        if self.settings.storage_public_base_url:
            return f"{self.settings.storage_public_base_url.rstrip('/')}/{bucket}/{quote(object_key)}"
        endpoint = (self.settings.storage_endpoint or "").rstrip("/")
        if endpoint:
            if self.settings.storage_force_path_style:
                return f"{endpoint}/{bucket}/{quote(object_key)}"
            return f"{endpoint}/{quote(object_key)}"
        return f"s3://{bucket}/{object_key}"


class LocalDebugStorageGateway(StorageGateway):
    def __init__(self, settings) -> None:
        self.settings = settings

    def create_presigned_upload(
        self,
        *,
        account_id: str,
        content_type: str,
        extension: str,
        expires_in_seconds: int,
    ) -> PresignUploadResult:
        object_key = f"debug/{account_id}/{uuid4().hex}.{extension.lower().lstrip('.')}"
        file_url = f"/uploads/{quote(object_key)}"
        upload_token = create_access_token(
            {
                "scope": "debug_upload",
                "object_key": object_key,
                "content_type": content_type,
            },
            secret=self.settings.jwt_secret,
            expires_in_seconds=expires_in_seconds,
        )
        upload_url = f"/media/debug-upload/{quote(object_key)}?{urlencode({'token': upload_token})}"
        return PresignUploadResult(
            upload_url=upload_url,
            file_url=file_url,
            object_key=object_key,
            expires_in_seconds=expires_in_seconds,
            headers={"Content-Type": content_type},
        )


def build_storage_gateway(settings) -> StorageGateway:
    provider = (settings.storage_provider or "local_debug").strip().lower()
    if provider in {"s3", "minio"}:
        return S3CompatibleStorageGateway(settings)
    return LocalDebugStorageGateway(settings)
