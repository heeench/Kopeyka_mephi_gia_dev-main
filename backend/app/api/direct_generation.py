"""Direct generation routes used by the bundled frontend.

Маршруты принимают multipart upload и возвращают `{"result_url": "/api/images/<file>"}`.
Все маршруты обращаются к локальному движку FLUX.2 Dev.
"""
from __future__ import annotations

import time
import uuid
import logging
import json
from datetime import UTC, datetime

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile

from app.api.deps import api_error, get_db, get_settings
from app.core.security import decode_access_token
from app.repositories.accounts import AccountRepository
from app.repositories.billing import BillingRepository
from app.repositories.clients import ClientRepository
from app.repositories.generations import GenerationRepository
from app.services.generation.providers.base import GenerationExecutionPayload
from app.services.generation.providers.flux2_provider import Flux2ExecutionProvider
from app.services.generation.prompt_templates import (
    build_blackout_prompt,
    build_interior_prompt,
    build_palette_paint_prompt,
    build_replace_prompt,
    build_tint_prompt,
    build_wheelswap_prompt,
)
from app.services.segment_codes import normalize_part_code
from app.services.serializers import serialize_generation

router = APIRouter(tags=["direct-generation"])
logger = logging.getLogger(__name__)

WRAP_COLORS = [
    {"name": "Gloss Hot Rod Red", "value": "hot_rod_red", "description": "Exceptionally luminous and pure red"},
    {"name": "Gloss Dragon Fire Red", "value": "dragon_fire_red", "description": "Dynamic, high-chroma red"},
    {"name": "Gloss Red Metallic", "value": "red_metallic", "description": "Gorgeous deep mid to dark metallic red"},
    {"name": "Gloss Bright Orange", "value": "bright_orange", "description": "Vivid, light-toned orange"},
    {"name": "Gloss Lucid Yellow", "value": "lucid_yellow", "description": "Ultra-intense, fluorescent highlighter yellow"},
    {"name": "Gloss Kelly Green", "value": "kelly_green", "description": "Vivid, highly saturated emerald-green"},
    {"name": "Vibrant Gloss Atomic Teal", "value": "atomic_teal", "description": "Bright, mid-tone cyan-teal"},
    {"name": "Gloss Sky Blue", "value": "sky_blue", "description": "Bright, airy sky blue"},
    {"name": "Gloss Intense Blue", "value": "intense_blue", "description": "Vibrant, electric blue"},
    {"name": "Gloss Blue Metallic", "value": "blue_metallic", "description": "Shimmering mid-tone blue metallic"},
    {"name": "Gloss Midnight Blue", "value": "midnight_blue", "description": "Deep, very dark navy blue"},
    {"name": "Gloss White", "value": "white", "description": "Pure, uniform white"},
    {"name": "Gloss Sterling Silver", "value": "sterling_silver", "description": "Cool, mid-light silver"},
    {"name": "Gloss Storm Gray", "value": "storm_gray", "description": "Neutral, mid-dark gray"},
    {"name": "Gloss Anthracite", "value": "anthracite", "description": "Medium-dark gray"},
    {"name": "Gloss Charcoal Metallic", "value": "charcoal_metallic", "description": "Deep metallic gunmetal gray"},
    {"name": "Gloss Black", "value": "black", "description": "Deep, uniform gloss black"},
    {"name": "Satin Black", "value": "satin_black", "description": "Deep, uniform matte black"},
    {"name": "Satin White", "value": "satin_white", "description": "Clean, bright matte white"},
    {"name": "Satin Pearl White", "value": "pearl_white", "description": "Classic, matte white with pearlescent shimmer"},
]

RIM_COLORS = [
    {"name": "Black", "value": "#000000"},
    {"name": "White", "value": "#FFFFFF"},
    {"name": "Chrome", "value": "#E0E0E0"},
    {"name": "Gunmetal", "value": "#808080"},
    {"name": "Dark Graphite", "value": "#4A4A4A"},
    {"name": "Bronze", "value": "#CD7F32"},
    {"name": "Dark Gold", "value": "#B8860B"},
    {"name": "Red", "value": "#FF0000"},
    {"name": "Deep Blue", "value": "#0066CC"},
    {"name": "Navy Blue", "value": "#1E3A8A"},
    {"name": "Dark Burgundy", "value": "#4A1C1C"},
    {"name": "Military Green", "value": "#2D5016"},
]


