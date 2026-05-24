"""Legacy demo routes kept under /legacy for compatibility tests only."""
import uuid

import cv2
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.core.config import get_settings
from app.processor import apply_gradient_wrap, create_mask_index_map, create_overlay, recolor_segment
from app.services.segmentation_runtime import build_body_mask, build_segmenter

router = APIRouter(tags=["restyle"])

settings = get_settings()
settings.upload_dir.mkdir(exist_ok=True)

_cache: dict = {}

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

@router.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    image_id = uuid.uuid4().hex[:8]
    ext = file.filename.rsplit(".", 1)[-1] if "." in file.filename else "jpg"
    filename = f"{image_id}.{ext}"
    save_path = settings.upload_dir / filename

    content = await file.read()
    with open(save_path, "wb") as file_handle:
        file_handle.write(content)

    return {"image_id": image_id, "filename": filename}


@router.post("/api/segment/{image_id}")
async def segment_image(image_id: str):
    files = list(settings.upload_dir.glob(f"{image_id}.*"))
    files = [item for item in files if not item.stem.endswith(("_overlay", "_maskmap", "_result"))]
    if not files:
        raise HTTPException(404, "Image not found")

    image_path = str(files[0])
    image = cv2.imread(image_path)
    if image is None:
        raise HTTPException(400, "Cannot read image")

    h, w = image.shape[:2]
    seg = build_segmenter(settings)
    masks, _ = seg.segment(image_path)
    if not masks:
        raise HTTPException(422, "No segments detected")

    masks = masks[:20]

    overlay = create_overlay(image, masks, COLORS)
    overlay_path = settings.upload_dir / f"{image_id}_overlay.png"
    cv2.imwrite(str(overlay_path), overlay)

    mask_map = create_mask_index_map(masks, (h, w))
    maskmap_path = settings.upload_dir / f"{image_id}_maskmap.png"
    cv2.imwrite(str(maskmap_path), mask_map)
    body_mask = build_body_mask(seg, masks, (h, w))

    _cache[image_id] = {
        "masks": {
            **({0: body_mask} if body_mask.any() else {}),
            **{index + 1: mask["mask"] for index, mask in enumerate(masks)},
        },
        "original_path": image_path,
    }

    segments = []
    for index, mask in enumerate(masks):
        color = COLORS[index % len(COLORS)]
        segments.append(
            {
                "id": index + 1,
                "label": mask["label"],
                "area": mask["area"],
                "bbox": mask["bbox"],
                "center": mask["center"],
                "color": f"rgb({color[2]},{color[1]},{color[0]})",
            }
        )

    return {
        "image_id": image_id,
        "segments": segments,
        "has_body_mask": bool(body_mask.any()),
        "overlay_url": f"/api/images/{image_id}_overlay.png",
        "mask_map_url": f"/api/images/{image_id}_maskmap.png",
        "original_url": f"/api/images/{files[0].name}",
    }


class RecolorRequest(BaseModel):
    image_id: str
    segment_id: int
    color: list[int]


@router.post("/api/recolor")
async def recolor(req: RecolorRequest):
    if req.image_id not in _cache:
        raise HTTPException(400, "Run segmentation first")

    cache = _cache[req.image_id]
    if req.segment_id not in cache["masks"]:
        raise HTTPException(400, f"Segment {req.segment_id} not found")

    image = cv2.imread(cache["original_path"])
    mask = cache["masks"][req.segment_id]
    h, w = image.shape[:2]
    if mask.shape[:2] != (h, w):
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)

    result = recolor_segment(image, mask, req.color)
    result_filename = f"{req.image_id}_result.png"
    cv2.imwrite(str(settings.upload_dir / result_filename), result)
    return {"result_url": f"/api/images/{result_filename}"}


class MultiRecolorRequest(BaseModel):
    image_id: str
    changes: list[dict]


@router.post("/api/recolor_multi")
async def recolor_multi(req: MultiRecolorRequest):
    if req.image_id not in _cache:
        raise HTTPException(400, "Run segmentation first")

    cache = _cache[req.image_id]
    image = cv2.imread(cache["original_path"])
    h, w = image.shape[:2]

    for change in req.changes:
        seg_id = change["segment_id"]
        color = change["color"]
        if seg_id not in cache["masks"]:
            continue
        mask = cache["masks"][seg_id]
        if mask.shape[:2] != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
        image = recolor_segment(image, mask, color)

    result_filename = f"{req.image_id}_result.png"
    cv2.imwrite(str(settings.upload_dir / result_filename), image)
    return {"result_url": f"/api/images/{result_filename}"}


class GradientWrapRequest(BaseModel):
    image_id: str
    segment_id: int
    color1: list[int]
    color2: list[int]
    direction: str = "horizontal"


@router.post("/api/gradient")
async def gradient_wrap(req: GradientWrapRequest):
    if req.image_id not in _cache:
        raise HTTPException(400, "Run segmentation first")

    cache = _cache[req.image_id]
    if req.segment_id not in cache["masks"]:
        raise HTTPException(400, f"Segment {req.segment_id} not found")

    image = cv2.imread(cache["original_path"])
    mask = cache["masks"][req.segment_id]
    h, w = image.shape[:2]
    if mask.shape[:2] != (h, w):
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)

    result = apply_gradient_wrap(image, mask, req.color1, req.color2, req.direction)
    result_filename = f"{req.image_id}_result.png"
    cv2.imwrite(str(settings.upload_dir / result_filename), result)
    return {"result_url": f"/api/images/{result_filename}"}


class GenerateRequest(BaseModel):
    image_id: str
    segment_id: int
    prompt: str
    seed: int | None = None


@router.post("/api/generate")
async def generate(req: GenerateRequest):
    from app.generator import generate_with_prompt

    if req.image_id not in _cache:
        raise HTTPException(400, "Run segmentation first")

    cache = _cache[req.image_id]
    if req.segment_id not in cache["masks"]:
        raise HTTPException(400, f"Segment {req.segment_id} not found")
    if not req.prompt.strip():
        raise HTTPException(400, "Prompt cannot be empty")

    image = cv2.imread(cache["original_path"])
    mask = cache["masks"][req.segment_id]
    h, w = image.shape[:2]
    if mask.shape[:2] != (h, w):
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)

    try:
        result = generate_with_prompt(image, mask, req.prompt, seed=req.seed)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc

    result_filename = f"{req.image_id}_result.png"
    cv2.imwrite(str(settings.upload_dir / result_filename), result)
    return {"result_url": f"/api/images/{result_filename}"}
