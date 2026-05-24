"""
car-restyler — FastAPI backend.

Все генерации выполняются локальным движком FLUX.2 Dev, маски берутся
у локального YOLOv11n-seg. Веса обоих модулей подгружаются с диска
один раз при старте процесса (см. on_startup) и держатся в памяти.
"""

import logging
import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent.parent / ".env")

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import flux_engine as engine
from . import prompts as P
from . import yolo_segmenter as seg

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

UPLOAD_DIR = Path(__file__).parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

app = FastAPI(title="Car Restyler", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.on_event("startup")
def _bootstrap_models() -> None:
    """Загружаем веса FLUX.2 Dev и YOLOv11n-seg один раз на старте."""
    engine.bootstrap()
    seg.get_segmenter()
    logger.info("models bootstrapped: FLUX.2 Dev + YOLOv11n-seg ready")


# ── Utils ─────────────────────────────────────────────────────────────────────


def _service_error(e: Exception) -> HTTPException:
    msg = str(e)
    neutral = (
        "did not return a result" in msg.lower()
        or "rejected" in msg.lower()
        or "no image" in msg.lower()
    )
    user_msg = msg if neutral else "Ошибка обработки. Попробуйте ещё раз или измените параметры."
    return HTTPException(503, user_msg)


def _read_upload(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Cannot decode image")
    return img


def _save_result(image_bgr: np.ndarray, name: str) -> str:
    path = UPLOAD_DIR / name
    cv2.imwrite(str(path), image_bgr)
    return f"/api/images/{name}"


# ── Routes ────────────────────────────────────────────────────────────────────


@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "flux_ready": engine.get_engine().is_ready,
        "yolo_ready": seg.get_segmenter().is_ready,
    }


@app.get("/api/images/{filename}")
def get_image(filename: str):
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(str(path))


# ── Pattern wrap ──────────────────────────────────────────────────────────────


@app.post("/api/pattern")
async def pattern_wrap(
    file: UploadFile = File(...),
    pattern_file: UploadFile = File(...),
    description: str = Form(""),
    pattern_color: str = Form(""),
    finish_name: str = Form("Gloss"),
):
    img = _read_upload(await file.read())
    pat_img = _read_upload(await pattern_file.read())

    pat_desc = engine.describe_image(pat_img, subject="texture/pattern")

    finish_lower = finish_name.lower()
    finish_desc = {
        "gloss": "high-gloss vinyl wrap",
        "matte": "matte vinyl wrap",
    }.get(finish_lower, "satin vinyl wrap")

    color_instruction = (
        f"Apply the pattern in this color: {pattern_color}."
        if pattern_color else
        "Use the original colors of the pattern as shown in the reference."
    )

    prompt = (
        f"Wrap the entire car body with a {finish_desc} using the supplied pattern.\n"
        f"Pattern descriptor: {pat_desc}\n"
        f"{color_instruction}\n"
        f"{'Additional: ' + description if description else ''}"
    ).strip()

    logger.info("pattern -> finish=%s color=%r prompt_len=%d", finish_name, pattern_color, len(prompt))
    try:
        result = engine.apply_pattern(img, pat_img, prompt)
    except Exception as e:
        logger.exception("pattern failed")
        raise _service_error(e)
    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_pattern.jpg")}


# ── Wrap (full color change) ──────────────────────────────────────────────────


@app.post("/api/wrap")
async def wrap(
    file: UploadFile = File(...),
    color_name: str = Form(...),
    color_description: str = Form(""),
    finish_name: str = Form("Gloss"),
):
    import re
    img = _read_upload(await file.read())

    base_name = re.sub(r'^(Gloss|Matte|Satin|Vibrant Gloss)\s+', '', color_name, flags=re.IGNORECASE).strip()
    display_name = f"{finish_name} {base_name}"

    preset = next((c for c in P.WRAP_COLORS if c["name"].lower() == color_name.lower()), None)
    if preset:
        color_value = preset["value"]
        if not color_description:
            color_description = preset["description"]
    else:
        color_value = base_name.lower().replace(" ", "_").replace("#", "")
        if not color_description:
            color_description = display_name

    wrap_description = P.get_wrap_prompt_simple(display_name, color_description, finish_name)
    logger.info("wrap display=%s value=%s finish=%s prompt_len=%d", display_name, color_value, finish_name, len(wrap_description))

    try:
        result = engine.generate_wrap(img, display_name, color_value, wrap_description, finish_name)
    except Exception as e:
        logger.exception("wrap failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_wrap.jpg")}


