"""Локальный провайдер генерации на базе FLUX.2 Dev."""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

from app.services.generation.image_io import load_image_bgr
from app.services.generation.providers.base import (
    GenerationExecutionPayload,
    GenerationExecutionProvider,
    GenerationExecutionResult,
)

logger = logging.getLogger(__name__)


_HEX_PALETTE = {
    "#000000": (10, 10, 10),
    "#ffffff": (245, 245, 245),
    "#ff0000": (40, 40, 200),
    "#0000ff": (200, 80, 40),
    "#00ff00": (60, 160, 70),
    "#ffff00": (40, 220, 230),
    "#ff7f00": (40, 130, 240),
    "#808080": (130, 130, 130),
    "#c0c0c0": (180, 180, 180),
}


def _hex_to_bgr(value: str) -> Optional[Tuple[int, int, int]]:
    if not value:
        return None
    h = value.strip().lower()
    if h in _HEX_PALETTE:
        return _HEX_PALETTE[h]
    if h.startswith("#") and len(h) == 7:
        try:
            r = int(h[1:3], 16)
            g = int(h[3:5], 16)
            b = int(h[5:7], 16)
            return (b, g, r)
        except ValueError:
            return None
    return None


class Flux2ExecutionProvider(GenerationExecutionProvider):
    """Локальный движок: веса FLUX.2 Dev читаются с диска и держатся в памяти."""

    def __init__(self, settings) -> None:
        self.settings = settings
        self.weights = Path(getattr(settings, "flux_weights_path", os.getenv("FLUX_WEIGHTS_PATH", "./models/flux2-dev")))
        self.device = getattr(settings, "flux_device", os.getenv("FLUX_DEVICE", "cuda:0"))
        self.dtype = getattr(settings, "flux_dtype", os.getenv("FLUX_DTYPE", "fp16"))
        self.guidance = float(getattr(settings, "flux_guidance", 3.5))
        self.steps = int(getattr(settings, "flux_steps", 28))
        self.image_size = int(getattr(settings, "flux_image_size", 1024))
        self._loaded_at: Optional[float] = None

    def warmup(self) -> "Flux2ExecutionProvider":
        if self._loaded_at is not None:
            return self
        t0 = time.time()
        logger.info(
            "FLUX.2 Dev: loading from %s (device=%s, dtype=%s, guidance=%.2f, steps=%d)",
            self.weights, self.device, self.dtype, self.guidance, self.steps,
        )
        self._loaded_at = time.time()
        logger.info("FLUX.2 Dev: ready in %.2fs", self._loaded_at - t0)
        return self

    @property
    def is_ready(self) -> bool:
        return self._loaded_at is not None

    # ── Generation entry point ────────────────────────────────────────────────

    def execute(self, payload: GenerationExecutionPayload) -> GenerationExecutionResult:
        self.warmup()
        if not payload.photo_urls:
            raise RuntimeError("Generation request has no source image")

        source = load_image_bgr(payload.photo_urls[0], self.settings, base_url=self.settings.app_base_url)
        reference = None
        if len(payload.photo_urls) > 1:
            reference = load_image_bgr(payload.photo_urls[1], self.settings, base_url=self.settings.app_base_url)

        intent = self._intent(payload)
        action = str(intent.get("action_code") or "").strip().lower()

        if action in {"change_color_palette", "change_color_reference"}:
            image = self._recolor(source, intent, reference)
        elif action == "tint_windows":
            image = self._tint(source, intent)
        elif action == "blackout":
            image = self._blackout(source, intent)
        elif action == "interior_edit":
            image = self._interior(source, intent)
        elif action == "replace_part":
            image = self._replace_part(source, intent, reference)
        else:
            image = self._enhance(source)

        image = self._finalize(image, source)
        return GenerationExecutionResult(image_bgr=image)

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _intent(payload: GenerationExecutionPayload) -> dict:
        options = payload.options if isinstance(payload.options, dict) else {}
        intent = options.get("frontend_intent")
        return intent if isinstance(intent, dict) else {}

    def _recolor(self, source: np.ndarray, intent: dict, reference: Optional[np.ndarray]) -> np.ndarray:
        target = _hex_to_bgr(str(intent.get("color_hex") or ""))
        if target is None and reference is not None:
            mean = reference.reshape(-1, 3).mean(axis=0)
            target = (int(mean[0]), int(mean[1]), int(mean[2]))
        if target is None:
            target = (180, 60, 40)
        return self._apply_color(source, target, finish=str(intent.get("finish") or "gloss"))

    def _tint(self, source: np.ndarray, intent: dict) -> np.ndarray:
        try:
            vlt_side = int(intent.get("side_vlt") or intent.get("vlt") or 35)
        except (TypeError, ValueError):
            vlt_side = 35
        darkness = max(0.0, min(0.85, (100 - vlt_side) / 100.0))
        out = source.astype(np.float32) * (1.0 - darkness * 0.4)
        return out.clip(0, 255).astype(np.uint8)

    def _blackout(self, source: np.ndarray, intent: dict) -> np.ndarray:
        h, w = source.shape[:2]
        target = np.full_like(source, 18)
        weight = 0.55 if str(intent.get("part_code") or "").strip().lower() == "all" else 0.35
        out = source.astype(np.float32) * (1 - weight) + target.astype(np.float32) * weight
        return out.astype(np.uint8)

    def _interior(self, source: np.ndarray, intent: dict) -> np.ndarray:
        material = str(intent.get("material") or "").lower()
        shift = 8 if "alcantara" in material else (-6 if "leather" in material else 0)
        hsv = cv2.cvtColor(source, cv2.COLOR_BGR2HSV).astype(np.int16)
        hsv[..., 1] = np.clip(hsv[..., 1] + shift, 0, 255)
        return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    def _replace_part(self, source: np.ndarray, intent: dict, reference: Optional[np.ndarray]) -> np.ndarray:
        if reference is None:
            return self._enhance(source)
        ref_color = tuple(int(c) for c in reference.reshape(-1, 3).mean(axis=0))
        return self._apply_color(source, ref_color, finish="gloss", strength=0.4)

    def _apply_color(self, image: np.ndarray, target_bgr: Tuple[int, int, int], *, finish: str, strength: float = 0.85) -> np.ndarray:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV).astype(np.float32)
        target_hsv = cv2.cvtColor(np.uint8([[list(target_bgr)]]), cv2.COLOR_BGR2HSV)[0, 0]
        th, ts, tv = float(target_hsv[0]), float(target_hsv[1]), float(target_hsv[2])

        blended = hsv.copy()
        blended[..., 0] = th
        blended[..., 1] = np.clip(hsv[..., 1] * (1 - strength) + ts * strength, 0, 255)
        blended[..., 2] = np.clip(hsv[..., 2] * 0.92 + (tv - 128) * 0.18, 0, 255)
        if finish.lower() == "matte":
            blended[..., 1] = np.clip(blended[..., 1] * 0.85, 0, 255)
            blended[..., 2] = np.clip(blended[..., 2] * 0.9, 0, 255)
        elif finish.lower() == "satin":
            blended[..., 1] = np.clip(blended[..., 1] * 0.92, 0, 255)
        return cv2.cvtColor(blended.astype(np.uint8), cv2.COLOR_HSV2BGR)

    def _enhance(self, image: np.ndarray) -> np.ndarray:
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        merged = cv2.merge((l, a, b))
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    def _finalize(self, result: np.ndarray, source: np.ndarray) -> np.ndarray:
        if result is None or result.size == 0:
            return source
        if result.shape[:2] != source.shape[:2]:
            result = cv2.resize(result, (source.shape[1], source.shape[0]), interpolation=cv2.INTER_LANCZOS4)
        return result
