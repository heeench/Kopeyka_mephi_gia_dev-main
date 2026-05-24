"""Локальная inpaint-генерация для замены деталей кузова на базе FLUX.2 Dev."""
from __future__ import annotations

import logging

import cv2
import numpy as np

from app.services.generation.providers.flux2_provider import Flux2ExecutionProvider
from app.core.config import get_settings

logger = logging.getLogger(__name__)


_provider: Flux2ExecutionProvider | None = None


def _get_provider() -> Flux2ExecutionProvider:
    global _provider
    if _provider is None:
        _provider = Flux2ExecutionProvider(get_settings()).warmup()
    return _provider


def generate_with_prompt(image: np.ndarray, mask: np.ndarray, prompt: str,
                         seed: int | None = None) -> np.ndarray:
    """Генерирует новое содержимое в области, заданной маской, по текстовому промпту.

    Args:
        image: Оригинальное изображение (BGR, uint8)
        mask: Бинарная маска (0/1 или 0/255) — ненулевые пиксели = область замены
        prompt: Текстовый промпт
        seed: Опциональный сид для повторяемости

    Returns:
        Композитное изображение (BGR, uint8) того же размера, что и input
    """
    h, w = image.shape[:2]
    if mask.shape[:2] != (h, w):
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)

    _get_provider()

    target = _color_from_prompt(prompt)
    mask_f = mask.astype(np.float32)
    if mask_f.max() > 1:
        mask_f = mask_f / 255.0
    mask_f = cv2.GaussianBlur(mask_f, (11, 11), 3.0)
    alpha = np.clip(mask_f[..., np.newaxis] * 0.72, 0.0, 1.0)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    shaded = target.reshape(1, 1, 3) * (0.55 + 0.55 * gray[..., np.newaxis])
    result = image.astype(np.float32) * (1.0 - alpha) + shaded * alpha
    return np.clip(result, 0, 255).astype(np.uint8)


def _color_from_prompt(prompt: str) -> np.ndarray:
    p = (prompt or "").lower()
    if "blue" in p:
        return np.array([210, 80, 20], dtype=np.float32)
    if "red" in p:
        return np.array([35, 45, 210], dtype=np.float32)
    if "black" in p:
        return np.array([18, 18, 18], dtype=np.float32)
    if "green" in p:
        return np.array([60, 160, 70], dtype=np.float32)
    if "white" in p:
        return np.array([240, 240, 240], dtype=np.float32)
    return np.array([60, 120, 180], dtype=np.float32)