@app.post("/api/wrap/custom")
async def wrap_custom(
    file: UploadFile = File(...),
    color_hex: str = Form(...),
    finish_name: str = Form("Gloss"),
    include_mirrors: str = Form("0"),
    include_rockers: str = Form("0"),
    mirror_hex: str = Form(""),
    rocker_hex: str = Form(""),
):
    img = _read_upload(await file.read())
    parts = seg.segment(img)
    body_mask = seg.get_body_mask(img, parts) if parts else None

    finish_lower = finish_name.lower()
    bgr = engine._resolve_color(color_hex, hint_hex=color_hex)
    out = engine._apply_color_to_mask(img, body_mask, bgr, finish=finish_lower)

    if include_mirrors == "1":
        m = seg.merge_masks(parts, ["left_mirror", "right_mirror"])
        if m is not None:
            out = engine._apply_color_to_mask(out, m, bgr, finish=finish_lower)
    elif include_mirrors == "2" and mirror_hex:
        m = seg.merge_masks(parts, ["left_mirror", "right_mirror"])
        if m is not None:
            out = engine._apply_color_to_mask(
                out, m, engine._resolve_color(mirror_hex, hint_hex=mirror_hex), finish=finish_lower
            )

    if include_rockers == "1":
        m = seg.merge_masks(parts, ["rocker_panel"])
        if m is not None:
            out = engine._apply_color_to_mask(out, m, bgr, finish=finish_lower)
    elif include_rockers == "2" and rocker_hex:
        m = seg.merge_masks(parts, ["rocker_panel"])
        if m is not None:
            out = engine._apply_color_to_mask(
                out, m, engine._resolve_color(rocker_hex, hint_hex=rocker_hex), finish=finish_lower
            )

    out = engine._enhance_image(out)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(out, f"{uid}_wrap_custom.jpg")}


@app.get("/api/wrap/colors")
def wrap_colors():
    return {"colors": P.WRAP_COLORS}


# ── Blackout / Chrome delete ──────────────────────────────────────────────────


@app.post("/api/blackout")
async def blackout_route(
    file: UploadFile = File(...),
    target: str = Form(...),
):
    img = _read_upload(await file.read())
    try:
        result = engine.blackout(img, target)
    except Exception as e:
        logger.exception("blackout failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_blackout_{target}.jpg")}


# ── Rims ──────────────────────────────────────────────────────────────────────


@app.post("/api/rims")
async def rims(
    file: UploadFile = File(...),
    color_name: str = Form(...),
):
    img = _read_upload(await file.read())
    try:
        result = engine.rims_color(img, color_name)
    except Exception as e:
        logger.exception("rims failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_rims.jpg")}


@app.get("/api/rims/colors")
def rim_colors():
    return {"colors": P.RIM_COLORS}


# ── Tint ──────────────────────────────────────────────────────────────────────


@app.post("/api/tint")
async def tint(
    file: UploadFile = File(...),
    side_vlt: Optional[int] = Form(None),
    windshield_vlt: Optional[int] = Form(None),
):
    img = _read_upload(await file.read())
    try:
        result = engine.tint(img, side_vlt, windshield_vlt)
    except Exception as e:
        logger.exception("tint failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_tint.jpg")}


# ── Reangle / Lighting ────────────────────────────────────────────────────────


