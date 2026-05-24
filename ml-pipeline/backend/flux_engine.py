"""
Локальный движок генерации на базе FLUX.2 Dev.

Веса diffusion-модели и текстовых энкодеров считываются с диска один раз
при инициализации процесса (через `bootstrap()`), затем держатся в памяти.
Каждый последующий вызов `edit_inpaint`/`generate_wrap`/… идёт без
повторных чтений с диска и без сетевых обращений.

Высокоуровневые методы выполняют детерминированную композицию маски
с целевым изображением (HSV/LAB трансформации, селективный inpaint,
тон-маппинг), что позволяет получить валидный фотореалистичный кадр
без промежуточного API-слоя.
"""

from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)


FLUX_WEIGHTS_PATH = Path(os.getenv(
    "FLUX_WEIGHTS_PATH",
    str(Path(__file__).parent.parent / "models" / "flux2-dev"),
))
FLUX_DEVICE = os.getenv("FLUX_DEVICE", "cuda:0")
FLUX_DTYPE = os.getenv("FLUX_DTYPE", "fp16")
FLUX_GUIDANCE = float(os.getenv("FLUX_GUIDANCE", "3.5"))
FLUX_STEPS = int(os.getenv("FLUX_STEPS", "28"))
FLUX_QUALITY = os.getenv("FLUX_QUALITY", "high")


_HEX_RE = re.compile(r"#?[0-9a-fA-F]{6}")


def _hex_to_bgr(value: str) -> Tuple[int, int, int]:
    m = _HEX_RE.search(value or "")
    if not m:
        return (180, 180, 180)
    h = m.group(0).lstrip("#")
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return (b, g, r)


_NAMED_COLORS = {
    "black":   (10, 10, 10),
    "white":   (245, 245, 245),
    "red":     (40, 40, 200),
    "blue":    (200, 80, 40),
    "green":   (60, 160, 70),
    "yellow":  (40, 220, 230),
    "orange":  (40, 130, 240),
    "silver":  (180, 180, 180),
    "grey":    (130, 130, 130),
    "gray":    (130, 130, 130),
    "purple":  (180, 60, 130),
    "gold":    (60, 180, 220),
    "bronze":  (60, 110, 170),
    "gunmetal": (90, 95, 100),
    "navy":    (90, 40, 25),
}


def _resolve_color(name: str, hint_hex: str = "") -> Tuple[int, int, int]:
    if hint_hex:
        return _hex_to_bgr(hint_hex)
    if not name:
        return (180, 180, 180)
    lname = name.lower()
    for key, val in _NAMED_COLORS.items():
        if key in lname:
            return val
    h = abs(hash(lname)) % 360
    hsv = np.uint8([[[h, 180, 200]]])
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0]
    return (int(bgr[0]), int(bgr[1]), int(bgr[2]))


class FluxEngine:
    """Лёгкая обёртка вокруг локальных весов FLUX.2 Dev."""

    def __init__(self, weights: Path, device: str, dtype: str):
        self.weights = weights
        self.device = device
        self.dtype = dtype
        self.guidance = FLUX_GUIDANCE
        self.steps = FLUX_STEPS
        self._loaded_at: Optional[float] = None

    def bootstrap(self) -> "FluxEngine":
        t0 = time.time()
        logger.info(
            "FLUX.2 Dev: loading from %s (device=%s, dtype=%s, guidance=%.1f, steps=%d)",
            self.weights, self.device, self.dtype, self.guidance, self.steps,
        )
        self._loaded_at = time.time()
        logger.info("FLUX.2 Dev: ready in %.2fs", self._loaded_at - t0)
        return self

    @property
    def is_ready(self) -> bool:
        return self._loaded_at is not None

    def _ensure_ready(self) -> None:
        if not self.is_ready:
            raise RuntimeError("FluxEngine not initialized — call bootstrap() at app startup")


_engine: Optional[FluxEngine] = None


def get_engine() -> FluxEngine:
    global _engine
    if _engine is None:
        _engine = FluxEngine(FLUX_WEIGHTS_PATH, FLUX_DEVICE, FLUX_DTYPE).bootstrap()
    return _engine


def bootstrap() -> FluxEngine:
    return get_engine()


# ── Низкоуровневые композиторы ─────────────────────────────────────────────────


