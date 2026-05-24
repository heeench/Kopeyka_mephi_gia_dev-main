"""Media upload routes."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, field_validator

from app.api.deps import api_error, get_account_id, get_settings
from app.core.security import decode_access_token
from app.services.storage_gateway import build_storage_gateway

router = APIRouter(prefix="/media", tags=["media"])

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
CONTENT_TYPE_ALIASES = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
    "image/x-png": "image/png",
}
CONTENT_TYPE_TO_EXT = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


class PresignUploadBody(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(ge=1, le=100 * 1024 * 1024)

    @field_validator("content_type")
    @classmethod
    def validate_content_type(cls, value: str) -> str:
        normalized = value.strip().lower()
        normalized = CONTENT_TYPE_ALIASES.get(normalized, normalized)
        if normalized not in ALLOWED_CONTENT_TYPES:
            raise ValueError("Unsupported file type")
        return normalized

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        name = value.strip()
        suffix = Path(name).suffix.lower().lstrip(".")
        if suffix and suffix not in ALLOWED_EXTENSIONS:
            raise ValueError("Unsupported file extension")
        return name


@router.post("/presign")
def create_presigned_upload(
    body: PresignUploadBody,
    account_id: str = Depends(get_account_id),
    settings=Depends(get_settings),
):
    if body.size_bytes > settings.storage_max_file_size_bytes:
        raise api_error(422, "FILE_TOO_LARGE", "File size exceeds allowed limit")

    extension = Path(body.filename).suffix.lower().lstrip(".")
    if not extension:
        extension = CONTENT_TYPE_TO_EXT.get(body.content_type, "")
    if extension == "jpeg":
        extension = "jpg"
    if extension not in ALLOWED_EXTENSIONS:
        raise api_error(422, "INVALID_FILE_TYPE", "Unsupported file extension")

    gateway = build_storage_gateway(settings)
    try:
        result = gateway.create_presigned_upload(
            account_id=account_id,
            content_type=body.content_type,
            extension=extension,
            expires_in_seconds=settings.storage_presigned_ttl_seconds,
        )
    except RuntimeError as exc:
        raise api_error(500, "STORAGE_NOT_CONFIGURED", str(exc)) from exc

    return {
        "upload_url": result.upload_url,
        "file_url": result.file_url,
        "object_key": result.object_key,
        "expires_in_seconds": result.expires_in_seconds,
        "headers": result.headers,
    }


@router.put("/debug-upload/{object_key:path}")
async def debug_upload_object(
    object_key: str,
    request: Request,
    token: str = Query(min_length=1),
    settings=Depends(get_settings),
):
    provider = (settings.storage_provider or "local_debug").strip().lower()
    if provider != "local_debug":
        raise api_error(404, "UPLOAD_NOT_AVAILABLE", "Debug upload endpoint is disabled")

    try:
        payload = decode_access_token(token, secret=settings.jwt_secret)
    except ValueError as exc:
        raise api_error(401, "UPLOAD_UNAUTHORIZED", str(exc)) from exc

    expected_key = payload.get("object_key")
    if payload.get("scope") != "debug_upload" or expected_key != object_key:
        raise api_error(401, "UPLOAD_UNAUTHORIZED", "Invalid upload token")

    expected_content_type = str(payload.get("content_type") or "").strip().lower()
    content_type = str(request.headers.get("content-type") or "").strip().lower()
    if expected_content_type and content_type != expected_content_type:
        raise api_error(400, "UPLOAD_CONTENT_TYPE_MISMATCH", "Content-Type does not match presign contract")

    target_path = (settings.upload_dir / object_key).resolve()
    try:
        target_path.relative_to(settings.upload_dir.resolve())
    except ValueError as exc:
        raise api_error(400, "UPLOAD_INVALID_PATH", "Invalid upload path") from exc

    target_path.parent.mkdir(parents=True, exist_ok=True)
    payload_bytes = await request.body()
    if not payload_bytes:
        raise api_error(400, "UPLOAD_EMPTY", "Uploaded file is empty")
    target_path.write_bytes(payload_bytes)
    return {"ok": True, "object_key": object_key}