@app.post("/api/reangle")
async def reangle(
    file: UploadFile = File(...),
    view: str = Form(""),
    lighting: str = Form(""),
):
    if not view and not lighting:
        raise HTTPException(400, "Provide view or lighting")

    img = _read_upload(await file.read())

    if view and view in P.REANGLE_VIEWS:
        angle_prompt = P.get_reangle_prompt(view=view)
    elif lighting and lighting in P.REANGLE_LIGHTING:
        angle_prompt = P.get_reangle_prompt(lighting=lighting)
    else:
        raise HTTPException(400, f"Unknown view/lighting. Views: {list(P.REANGLE_VIEWS)}, Lighting: {list(P.REANGLE_LIGHTING)}")

    try:
        result = engine.reangle(img, angle_prompt)
    except Exception as e:
        logger.exception("reangle failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    suffix = view or lighting
    return {"result_url": _save_result(result, f"{uid}_reangle_{suffix}.jpg")}


@app.get("/api/reangle/options")
def reangle_options():
    return {
        "views": list(P.REANGLE_VIEWS.keys()),
        "lighting": list(P.REANGLE_LIGHTING.keys()),
    }


# ── Parts / replacement ───────────────────────────────────────────────────────


@app.post("/api/parts")
async def parts_replace(
    file: UploadFile = File(...),
    part: str = Form(...),
    custom_text: str = Form(""),
    ref_file: Optional[UploadFile] = File(None),
):
    img = _read_upload(await file.read())
    has_ref = ref_file and ref_file.filename
    ref_img = _read_upload(await ref_file.read()) if has_ref else None

    if has_ref and ref_img is not None:
        label = part.replace("_", " ")
        ref_desc = engine.describe_image(ref_img, subject=label)
        prompt = (
            f"Replace ONLY the {label} on the car using the reference shape.\n"
            f"Reference descriptor: {ref_desc}\n"
            f"Match the car body color where applicable. Photorealistic result, no other changes."
        )
    else:
        prompt = P.get_parts_prompt(part, custom_text, has_ref=False)

    try:
        if has_ref and ref_img is not None and part in ("rims", "wheels_free"):
            result = engine.edit_inpaint(img, None, prompt, reference=ref_img, max_side=1024)
        elif has_ref and ref_img is not None:
            result = engine.reangle(img, prompt, reference_bgr=ref_img)
        else:
            result = engine.replace_part_generate(img, prompt, target_color=part, finish="custom")
    except Exception as e:
        logger.exception("parts failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_parts.jpg")}


# ── Wheel Swap (через локальный YOLOv11n-seg) ────────────────────────────────


@app.get("/api/wheels/options")
def wheels_options():
    return {
        "fitment":    list(P.WHEELBLEND_FITMENT.keys()),
        "finish":     list(P.WHEELBLEND_FINISH.keys()),
        "wheel_size": list(P.WHEELBLEND_WHEEL_SIZE.keys()),
    }


@app.post("/api/wheels")
async def wheel_swap(
    file: UploadFile = File(...),
    ref_file: Optional[UploadFile] = File(None),
    finish: str = Form("GLOSS"),
    wheel_size: str = Form("MEDIUM"),
    fitment: str = Form("stock"),
    caliper_color: str = Form("#B7B7B7"),
    custom_prompt: str = Form(""),
):
    """
    Замена дисков:
      1. YOLOv11n-seg → маски колёс
      2. Промпт-конструктор P.get_wheelswap_prompt
      3. Локальный FLUX.2 Dev → композит
    """
    car_img = _read_upload(await file.read())

    parts = seg.segment(car_img)
    wheel_mask = seg.merge_masks(parts, ["wheel"])
    wheel_count = sum(1 for p in parts if p["part"] == "wheel")
    if wheel_mask is None:
        wheel_mask = np.zeros(car_img.shape[:2], dtype=np.uint8)
    logger.info("wheel_swap: YOLOv11n-seg matched %d wheel regions", wheel_count)

    has_ref = ref_file is not None and ref_file.filename
    ref_img = _read_upload(await ref_file.read()) if has_ref else None

    if has_ref and ref_img is not None:
        wheel_desc = engine.describe_image(ref_img, subject="wheel rim")
        prompt = (
            "Replace ALL wheels visible on this car with the design from the reference rim.\n"
            f"Reference descriptor: {wheel_desc}\n"
            "Preserve car body, calipers, lighting and background. Photorealistic result."
        )
    else:
        prompt = P.get_wheelswap_prompt(finish, wheel_size, fitment, caliper_color, custom_prompt)

    logger.info("wheel_swap: finish=%s size=%s fitment=%s wheels=%d has_ref=%s prompt_len=%d",
                finish, wheel_size, fitment, wheel_count, has_ref, len(prompt))

    try:
        if has_ref and ref_img is not None:
            result_img = engine.edit_inpaint(car_img, wheel_mask, prompt, reference=ref_img, max_side=1024)
        else:
            result_img = engine.edit_inpaint(car_img, wheel_mask, prompt)
    except Exception as e:
        logger.exception("wheel_swap: generation failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {
        "result_url": _save_result(result_img, f"{uid}_wheels.jpg"),
        "wheels_found": wheel_count,
        "mask_coverage": int(wheel_mask.sum() / 255),
    }


