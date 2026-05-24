"""Utilities for loading and storing generation images."""
from __future__ import annotations

import base64
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib import error as urlerror
import urllib.request

import cv2
import numpy as np


def load_image_bgr(source: str, settings, *, base_url: str | None = None) -> np.ndarray:
    """Load image from data URL, local upload path, relative API path, or absolute URL."""
    raw = (source or "").strip()
    if not raw:
        raise ValueError("Image source is empty")

    if raw.startswith("data:image/"):
        return _decode_data_url(raw)

    parsed = urlparse(raw)
    if parsed.scheme in {"http", "https"}:
        local = _try_map_local_upload(parsed.path, settings)
        if local:
            return _read_path(local)
        try:
            return _read_url(raw)
        except Exception:
            bucket_key = _extract_bucket_key_from_storage_url(raw, settings)
            if bucket_key:
                bucket, key = bucket_key
                return _decode_bytes(_download_storage_object(settings, bucket, key))
            raise

    if raw.startswith("/"):
        local = _try_map_local_upload(raw, settings)
        if local:
            return _read_path(local)
        if base_url:
            return _read_url(f"{base_url.rstrip('/')}{raw}")

    local = _try_map_local_upload(raw, settings)
    if local:
        return _read_path(local)

    raise ValueError(f"Unsupported image source: {raw}")


def save_result_image(image_bgr: np.ndarray, settings, *, generation_id: str) -> tuple[str, str]:
    """Save generation result into local uploads and return result/thumbnail URLs."""
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{generation_id}_result.png"
    file_path = settings.upload_dir / filename
    if not cv2.imwrite(str(file_path), image_bgr):
        raise RuntimeError("Failed to persist generation result image")
    url = f"/api/images/{filename}"
    return url, url


def _decode_data_url(value: str) -> np.ndarray:
    _, encoded = value.split(",", 1)
    payload = base64.b64decode(encoded)
    return _decode_bytes(payload)


def _read_url(value: str) -> np.ndarray:
    with urllib.request.urlopen(value, timeout=120) as response:
        return _decode_bytes(response.read())


def _read_path(path: Path) -> np.ndarray:
    return _decode_bytes(path.read_bytes())


def _decode_bytes(payload: bytes) -> np.ndarray:
    arr = np.frombuffer(payload, np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Cannot decode image data")
    return image


def _try_map_local_upload(raw_path: str, settings) -> Path | None:
    parsed = urlparse(raw_path)
    path_value = unquote(parsed.path or raw_path)
    if path_value.startswith("/api/images/"):
        filename = path_value.removeprefix("/api/images/")
        return _safe_upload_path(settings.upload_dir, filename)
    if path_value.startswith("/uploads/"):
        filename = path_value.removeprefix("/uploads/")
        return _safe_upload_path(settings.upload_dir, filename)
    if not parsed.scheme and not path_value.startswith("/"):
        candidate = settings.upload_dir / path_value
        return candidate if candidate.exists() else None
    return None


def _safe_upload_path(root: Path, relative_name: str) -> Path | None:
    candidate = (root / relative_name).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    return candidate if candidate.exists() else None


def _extract_bucket_key_from_storage_url(source_url: str, settings) -> tuple[str, str] | None:
    endpoint = (getattr(settings, "storage_endpoint", None) or "").strip().rstrip("/")
    if not endpoint:
        return None

    parsed_url = urlparse(source_url)
    parsed_endpoint = urlparse(endpoint)
    if parsed_url.scheme != parsed_endpoint.scheme or parsed_url.netloc != parsed_endpoint.netloc:
        return None

    parts = [part for part in parsed_url.path.split("/") if part]
    if not parts:
        return None

    if getattr(settings, "storage_force_path_style", False):
        if len(parts) < 2:
            return None
        bucket = parts[0]
        key = "/".join(parts[1:])
        return bucket, key

    bucket = getattr(settings, "storage_bucket_source", "")
    key = "/".join(parts)
    if not bucket:
        return None
    return bucket, key


def _download_storage_object(settings, bucket: str, key: str) -> bytes:
    try:
        import boto3
    except ModuleNotFoundError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("boto3 is required for storage-backed generation inputs") from exc

    kwargs: dict[str, object] = {
        "service_name": "s3",
        "region_name": settings.storage_region,
        "aws_access_key_id": settings.storage_access_key,
        "aws_secret_access_key": settings.storage_secret_key,
    }
    if settings.storage_endpoint:
        kwargs["endpoint_url"] = settings.storage_endpoint
    if getattr(settings, "storage_force_path_style", False):
        try:
            from botocore.config import Config
        except ModuleNotFoundError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("botocore is required for storage-backed generation inputs") from exc
        kwargs["config"] = Config(s3={"addressing_style": "path"})

    try:
        client = boto3.client(**kwargs)
        response = client.get_object(Bucket=bucket, Key=key)
        return response["Body"].read()
    except Exception as exc:
        raise RuntimeError(f"Cannot download storage object s3://{bucket}/{key}") from exc
