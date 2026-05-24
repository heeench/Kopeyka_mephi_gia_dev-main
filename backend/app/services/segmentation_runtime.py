"""Runtime helpers for shaping segmentation results."""
from __future__ import annotations

import cv2
import numpy as np


def build_segmenter(settings):
    """Возвращает локальный YOLOv11n-seg сегментер."""
    from app.segmenter import CarSegmenter
    return CarSegmenter.get()


def build_body_mask(segmenter, masks: list[dict], shape: tuple[int, int]) -> np.ndarray:
    """Соберёт полную маску кузова, используя силуэт сегментера, если он есть."""
    h, w = shape
    undilated = getattr(segmenter, "_undilated_silhouette", None)
    silhouette = getattr(segmenter, "_last_silhouette", None)
    body_source = undilated if undilated is not None else silhouette
    if body_source is not None:
        body_mask = body_source.copy()
        body_expand = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
        return cv2.dilate(body_mask, body_expand, iterations=1)

    body_mask = np.zeros((h, w), dtype=np.uint8)
    for mask in masks:
        body_mask = body_mask | mask["mask"]
    if body_mask.any():
        close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        body_mask = cv2.morphologyEx(body_mask, cv2.MORPH_CLOSE, close_kernel)
    return body_mask