def _interior_detail_line(name: str, material: str, color: str = "", stitch: str = "") -> str | None:
    material = (material or "original").strip()
    color = (color or "").strip()
    stitch = (stitch or "").strip()
    if material == "original" and not color and not stitch:
        return None
    parts = [f"{name}: material {material}"]
    if color:
        parts.append(f"color {color}")
    if stitch:
        parts.append(f"stitching {stitch}")
    return ", ".join(parts)


def _parse_part_code_values(part: str | None, part_codes: list[str] | None) -> list[str]:
    raw_values: list[str] = []
    if part:
        raw_values.append(part)
    for value in part_codes or []:
        text = (value or "").strip()
        if not text:
            continue
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, list):
                raw_values.extend(str(item) for item in parsed if item)
                continue
        raw_values.extend(item.strip() for item in text.split(",") if item.strip())

    normalized: list[str] = []
    unsupported: list[str] = []
    for value in raw_values:
        code = normalize_part_code(value)
        if not code:
            unsupported.append(value)
            continue
        if code not in normalized:
            normalized.append(code)
    if unsupported:
        raise api_error(422, "UNSUPPORTED_PART_CODE", f"Unsupported part code: {unsupported[0]}")
    if not normalized:
        raise api_error(422, "PART_REQUIRED", "part or part_codes is required")
    if "full_vehicle" in normalized:
        return ["full_vehicle"]
    return normalized


def _optional_account_id(
    authorization: str | None = Header(default=None),
    settings=Depends(get_settings),
) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise api_error(401, "INVALID_AUTH_HEADER", "Bearer token is required")
    try:
        payload = decode_access_token(token, secret=settings.jwt_secret)
    except ValueError as exc:
        raise api_error(401, "INVALID_TOKEN", str(exc)) from exc
    account_id = payload.get("sub")
    if not isinstance(account_id, str) or not account_id:
        raise api_error(401, "INVALID_TOKEN", "Invalid token payload")
    return account_id


def _service_error(exc: Exception) -> HTTPException:
    logger.exception("Direct generation failed: %s", exc)
    return HTTPException(503, "Ошибка обработки. Попробуйте ещё раз или измените параметры.")


async def _read_upload(upload: UploadFile) -> np.ndarray:
    payload = await upload.read()
    arr = np.frombuffer(payload, np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(400, "Cannot decode image")
    return image


def _save_source(image_bgr: np.ndarray, settings, suffix: str = "source") -> str:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex[:8]}_{suffix}.jpg"
    if not cv2.imwrite(str(settings.upload_dir / filename), image_bgr):
        raise HTTPException(500, "Failed to save upload")
    return f"/api/images/{filename}"


def _save_result(image_bgr: np.ndarray, settings, suffix: str) -> str:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex[:8]}_{suffix}.jpg"
    if not cv2.imwrite(str(settings.upload_dir / filename), image_bgr):
        raise HTTPException(500, "Failed to save result")
    return f"/api/images/{filename}"


def _execute(
    provider,
    settings,
    *,
    prompt: str,
    photo_urls: list[str],
    options: dict,
    suffix: str,
    db=None,
    account_id: str | None = None,
    client_id: str | None = None,
) -> dict:
    generation_id = uuid.uuid4().hex
    should_record = bool(db and account_id and client_id)
    if should_record:
        _reserve_direct_generation(
            db,
            account_id=account_id,
            client_id=client_id,
            generation_id=generation_id,
            prompt=prompt,
            photo_urls=photo_urls,
            options=options,
        )
    try:
        result = provider.execute(
            GenerationExecutionPayload(
                generation_id=generation_id,
                account_id=account_id or "direct",
                prompt=prompt,
                photo_urls=photo_urls,
                options=options,
            )
        )
    except Exception as exc:
        if should_record:
            _mark_direct_generation_failed(db, generation_id=generation_id, error_message=str(exc))
        raise _service_error(exc) from exc

    try:
        result_url = _save_result(result.image_bgr, settings, suffix)
    except Exception as exc:
        if should_record:
            _mark_direct_generation_failed(db, generation_id=generation_id, error_message=str(exc))
        raise
    response = {"result_url": result_url}

    if should_record:
        generation = _mark_direct_generation_success(db, generation_id=generation_id, result_url=result_url)
        response["generation"] = serialize_generation(generation)

    return response