@app.post("/api/enhance")
async def enhance(file: UploadFile = File(...)):
    img = _read_upload(await file.read())
    prompt = "Enhance technical quality, sharpen edges, fix compositing seams. No semantic changes."
    logger.info("enhance -> img=%dx%d", img.shape[1], img.shape[0])
    try:
        result = engine.edit_inpaint(img, None, prompt)
    except Exception as e:
        logger.exception("enhance failed")
        raise _service_error(e)
    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_enhanced.jpg")}


@app.post("/api/interior")
async def interior_edit(
    file: UploadFile = File(...),
    element: str = Form(...),
    material: str = Form(...),
    stitch_color: str = Form(""),
    color_hex: str = Form(""),
    include_wheel: str = Form("0"),
    include_dash: str = Form("0"),
    include_shifter: str = Form("0"),
    door_soft_mat: str = Form(""),
    door_soft_color: str = Form(""),
    door_soft_stitch: str = Form(""),
    door_hard_mat: str = Form(""),
    door_hard_color: str = Form(""),
    seat_center_mat: str = Form(""),
    seat_center_color: str = Form(""),
    seat_center_stitch: str = Form(""),
    seat_bolster_mat: str = Form(""),
    seat_bolster_color: str = Form(""),
    seat_bolster_stitch: str = Form(""),
    custom_text: str = Form(""),
    ref_file: Optional[UploadFile] = File(None),
):
    img = _read_upload(await file.read())
    has_ref = ref_file and ref_file.filename
    ref_img = _read_upload(await ref_file.read()) if has_ref else None

    ref_desc = ""
    if has_ref and ref_img is not None and element != "wheel":
        subject = P.INTERIOR_ELEMENT_LABELS.get(element, element)
        ref_desc = engine.describe_image(ref_img, subject=subject)

    door_zones = None
    if element in ("doors", "all") and door_soft_mat:
        door_zones = {
            "soft": {"mat": door_soft_mat, "color": door_soft_color, "stitch": door_soft_stitch},
            "hard": {"mat": door_hard_mat, "color": door_hard_color},
        }
    seat_zones = None
    if element in ("seats", "all") and seat_center_mat:
        seat_zones = {
            "center":  {"mat": seat_center_mat,  "color": seat_center_color,  "stitch": seat_center_stitch},
            "bolster": {"mat": seat_bolster_mat, "color": seat_bolster_color, "stitch": seat_bolster_stitch},
        }

    prompt = P.get_interior_prompt(element, material, stitch_color, ref_desc, custom_text, color_hex,
                                    include_wheel=(include_wheel == "1"),
                                    include_dash=(include_dash == "1"),
                                    include_shifter=(include_shifter == "1"),
                                    door_zones=door_zones,
                                    seat_zones=seat_zones)
    logger.info("interior: element=%s material=%s color=%s wheel=%s dash=%s has_ref=%s",
                element, material, color_hex or "none", include_wheel, include_dash, has_ref)

    try:
        result = engine.edit_inpaint(img, None, prompt, reference=ref_img)
    except Exception as e:
        logger.exception("interior failed")
        raise _service_error(e)

    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_interior.jpg")}


@app.post("/api/custom")
async def custom_edit(
    file: UploadFile = File(...),
    instruction: str = Form(...),
    endpoint: str = Form(""),
    ref_file: Optional[UploadFile] = File(None),
):
    img = _read_upload(await file.read())
    has_ref = ref_file and ref_file.filename
    ref_img = _read_upload(await ref_file.read()) if has_ref else None
    try:
        result = engine.custom_edit(img, instruction, ref_image=ref_img)
    except Exception as e:
        logger.exception("custom_edit failed")
        raise _service_error(e)
    uid = uuid.uuid4().hex[:8]
    return {"result_url": _save_result(result, f"{uid}_custom.jpg")}
