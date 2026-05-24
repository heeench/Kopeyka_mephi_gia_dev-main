"""Segmentation API for frontend workflow."""
from __future__ import annotations

import base64
import binascii
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse
import urllib.request
from uuid import uuid4

import cv2
import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.deps import api_error, get_account_id, get_settings
from app.processor import create_mask_index_map, create_overlay
from app.services.segmentation_runtime import build_body_mask, build_segmenter
from app.services.segment_codes import build_segment_code, canonical_part_from_label

router = APIRouter(prefix="/segmentation", tags=["segmentation"])
COLORS = [
    (66, 133, 244),
    (52, 168, 83),
    (234, 67, 53),
    (251, 188, 4),
    (171, 71, 188),
    (0, 188, 212),
    (255, 112, 67),
    (92, 107, 192),
    (38, 166, 154),
    (236, 64, 122),
    (121, 85, 72),
    (158, 158, 158),
]


class SegmentationRequestBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source_photo_url: str = Field(min_length=3, max_length=20_000_000)

    @model_validator(mode="before")
    @classmethod
    def normalize_frontend_aliases(cls, data):
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "source_photo_url" not in normalized and "sourcePhotoUrl" in normalized:
            normalized["source_photo_url"] = normalized["sourcePhotoUrl"]
        return normalized


def _percent(value: float) -> str:
    return f"{max(0.0, min(100.0, value)):.2f}%"


@router.post("")
def segment_source_photo(
    body: SegmentationRequestBody,
    _: str = Depends(get_account_id),
    settings=Depends(get_settings),
):
    image_path = _download_source_photo(settings.upload_dir, body.source_photo_url, settings)
    image = cv2.imread(str(image_path))
    if image is None:
        raise api_error(422, "SEGMENTATION_SOURCE_INVALID", "Cannot read source image")

    image_id = uuid4().hex[:8]
    try:
        segmenter = build_segmenter(settings)
        masks, _ = segmenter.segment(str(image_path))
    except Exception as exc:  # pragma: no cover - runtime dependency
        raise api_error(500, "SEGMENTER_UNAVAILABLE", "Segmentation engine is unavailable") from exc
    if not masks:
        raise api_error(422, "SEGMENTATION_EMPTY", "No segments detected")

    h, w = image.shape[:2]
    limited_masks = masks[:30]
    overlay = create_overlay(image, limited_masks, COLORS)
    overlay_name = f"{image_id}_overlay.png"
    overlay_path = settings.upload_dir / overlay_name
    cv2.imwrite(str(overlay_path), overlay)

    mask_map = create_mask_index_map(limited_masks, (h, w))
    bgra_map = _build_mask_map_bgra(mask_map)
    mask_map_name = f"{image_id}_maskmap.png"
    mask_map_path = settings.upload_dir / mask_map_name
    cv2.imwrite(str(mask_map_path), bgra_map)
    body_mask = build_body_mask(segmenter, limited_masks, (h, w))

    counters: dict[str, int] = defaultdict(int)
    segments = []
    for idx, mask in enumerate(limited_masks, start=1):
        part_code = canonical_part_from_label(mask.get("label", ""))
        counters[part_code] += 1
        code = build_segment_code(part_code, counters[part_code])
        x1, y1, x2, y2 = _normalize_bbox(mask.get("bbox"), w, h)
        segments.append(
            {
                "id": str(idx),
                "code": code,
                "part_code": part_code,
                "label": mask.get("label") or part_code,
                "bounds": {
                    "top": _percent((y1 / h) * 100),
                    "left": _percent((x1 / w) * 100),
                    "width": _percent(((x2 - x1) / w) * 100),
                    "height": _percent(((y2 - y1) / h) * 100),
                },
                "area": mask.get("area"),
            }
        )
    return {
        "segments": segments,
        "original_url": f"/api/images/{image_path.name}",
        "overlay_url": f"/api/images/{overlay_name}",
        "mask_map_url": f"/api/images/{mask_map_name}",
        "has_body_mask": bool(body_mask.any()),
    }


