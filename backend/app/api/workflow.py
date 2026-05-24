"""Workflow routes for generation jobs without touching the generation engine."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator, model_validator

from app.api.deps import api_error, get_account_id, get_db, get_settings, require_worker_token
from app.services.workflow import ALLOWED_STATUSES, WorkflowService

router = APIRouter(prefix="/generations", tags=["workflow"])


class CreateGenerationBody(BaseModel):
    class SegmentSelection(BaseModel):
        id: str | None = None
        code: str = Field(min_length=1, max_length=128)

    class PaintConfig(BaseModel):
        color: str | None = Field(default=None, min_length=4, max_length=32)
        finish: str | None = Field(default=None, min_length=1, max_length=32)

    class TintConfig(BaseModel):
        side_vlt: int | None = Field(default=None, ge=0, le=100)
        windshield_vlt: int | None = Field(default=None, ge=0, le=100)

    class BlackoutConfig(BaseModel):
        target: str | None = Field(default="all", min_length=1, max_length=64)

    class InteriorConfig(BaseModel):
        element: str | None = Field(default="all", min_length=1, max_length=64)
        material: str | None = Field(default="leather", min_length=1, max_length=64)
        color_hex: str | None = Field(default=None, min_length=4, max_length=32)
        stitch_color: str | None = Field(default=None, min_length=1, max_length=32)
        custom_text: str | None = Field(default=None, max_length=1000)
        include_wheel: bool = False
        include_dash: bool = False
        include_shifter: bool = False

    client_id: str = Field(min_length=1)
    prompt: str | None = Field(default=None, min_length=1, max_length=3000)
    action_code: str | None = Field(default=None, min_length=1, max_length=64)
    action: str | None = Field(default=None, min_length=1, max_length=32)
    part_code: str | None = Field(default=None, min_length=1, max_length=64)
    part_codes: list[str] = Field(default_factory=list, max_length=32)
    segments: list[SegmentSelection] = Field(default_factory=list, max_length=64)
    color_hex: str | None = Field(default=None, min_length=7, max_length=7)
    reference_text: str | None = Field(default=None, min_length=1, max_length=500)
    source_photo_url: str | None = Field(default=None, min_length=3, max_length=4000)
    reference_photo_url: str | None = Field(default=None, min_length=3, max_length=4000)
    paint: PaintConfig | None = None
    tint: TintConfig | None = None
    blackout: BlackoutConfig | None = None
    interior: InteriorConfig | None = None
    photo_urls: list[str] = Field(default_factory=list, max_length=2)
    options: dict = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def normalize_frontend_payload(cls, data):
        if not isinstance(data, dict):
            return data
        normalized = dict(data)

        # Convert source/reference photo fields to generic photo_urls if needed.
        if not normalized.get("photo_urls"):
            photo_urls = []
            if normalized.get("source_photo_url"):
                photo_urls.append(normalized["source_photo_url"])
            if normalized.get("reference_photo_url"):
                photo_urls.append(normalized["reference_photo_url"])
            normalized["photo_urls"] = photo_urls

        # Convert segments[] to part_codes[] if needed.
        if not normalized.get("part_codes"):
            segments = normalized.get("segments") or []
            normalized["part_codes"] = [item.get("code") for item in segments if isinstance(item, dict) and item.get("code")]

        action = (normalized.get("action") or "").strip().lower()
        if action and not normalized.get("action_code"):
            if action == "replace":
                normalized["action_code"] = "replace_part"
            elif action == "paint":
                normalized["action_code"] = (
                    "change_color_reference" if normalized.get("reference_photo_url") else "change_color_palette"
                )
            elif action in {"tint", "toning", "window_tint"}:
                normalized["action_code"] = "tint_windows"
            elif action in {"blackout", "antichrome", "chrome_delete"}:
                normalized["action_code"] = "blackout"
            elif action in {"interior", "interior_edit", "salon"}:
                normalized["action_code"] = "interior_edit"
        if not normalized.get("reference_text") and normalized.get("reference_photo_url"):
            normalized["reference_text"] = normalized["reference_photo_url"]

        paint = normalized.get("paint")
        if isinstance(paint, dict):
            if not normalized.get("color_hex") and paint.get("color"):
                normalized["color_hex"] = paint["color"]
            if paint.get("finish"):
                opts = dict(normalized.get("options") or {})
                paint_cfg = dict(opts.get("paint") or {})
                paint_cfg["finish"] = paint["finish"]
                opts["paint"] = paint_cfg
                normalized["options"] = opts
        tint = normalized.get("tint")
        if isinstance(tint, dict):
            opts = dict(normalized.get("options") or {})
            tint_cfg = dict(opts.get("tint") or {})
            if tint.get("side_vlt") is not None:
                tint_cfg["side_vlt"] = tint["side_vlt"]
            if tint.get("windshield_vlt") is not None:
                tint_cfg["windshield_vlt"] = tint["windshield_vlt"]
            opts["tint"] = tint_cfg
            normalized["options"] = opts
        blackout = normalized.get("blackout")
        if isinstance(blackout, dict):
            opts = dict(normalized.get("options") or {})
            opts["blackout"] = dict(blackout)
            normalized["options"] = opts
        interior = normalized.get("interior")
        if isinstance(interior, dict):
            opts = dict(normalized.get("options") or {})
            opts["interior"] = dict(interior)
            normalized["options"] = opts
        return normalized

    @field_validator("photo_urls")
    @classmethod
    def validate_photo_urls(cls, value: list[str]) -> list[str]:
        for item in value:
            if not item or not isinstance(item, str):
                raise ValueError("photo_urls must contain valid strings")
        return value

    @field_validator("part_codes")
    @classmethod
    def validate_part_codes(cls, value: list[str]) -> list[str]:
        normalized = []
        for item in value:
            code = (item or "").strip().lower()
            if not code:
                raise ValueError("part_codes must contain non-empty codes")
            normalized.append(code)
        return normalized

    @model_validator(mode="after")
    def validate_intent_or_prompt(self):
        if self.action:
            action = self.action.strip().lower()
            if action not in {
                "paint",
                "replace",
                "tint",
                "toning",
                "window_tint",
                "blackout",
                "antichrome",
                "chrome_delete",
                "interior",
                "interior_edit",
                "salon",
            }:
                raise ValueError("Unsupported action. Expected paint, replace, tint, blackout, or interior")
            if not self.source_photo_url:
                raise ValueError("source_photo_url is required")
            if action in {"paint", "replace"} and not self.segments:
                raise ValueError("At least one segment is required")

        if not self.photo_urls:
            raise ValueError("At least one photo URL is required")
        if self.prompt:
            return self
        if self.action_code in {"tint_windows", "blackout", "interior_edit"}:
            return self
        if self.action_code and (self.part_code or self.part_codes):
            return self
        raise ValueError("Provide prompt or intent fields action_code + part_code(s)")


class UpdateGenerationStatusBody(BaseModel):
    account_id: str = Field(min_length=1)
    status: str
    result_url: str | None = None
    thumbnail_url: str | None = None
    error_code: str | None = None
    error_message: str | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in ALLOWED_STATUSES:
            raise ValueError("Unsupported status")
        return normalized

    @field_validator("result_url")
    @classmethod
    def validate_result_for_success(cls, value: str | None, info):
        if info.data.get("status") == "success" and not value:
            raise ValueError("result_url is required for success status")
        return value

    @field_validator("error_message")
    @classmethod
    def validate_error_for_failed(cls, value: str | None, info):
        if info.data.get("status") == "failed" and (value is None or not value.strip()):
            raise ValueError("error_message is required for failed status")
        return value


def _service(db=Depends(get_db), settings=Depends(get_settings)) -> WorkflowService:
    return WorkflowService(db, settings=settings)


def _raise_service_error(exc: ValueError) -> None:
    code, message, status = exc.args[0]
    raise api_error(status, code, message) from exc


@router.post("", status_code=201)
def create_generation(
    body: CreateGenerationBody,
    account_id: str = Depends(get_account_id),
    service: WorkflowService = Depends(_service),
):
    try:
        return service.create_generation(account_id, body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.get("/{generation_id}")
def get_generation(
    generation_id: str,
    account_id: str = Depends(get_account_id),
    service: WorkflowService = Depends(_service),
):
    try:
        return service.get_generation(account_id, generation_id)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/{generation_id}/retry", status_code=201)
def retry_generation(
    generation_id: str,
    account_id: str = Depends(get_account_id),
    service: WorkflowService = Depends(_service),
):
    try:
        return service.retry_generation(account_id, generation_id)
    except ValueError as exc:
        _raise_service_error(exc)


@router.patch("/{generation_id}/status")
def update_generation_status(
    generation_id: str,
    body: UpdateGenerationStatusBody,
    _: None = Depends(require_worker_token),
    service: WorkflowService = Depends(_service),
):
    try:
        return service.update_generation_status(generation_id, body)
    except ValueError as exc:
        _raise_service_error(exc)