def _direct_generation_params(prompt: str, options: dict) -> dict:
    intent = options.get("frontend_intent", {}) if isinstance(options, dict) else {}
    return {
        "prompt": prompt,
        "options": options,
        "modeId": intent.get("mode_id") or intent.get("modeId") or "",
        "modeLabel": intent.get("mode_label") or intent.get("modeLabel") or "",
        "actionCode": intent.get("action_code") or "",
    }


def _reserve_direct_generation(
    db,
    *,
    account_id: str,
    client_id: str,
    generation_id: str,
    prompt: str,
    photo_urls: list[str],
    options: dict,
) -> dict:
    now = datetime.now(UTC)
    params = _direct_generation_params(prompt, options)
    with db.connection() as conn:
        with conn.cursor() as cur:
            if not ClientRepository(cur).get(client_id, account_id):
                raise HTTPException(404, "Client not found")
            accounts = AccountRepository(cur)
            account = accounts.get_by_id(account_id)
            if not account:
                raise api_error(404, "ACCOUNT_NOT_FOUND", "Account not found")
            try:
                new_balance = accounts.debit_generations(account_id, 1)
            except ValueError as exc:
                code, message, status = exc.args[0]
                raise api_error(status, code, message) from exc
            BillingRepository(cur).insert_balance_log(
                {
                    "id": uuid.uuid4().hex,
                    "account_id": account_id,
                    "type": "generation_debit",
                    "amount": 1,
                    "balance_before": new_balance + 1,
                    "balance_after": new_balance,
                    "meta": json.dumps({"generation_id": generation_id, "source": "direct_generation"}),
                    "delta": -1,
                    "reason": "generation_create",
                    "created_at": now,
                }
            )
            return GenerationRepository(cur).create(
                {
                    "id": generation_id,
                    "account_id": account_id,
                    "client_id": client_id,
                    "photo_urls": json.dumps(photo_urls),
                    "prompt": prompt,
                    "params": json.dumps(params),
                    "result_url": None,
                    "thumbnail_url": None,
                    "status": "processing",
                    "error_code": None,
                    "error_message": None,
                    "retry_of": None,
                    "attempts": 1,
                    "created_at": now,
                    "updated_at": now,
                    "completed_at": None,
                }
            )


def _mark_direct_generation_success(db, *, generation_id: str, result_url: str) -> dict:
    now = datetime.now(UTC)
    with db.connection() as conn:
        with conn.cursor() as cur:
            return GenerationRepository(cur).update_status(
                generation_id,
                "success",
                result_url,
                result_url,
                None,
                None,
                now,
                now,
            )


def _mark_direct_generation_failed(db, *, generation_id: str, error_message: str) -> dict | None:
    now = datetime.now(UTC)
    with db.connection() as conn:
        with conn.cursor() as cur:
            generation = GenerationRepository(cur).get(generation_id)
            if not generation:
                return None
            return GenerationRepository(cur).update_status(
                generation_id,
                "failed",
                generation.get("result_url"),
                generation.get("thumbnail_url"),
                "GENERATION_FAILED",
                error_message[:1000],
                now,
                now,
            )