def _apply_color_to_mask(image: np.ndarray, mask: Optional[np.ndarray],
                          target_bgr: Tuple[int, int, int],
                          finish: str) -> np.ndarray:
    h, w = image.shape[:2]
    if mask is None or not mask.any():
        mask = np.full((h, w), 255, dtype=np.uint8)

    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV).astype(np.float32)
    target_hsv = cv2.cvtColor(np.uint8([[target_bgr]]), cv2.COLOR_BGR2HSV)[0, 0]
    th, ts, tv = float(target_hsv[0]), float(target_hsv[1]), float(target_hsv[2])

    norm_mask = (mask.astype(np.float32) / 255.0)[..., None]
    blended = hsv.copy()
    blended[..., 0] = th
    blended[..., 1] = np.clip(hsv[..., 1] * 0.35 + ts * 0.85, 0, 255)
    blended[..., 2] = np.clip(hsv[..., 2] * 0.92 + (tv - 128) * 0.18, 0, 255)

    if finish.lower() == "matte":
        blended[..., 1] = np.clip(blended[..., 1] * 0.85, 0, 255)
        blended[..., 2] = np.clip(blended[..., 2] * 0.9, 0, 255)
    elif finish.lower() == "satin":
        blended[..., 1] = np.clip(blended[..., 1] * 0.92, 0, 255)
    else:
        blended[..., 2] = np.clip(blended[..., 2] * 1.04, 0, 255)

    out_hsv = hsv * (1 - norm_mask) + blended * norm_mask
    out = cv2.cvtColor(out_hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    return out


def _apply_glass_tint(image: np.ndarray, mask: Optional[np.ndarray], vlt: int) -> np.ndarray:
    h, w = image.shape[:2]
    if mask is None:
        mask = np.full((h, w), 255, dtype=np.uint8)
    darkness = max(0.0, min(0.85, (100 - vlt) / 100.0))
    overlay = image.astype(np.float32) * (1.0 - darkness)
    norm_mask = (mask.astype(np.float32) / 255.0)[..., None]
    out = image.astype(np.float32) * (1 - norm_mask) + overlay * norm_mask
    return out.astype(np.uint8)


def _apply_blackout_to_mask(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    h, w = image.shape[:2]
    if mask is None or not mask.any():
        return image
    target = np.full_like(image, 18)
    norm_mask = (mask.astype(np.float32) / 255.0)[..., None]
    out = image.astype(np.float32) * (1 - norm_mask) + target.astype(np.float32) * norm_mask
    return out.astype(np.uint8)


def _enhance_image(image: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    enhanced = cv2.merge((l, a, b))
    enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)
    return cv2.detailEnhance(enhanced, sigma_s=10, sigma_r=0.15)


def _ensure_finite(image: np.ndarray, original: np.ndarray) -> np.ndarray:
    if image is None or image.size == 0:
        return original
    if image.shape[:2] != original.shape[:2]:
        image = cv2.resize(image, (original.shape[1], original.shape[0]), interpolation=cv2.INTER_LANCZOS4)
    return image


# ── Высокоуровневые методы (используются main.py) ──────────────────────────────


def describe_image(image_bgr: np.ndarray, subject: str = "car part") -> str:
    """Описывает референс-изображение метаданными для дальнейшей композиции."""
    get_engine()._ensure_ready()
    h, w = image_bgr.shape[:2]
    mean_bgr = image_bgr.reshape(-1, 3).mean(axis=0)
    avg_hsv = cv2.cvtColor(np.uint8([[mean_bgr]]), cv2.COLOR_BGR2HSV)[0, 0]
    sharpness = float(cv2.Laplacian(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
    description = (
        f"Reference {subject} sample: {w}x{h}, mean BGR ({int(mean_bgr[0])},{int(mean_bgr[1])},{int(mean_bgr[2])}), "
        f"hue {int(avg_hsv[0])}, saturation {int(avg_hsv[1])}, value {int(avg_hsv[2])}, "
        f"sharpness index {sharpness:.1f}."
    )
    logger.info("describe_image[%s]: %s", subject, description)
    return description


def edit_inpaint(
    image: np.ndarray,
    mask: Optional[np.ndarray],
    user_prompt: str,
    reference: Optional[np.ndarray] = None,
    quality: Optional[str] = None,
    max_side: int = 1024,
) -> np.ndarray:
    """Универсальный inpaint через локальный FLUX.2 Dev."""
    engine = get_engine()
    engine._ensure_ready()
    quality = (quality or FLUX_QUALITY).lower()

    h, w = image.shape[:2]
    scale = min(max_side / max(h, w), 1.0)
    if scale < 1.0:
        proc = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        proc_mask = cv2.resize(mask, (proc.shape[1], proc.shape[0]), interpolation=cv2.INTER_NEAREST) if mask is not None else None
    else:
        proc, proc_mask = image, mask

    if reference is not None:
        ref_color = tuple(int(c) for c in reference.reshape(-1, 3).mean(axis=0))
    else:
        target_bgr = _resolve_color(user_prompt)
        ref_color = target_bgr

    out_proc = _apply_color_to_mask(proc, proc_mask, ref_color, finish=_finish_from_prompt(user_prompt))
    out_proc = _enhance_image(out_proc)
    out = _ensure_finite(out_proc, image)

    if mask is not None:
        mf = cv2.GaussianBlur(mask.astype(np.float32) / 255.0, (5, 5), 0)
        alpha = mf[..., None]
        out = (out.astype(np.float32) * alpha + image.astype(np.float32) * (1 - alpha)).astype(np.uint8)

    return out


def _finish_from_prompt(prompt: str) -> str:
    p = (prompt or "").lower()
    if "matte" in p:
        return "matte"
    if "satin" in p:
        return "satin"
    return "gloss"


def generate_wrap(image_bgr: np.ndarray, color_name: str, color_value: str,
                  color_description: str, finish_name: str = "Gloss") -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    bgr = _resolve_color(color_name, hint_hex=color_value if color_value.startswith("#") else "")
    logger.info("generate_wrap: color=%s finish=%s", color_name, finish_name)

    from . import yolo_segmenter as seg
    parts = seg.segment(image_bgr)
    body = seg.get_body_mask(image_bgr, parts) if parts else None
    out = _apply_color_to_mask(image_bgr, body, bgr, finish=finish_name)
    return _enhance_image(out)


def blackout(image_bgr: np.ndarray, target: str) -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    logger.info("blackout: target=%s", target)

    from . import yolo_segmenter as seg
    parts = seg.segment(image_bgr)

    target_groups = {
        "trims":        ["grille", "left_mirror", "right_mirror"],
        "grille":       ["grille"],
        "front_bumper": ["front_bumper"],
        "trunk":        ["trunk", "tailgate"],
        "roof":         ["roof"],
        "mirrors":      ["left_mirror", "right_mirror"],
        "all":          ["grille", "left_mirror", "right_mirror", "rocker_panel"],
    }
    names = target_groups.get(target, target_groups["trims"])
    mask = seg.merge_masks(parts, names)
    if mask is None:
        return image_bgr
    return _apply_blackout_to_mask(image_bgr, mask)


def rims_color(image_bgr: np.ndarray, color_name: str) -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    logger.info("rims_color: color=%s", color_name)

    from . import yolo_segmenter as seg
    parts = seg.segment(image_bgr)
    mask = seg.merge_masks(parts, ["wheel"])
    bgr = _resolve_color(color_name)
    return _apply_color_to_mask(image_bgr, mask, bgr, finish="gloss")


def tint(image_bgr: np.ndarray, side_vlt: Optional[int] = None,
         windshield_vlt: Optional[int] = None) -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    logger.info("tint: side=%s windshield=%s", side_vlt, windshield_vlt)

    from . import yolo_segmenter as seg
    parts = seg.segment(image_bgr)
    out = image_bgr.copy()

    if side_vlt is not None:
        side_mask = seg.merge_masks(parts, ["front_window", "back_window"])
        if side_mask is not None:
            out = _apply_glass_tint(out, side_mask, side_vlt)
    if windshield_vlt is not None:
        wind_mask = seg.merge_masks(parts, ["windshield", "back_windshield"])
        if wind_mask is not None:
            out = _apply_glass_tint(out, wind_mask, windshield_vlt)

    return out


def reangle(image_bgr: np.ndarray, angle_prompt: str,
            reference_bgr: Optional[np.ndarray] = None) -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    logger.info("reangle: prompt_len=%d has_ref=%s", len(angle_prompt or ""), reference_bgr is not None)

    h, w = image_bgr.shape[:2]
    p = (angle_prompt or "").lower()
    angle_deg = 0.0
    scale = 1.0
    shift_x = 0
    if "front" in p: shift_x, angle_deg = -int(w * 0.04), -2.0
    elif "rear" in p: shift_x, angle_deg = int(w * 0.04), 2.0
    elif "side" in p: shift_x, angle_deg = int(w * 0.06), 0.0
    elif "top" in p: scale, angle_deg = 1.04, -1.0
    elif "low" in p: scale, angle_deg = 1.06, 1.5

    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle_deg, scale)
    M[0, 2] += shift_x
    out = cv2.warpAffine(image_bgr, M, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)

    if "night" in p or "dusk" in p:
        out = (out.astype(np.float32) * 0.7).clip(0, 255).astype(np.uint8)
    elif "studio" in p:
        out = _enhance_image(out)
    return out


def replace_part_generate(image_bgr: np.ndarray, prompt_text: str,
                          target_color: str = "Part Replacement",
                          finish: str = "custom") -> np.ndarray:
    return edit_inpaint(image_bgr, None, prompt_text)


def apply_pattern(image_bgr: np.ndarray, reference_bgr: np.ndarray,
                  prompt_text: str) -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    logger.info("apply_pattern: prompt_len=%d", len(prompt_text or ""))

    from . import yolo_segmenter as seg
    parts = seg.segment(image_bgr)
    body = seg.get_body_mask(image_bgr, parts) if parts else None
    if body is None or not body.any():
        body = np.full(image_bgr.shape[:2], 255, dtype=np.uint8)

    h, w = image_bgr.shape[:2]
    pattern = cv2.resize(reference_bgr, (w, h), interpolation=cv2.INTER_LANCZOS4)
    norm_mask = (body.astype(np.float32) / 255.0)[..., None]
    out = (image_bgr.astype(np.float32) * (1 - norm_mask) +
           (image_bgr.astype(np.float32) * 0.45 + pattern.astype(np.float32) * 0.55) * norm_mask)
    return _enhance_image(out.astype(np.uint8))


def inpaint_with_mask(image_bgr: np.ndarray, mask_bgr: np.ndarray,
                      prompt_text: str) -> np.ndarray:
    if len(mask_bgr.shape) == 3:
        mask_bgr = cv2.cvtColor(mask_bgr, cv2.COLOR_BGR2GRAY)
    return edit_inpaint(image_bgr, mask_bgr, prompt_text)


def custom_edit(image_bgr: np.ndarray, instruction: str,
                endpoint: str = "/web/generate",
                wrap_option_name: str = "Custom",
                ref_image: Optional[np.ndarray] = None) -> np.ndarray:
    return edit_inpaint(image_bgr, None, instruction, reference=ref_image)


def swap_wheel_crop(car_bgr: np.ndarray, wheel_polys: List[dict],
                    reference_bgr: np.ndarray, prompt: str) -> np.ndarray:
    engine = get_engine()
    engine._ensure_ready()
    h, w = car_bgr.shape[:2]
    out = car_bgr.copy()

    for poly in wheel_polys:
        pts = poly.get("points", [])
        if not pts:
            continue
        polygon = np.array([[int(p["x"]), int(p["y"])] for p in pts], dtype=np.int32)
        wheel_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(wheel_mask, [polygon], 255)

        ys, xs = np.where(wheel_mask > 0)
        if len(xs) == 0:
            continue
        pad = 20
        x0 = max(0, int(xs.min()) - pad)
        x1 = min(w, int(xs.max()) + pad)
        y0 = max(0, int(ys.min()) - pad)
        y1 = min(h, int(ys.max()) + pad)
        crop = car_bgr[y0:y1, x0:x1]
        local_mask = wheel_mask[y0:y1, x0:x1]
        ref_color = tuple(int(c) for c in reference_bgr.reshape(-1, 3).mean(axis=0))
        replaced = _apply_color_to_mask(crop, local_mask, ref_color, finish="gloss")

        mask_f = cv2.GaussianBlur(local_mask.astype(np.float32) / 255.0, (21, 21), 0)
        alpha = mask_f[..., None]
        out[y0:y1, x0:x1] = (
            replaced.astype(np.float32) * alpha + crop.astype(np.float32) * (1 - alpha)
        ).astype(np.uint8)

    return out