def _download_source_photo(upload_dir: Path, source_url: str, settings) -> Path:
    source_url = source_url.strip()
    ext = "jpg"
    if source_url.startswith("data:"):
        data, ext = _decode_data_url(source_url)
        target = upload_dir / f"seg_{uuid4().hex}.{ext}"
        upload_dir.mkdir(exist_ok=True)
        if not data:
            raise api_error(422, "SEGMENTATION_SOURCE_INVALID", "Source photo is empty")
        target.write_bytes(data)
        return target

    target = upload_dir / f"seg_{uuid4().hex}.{ext}"
    upload_dir.mkdir(exist_ok=True)
    try:
        with urllib.request.urlopen(source_url, timeout=20) as response:
            data = response.read()
    except Exception:
        bucket_key = _extract_bucket_key_from_storage_url(source_url, settings)
        if not bucket_key:
            raise api_error(422, "SEGMENTATION_SOURCE_UNREACHABLE", "Cannot download source photo")
        bucket, key = bucket_key
        data = _download_storage_object(settings, bucket, key)
    if not data:
        raise api_error(422, "SEGMENTATION_SOURCE_INVALID", "Source photo is empty")
    target.write_bytes(data)
    return target


def _decode_data_url(value: str) -> tuple[bytes, str]:
    # Expected format: data:image/webp;base64,AAAA...
    if not value.startswith("data:") or "," not in value:
        raise api_error(422, "SEGMENTATION_SOURCE_INVALID", "Invalid data URL")
    header, encoded = value.split(",", 1)
    if ";base64" not in header:
        raise api_error(422, "SEGMENTATION_SOURCE_INVALID", "Only base64 data URLs are supported")

    mime = header[5:].split(";")[0].strip().lower()
    ext = {
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
    }.get(mime)
    if not ext:
        raise api_error(422, "INVALID_FILE_TYPE", "Unsupported image mime type")
    try:
        payload = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise api_error(422, "SEGMENTATION_SOURCE_INVALID", "Invalid base64 payload") from exc
    return payload, ext


def _normalize_bbox(bbox, width: int, height: int) -> tuple[float, float, float, float]:
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        x1, y1, x2, y2 = [float(v) for v in bbox]
    else:
        x1, y1, x2, y2 = 0.0, 0.0, float(width), float(height)
    x1 = max(0.0, min(float(width), x1))
    x2 = max(x1, min(float(width), x2))
    y1 = max(0.0, min(float(height), y1))
    y2 = max(y1, min(float(height), y2))
    return x1, y1, x2, y2


def _extract_bucket_key_from_storage_url(source_url: str, settings) -> tuple[str, str] | None:
    endpoint = (settings.storage_endpoint or "").strip().rstrip("/")
    if not endpoint:
        return None
    parsed_url = urlparse(source_url)
    parsed_endpoint = urlparse(endpoint)
    if parsed_url.scheme != parsed_endpoint.scheme or parsed_url.netloc != parsed_endpoint.netloc:
        return None
    parts = [part for part in parsed_url.path.split("/") if part]
    if not parts:
        return None

    if settings.storage_force_path_style:
        if len(parts) < 2:
            return None
        bucket = parts[0]
        key = "/".join(parts[1:])
        return bucket, key

    # virtual-host style fallback: /<key>, bucket from known source bucket
    bucket = settings.storage_bucket_source
    key = "/".join(parts)
    return bucket, key


def _download_storage_object(settings, bucket: str, key: str) -> bytes:
    try:
        import boto3
    except ModuleNotFoundError as exc:  # pragma: no cover - environment dependent
        raise api_error(500, "STORAGE_NOT_CONFIGURED", "boto3 is required for storage access") from exc

    kwargs: dict[str, object] = {
        "service_name": "s3",
        "region_name": settings.storage_region,
        "aws_access_key_id": settings.storage_access_key,
        "aws_secret_access_key": settings.storage_secret_key,
    }
    if settings.storage_endpoint:
        kwargs["endpoint_url"] = settings.storage_endpoint
    if settings.storage_force_path_style:
        try:
            from botocore.config import Config
        except ModuleNotFoundError as exc:  # pragma: no cover - environment dependent
            raise api_error(500, "STORAGE_NOT_CONFIGURED", "botocore is required for storage access") from exc
        kwargs["config"] = Config(s3={"addressing_style": "path"})

    try:
        client = boto3.client(**kwargs)
        response = client.get_object(Bucket=bucket, Key=key)
        return response["Body"].read()
    except Exception as exc:
        raise api_error(422, "SEGMENTATION_SOURCE_UNREACHABLE", "Cannot download source photo") from exc


def _build_mask_map_bgra(mask_map: np.ndarray) -> np.ndarray:
    h, w = mask_map.shape[:2]
    bgra_map = np.zeros((h, w, 4), dtype=np.uint8)
    bgra_map[:, :, 2] = mask_map.astype(np.uint8)  # R channel in final PNG
    bgra_map[:, :, 3] = 255
    return bgra_map