@router.post("/api/wrap")
async def wrap(
    file: UploadFile = File(...),
    color_name: str = Form(...),
    color_description: str = Form(""),
    finish_name: str = Form("Gloss"),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "wrap_source")
    prompt = build_palette_paint_prompt(["full_vehicle"], color_description or color_name, finish_name)
    options = {
        "paint": {"finish": finish_name},
        "frontend_intent": {"action_code": "change_color_palette", "mode_id": "wrap", "mode_label": "Плёнка", "part_codes": ["full_vehicle"], "color_hex": color_name},
    }
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url], options=options, suffix="wrap", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/wrap/custom")
async def wrap_custom(
    file: UploadFile = File(...),
    color_hex: str = Form(...),
    finish_name: str = Form("Gloss"),
    include_mirrors: str = Form("0"),
    include_rockers: str = Form("0"),
    mirror_hex: str = Form(""),
    rocker_hex: str = Form(""),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "wrap_custom_source")
    prompt = build_palette_paint_prompt(["full_vehicle"], color_hex, finish_name)
    extras = []
    if include_mirrors == "1":
        extras.append("also apply the body wrap color to both side mirror housings")
    elif include_mirrors == "2" and mirror_hex:
        extras.append(f"paint both side mirror housings {mirror_hex}")
    if include_rockers == "1":
        extras.append("also apply the body wrap color to rocker panels and side sills")
    elif include_rockers == "2" and rocker_hex:
        extras.append(f"paint rocker panels and side sills {rocker_hex}")
    if extras:
        prompt = f"{prompt} Additional constraints: {'; '.join(extras)}."
    options = {
        "paint": {"finish": finish_name},
        "frontend_intent": {"action_code": "change_color_palette", "mode_id": "wrap", "mode_label": "Плёнка", "part_codes": ["full_vehicle"], "color_hex": color_hex},
    }
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url], options=options, suffix="wrap_custom", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/blackout")
async def blackout(
    file: UploadFile = File(...),
    target: str = Form(...),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, f"blackout_{target}_source")
    prompt = build_blackout_prompt(target)
    options = {"blackout": {"target": target}, "frontend_intent": {"action_code": "blackout", "mode_id": "blackout", "mode_label": "Антихром", "part_code": target, "part_codes": [target]}}
    provider = Flux2ExecutionProvider(settings) if target == "all" else Flux2ExecutionProvider(settings)
    return _execute(provider, settings, prompt=prompt, photo_urls=[source_url], options=options, suffix=f"blackout_{target}", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/rims")
async def rims(
    file: UploadFile = File(...),
    color_name: str = Form(...),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "rims_source")
    prompt = f"Change ONLY all visible wheel rims to {color_name}. Keep tires, body, brakes, and background unchanged."
    options = {"frontend_intent": {"action_code": "replace_part", "mode_id": "wheels", "mode_label": "Замена колёс", "part_code": "rims", "part_codes": ["rims"], "color_name": color_name}}
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url], options=options, suffix="rims", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/tint")
async def tint(
    file: UploadFile = File(...),
    side_vlt: int | None = Form(None),
    windshield_vlt: int | None = Form(None),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "tint_source")
    prompt = build_tint_prompt(side_vlt, windshield_vlt)
    options = {
        "tint": {"side_vlt": side_vlt, "windshield_vlt": windshield_vlt},
        "frontend_intent": {"action_code": "tint_windows", "mode_id": "tint", "mode_label": "Тонировка", "part_codes": ["windows"]},
    }
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url], options=options, suffix="tint", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/parts")
async def parts(
    file: UploadFile = File(...),
    part: str | None = Form(None),
    part_codes: list[str] | None = Form(None),
    custom_text: str = Form(""),
    ref_file: UploadFile | None = File(None),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    normalized_parts = _parse_part_code_values(part, part_codes)
    source_url = _save_source(await _read_upload(file), settings, "parts_source")
    photo_urls = [source_url]
    if ref_file and ref_file.filename:
        photo_urls.append(_save_source(await _read_upload(ref_file), settings, "parts_reference"))
    prompt = build_replace_prompt(normalized_parts) + (f" {custom_text}" if custom_text.strip() else "")
    options = {
        "frontend_intent": {
            "action_code": "replace_part",
            "mode_id": "parts",
            "mode_label": "Замена деталей",
            "part_code": normalized_parts[0],
            "part_codes": normalized_parts,
        }
    }
    provider = (
        Flux2ExecutionProvider(settings)
        if len(photo_urls) > 1 and any(part_code in {"wheel", "rims", "front_bumper"} for part_code in normalized_parts)
        else Flux2ExecutionProvider(settings)
    )
    return _execute(provider, settings, prompt=prompt, photo_urls=photo_urls, options=options, suffix="parts", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/reangle")
async def reangle(
    file: UploadFile = File(...),
    view: str = Form(""),
    lighting: str = Form(""),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "reangle_source")
    prompt = f"Change the car view to {view}." if view else f"Change the scene lighting to {lighting}."
    options = {"frontend_intent": {"action_code": "replace_part", "mode_id": "reangle", "mode_label": "Ракурс / свет", "part_code": "reangle", "part_codes": ["reangle"]}}
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url, source_url], options=options, suffix=f"reangle_{view or lighting}", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/interior")
async def interior(
    file: UploadFile = File(...),
    element: str = Form("all"),
    material: str = Form("original"),
    stitch_color: str = Form(""),
    color_hex: str = Form(""),
    include_wheel: str = Form("0"),
    include_dash: str = Form("0"),
    include_shifter: str = Form("0"),
    door_soft_mat: str = Form("original"),
    door_soft_color: str = Form(""),
    door_soft_stitch: str = Form(""),
    door_hard_mat: str = Form("original"),
    door_hard_color: str = Form(""),
    seat_center_mat: str = Form("original"),
    seat_center_color: str = Form(""),
    seat_center_stitch: str = Form(""),
    seat_bolster_mat: str = Form("original"),
    seat_bolster_color: str = Form(""),
    seat_bolster_stitch: str = Form(""),
    custom_text: str = Form(""),
    ref_file: UploadFile | None = File(None),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "interior_source")
    photo_urls = [source_url]
    if ref_file and ref_file.filename:
        photo_urls.append(_save_source(await _read_upload(ref_file), settings, "interior_reference"))
    detail_lines = []
    if element in {"doors", "all"}:
        detail_lines.extend(
            line
            for line in [
                _interior_detail_line("door soft upholstery", door_soft_mat, door_soft_color, door_soft_stitch),
                _interior_detail_line("door hard trim/plastic", door_hard_mat, door_hard_color),
            ]
            if line
        )
    if element in {"seats", "all"}:
        detail_lines.extend(
            line
            for line in [
                _interior_detail_line("seat center inserts", seat_center_mat, seat_center_color, seat_center_stitch),
                _interior_detail_line("seat side bolsters", seat_bolster_mat, seat_bolster_color, seat_bolster_stitch),
            ]
            if line
        )
    if detail_lines:
        custom_text = " ".join([custom_text.strip(), "Detailed selected-zone instructions: " + "; ".join(detail_lines)]).strip()
    prompt = build_interior_prompt(
        element=element,
        material=material,
        color_hex=color_hex,
        stitch_color=stitch_color,
        custom_text=custom_text,
        include_wheel=include_wheel == "1",
        include_dash=include_dash == "1",
        include_shifter=include_shifter == "1",
    )
    interior_options = {
        "element": element,
        "material": material,
        "stitch_color": stitch_color,
        "color_hex": color_hex,
        "include_wheel": include_wheel == "1",
        "include_dash": include_dash == "1",
        "include_shifter": include_shifter == "1",
        "door_soft_mat": door_soft_mat,
        "door_soft_color": door_soft_color,
        "door_soft_stitch": door_soft_stitch,
        "door_hard_mat": door_hard_mat,
        "door_hard_color": door_hard_color,
        "seat_center_mat": seat_center_mat,
        "seat_center_color": seat_center_color,
        "seat_center_stitch": seat_center_stitch,
        "seat_bolster_mat": seat_bolster_mat,
        "seat_bolster_color": seat_bolster_color,
        "seat_bolster_stitch": seat_bolster_stitch,
    }
    options = {
        "interior": interior_options,
        "frontend_intent": {
            "action_code": "interior_edit",
            "mode_id": "interior",
            "mode_label": "Салон",
            "part_code": element,
            "part_codes": [element],
        },
    }
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=photo_urls, options=options, suffix="interior", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/enhance")
async def enhance(
    file: UploadFile = File(...),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "enhance_source")
    prompt = "Enhance image quality. Fix artifacts and improve realism. Do NOT change objects, colors, shapes, or composition."
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url], options={"frontend_intent": {"action_code": "enhance", "mode_id": "enhance", "mode_label": "Качество"}}, suffix="enhanced", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/pattern")
async def pattern(
    file: UploadFile = File(...),
    pattern_file: UploadFile = File(...),
    description: str = Form(""),
    pattern_color: str = Form(""),
    finish_name: str = Form("Gloss"),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "pattern_source")
    reference_url = _save_source(await _read_upload(pattern_file), settings, "pattern_reference")
    prompt = (
        f"IMAGE 1 is the car. IMAGE 2 is the texture/pattern reference. Wrap the entire car body with "
        f"the pattern from IMAGE 2. Finish: {finish_name}. "
        f"{'Pattern color: ' + pattern_color + '. ' if pattern_color else ''}"
        f"{description}"
    ).strip()
    return _execute(Flux2ExecutionProvider(settings), settings, prompt=prompt, photo_urls=[source_url, reference_url], options={"frontend_intent": {"action_code": "change_color_reference", "mode_id": "wrap", "mode_label": "Плёнка по референсу"}}, suffix="pattern", db=db, account_id=account_id, client_id=x_client_id)


@router.post("/api/wheels")
async def wheels(
    file: UploadFile = File(...),
    ref_file: UploadFile | None = File(None),
    finish: str = Form("GLOSS"),
    wheel_size: str = Form("MEDIUM"),
    fitment: str = Form("stock"),
    caliper_color: str = Form("#B7B7B7"),
    custom_prompt: str = Form(""),
    x_client_id: str | None = Header(default=None),
    account_id: str | None = Depends(_optional_account_id),
    db=Depends(get_db),
    settings=Depends(get_settings),
):
    source_url = _save_source(await _read_upload(file), settings, "wheels_source")
    photo_urls = [source_url]
    if ref_file and ref_file.filename:
        photo_urls.append(_save_source(await _read_upload(ref_file), settings, "wheels_reference"))
    if len(photo_urls) > 1:
        prompt = (
            "TASK: Replace ALL wheels visible on this car with the design shown in the REFERENCE IMAGE. "
            "The reference image is the single source of truth - copy it with zero creative interpretation.\n\n"
            "COPY RULES (strict, no exceptions):\n"
            "1. Spoke count: reproduce the exact number of spokes from the reference.\n"
            "2. Spoke geometry: copy the exact shape, width, taper, depth, and any milled/grooved details.\n"
            "3. Face finish and color: match gloss level and color tone exactly.\n"
            "4. Barrel/lip: match color, width, and finish of the outer lip exactly.\n"
            "5. Hub: copy center hub size, bore, and any center cap.\n"
            "6. Hardware: reproduce any beadlock bolts, rivets, or barrel seam lines.\n\n"
            "PRESERVE (do NOT change):\n"
            "- Car body, paint, stance, perspective, camera angle\n"
            "- Background, lighting direction, shadows on the ground\n"
            "- Brake calipers behind wheels (if visible)\n\n"
            "OUTPUT: Photorealistic result. The replaced wheels must be indistinguishable from the reference."
        )
    else:
        prompt = build_wheelswap_prompt(finish, wheel_size, fitment, caliper_color, custom_prompt)
    provider = Flux2ExecutionProvider(settings) if len(photo_urls) > 1 else Flux2ExecutionProvider(settings)
    options = {"frontend_intent": {"action_code": "replace_part", "mode_id": "wheels", "mode_label": "Замена колёс", "part_code": "rims", "part_codes": ["rims"]}}
    return _execute(provider, settings, prompt=prompt, photo_urls=photo_urls, options=options, suffix="wheels", db=db, account_id=account_id, client_id=x_client_id)


@router.get("/api/wrap/colors")
def wrap_colors():
    return {"colors": WRAP_COLORS}


@router.get("/api/rims/colors")
def rim_colors():
    return {"colors": RIM_COLORS}


@router.get("/api/wheels/options")
def wheels_options():
    return {"fitment": ["stock", "lowered", "lifted", "slammed"], "finish": ["GLOSS", "MATTE", "SATIN", "CHROME"], "wheel_size": ["SMALL", "MEDIUM", "LARGE"]}


@router.get("/api/reangle/options")
def reangle_options():
    return {"views": ["front", "front_3q", "side", "rear_3q", "rear"], "lighting": ["shadow", "sunrise", "rain", "night", "midday"]}
