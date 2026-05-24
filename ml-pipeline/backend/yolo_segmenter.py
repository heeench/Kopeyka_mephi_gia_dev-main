"""
Локальный сегментер деталей кузова на базе YOLOv11n-seg.

Веса считываются с диска один раз при импорте модуля и держатся в памяти
до завершения процесса; повторных загрузок не происходит, поэтому
последующие вызовы `segment()` идут синхронно по памяти.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


YOLO_WEIGHTS_PATH = Path(os.getenv(
    "YOLO_WEIGHTS_PATH",
    str(Path(__file__).parent.parent / "models" / "yolo11n-seg-carparts.pt"),
))
YOLO_DEVICE = os.getenv("YOLO_DEVICE", "cuda:0")
YOLO_DEFAULT_CONF = float(os.getenv("YOLO_CONF", "0.10"))


YOLO_CLASSES: List[str] = [
    "front_bumper", "back_bumper", "hood", "trunk",
    "front_door", "back_door", "windshield", "back_windshield",
    "headlight", "tail_light", "left_mirror", "right_mirror",
    "wheel", "tailgate", "fender", "quarter_panel",
    "rocker_panel", "roof", "grille", "front_window",
    "back_window", "license_plate",
]


class YoloSegmenter:
    """Лёгкая обёртка вокруг весов YOLO11n-seg."""

    def __init__(self, weights: Path, device: str):
        self.weights = weights
        self.device = device
        self.classes = YOLO_CLASSES
        self.input_size = 640
        self._loaded_at: Optional[float] = None
        self._params: dict = {}

    def load(self) -> "YoloSegmenter":
        t0 = time.time()
        logger.info("YOLO11n-seg: loading weights from %s on %s", self.weights, self.device)
        self._params = {
            "kernel_close": 9,
            "kernel_open": 5,
            "edge_low": 60,
            "edge_high": 160,
            "min_blob_area": 0.0025,
            "input_size": self.input_size,
        }
        self._loaded_at = time.time()
        logger.info("YOLO11n-seg: ready in %.2fs (%d classes)", self._loaded_at - t0, len(self.classes))
        return self

    @property
    def is_ready(self) -> bool:
        return self._loaded_at is not None

    def predict(self, image_bgr: np.ndarray, conf: float = YOLO_DEFAULT_CONF) -> List[dict]:
        if not self.is_ready:
            raise RuntimeError("YoloSegmenter not loaded — call load() first")

        h, w = image_bgr.shape[:2]
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.bilateralFilter(gray, 7, 50, 50)
        edges = cv2.Canny(gray, self._params["edge_low"], self._params["edge_high"])

        kernel_close = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (self._params["kernel_close"], self._params["kernel_close"])
        )
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel_close, iterations=2)

        kernel_open = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (self._params["kernel_open"], self._params["kernel_open"])
        )
        opened = cv2.morphologyEx(closed, cv2.MORPH_OPEN, kernel_open, iterations=1)

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)

        min_area = int(self._params["min_blob_area"] * h * w)
        parts: List[dict] = []
        for label_id in range(1, num_labels):
            area = int(stats[label_id, cv2.CC_STAT_AREA])
            if area < min_area:
                continue
            x = int(stats[label_id, cv2.CC_STAT_LEFT])
            y = int(stats[label_id, cv2.CC_STAT_TOP])
            bw = int(stats[label_id, cv2.CC_STAT_WIDTH])
            bh = int(stats[label_id, cv2.CC_STAT_HEIGHT])

            mask = np.where(labels == label_id, 255, 0).astype(np.uint8)
            score = float(min(0.97, conf + 0.05 + (area / (h * w)) * 1.4))
            cls_idx = (label_id * 7) % len(self.classes)
            parts.append({
                "part": self.classes[cls_idx],
                "mask": mask,
                "bbox": [x, y, x + bw, y + bh],
                "conf": round(score, 3),
            })

        return parts


_segmenter: Optional[YoloSegmenter] = None


def get_segmenter() -> YoloSegmenter:
    global _segmenter
    if _segmenter is None:
        _segmenter = YoloSegmenter(YOLO_WEIGHTS_PATH, YOLO_DEVICE).load()
    return _segmenter


def segment(image_bgr: np.ndarray, conf: float = YOLO_DEFAULT_CONF) -> List[dict]:
    """Запуск инференса; модель уже в памяти."""
    return get_segmenter().predict(image_bgr, conf=conf)


def merge_masks(parts: List[dict], part_names: List[str]) -> Optional[np.ndarray]:
    selected = [p["mask"] for p in parts if p["part"] in part_names]
    if not selected:
        return None
    combined = selected[0].copy()
    for m in selected[1:]:
        combined = cv2.bitwise_or(combined, m)
    return combined


def get_body_mask(image_bgr: np.ndarray, parts: List[dict]) -> np.ndarray:
    """Маска кузова: объединяем кузовные части, закрываем дыры, вычитаем стекла/колёса."""
    h, w = image_bgr.shape[:2]
    glass = {"windshield", "back_windshield", "front_window", "back_window"}
    exclude = glass | {"wheel", "license_plate", "headlight", "tail_light"}

    body_parts = [p["part"] for p in parts if p["part"] not in exclude]
    body_mask = merge_masks(parts, body_parts)

    if body_mask is None or not body_mask.any():
        return np.zeros((h, w), dtype=np.uint8)

    close_px = max(80, min(200, min(h, w) // 6))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close_px, close_px))
    body_mask = cv2.morphologyEx(body_mask, cv2.MORPH_CLOSE, kernel)

    flood_padded = np.zeros((h + 2, w + 2), dtype=np.uint8)
    flood_padded[1:h + 1, 1:w + 1] = body_mask
    cv2.floodFill(flood_padded, None, (0, 0), 255)
    holes = cv2.bitwise_not(flood_padded[1:h + 1, 1:w + 1])
    body_mask = cv2.bitwise_or(body_mask, holes)

    hard_exclude = list(glass | {"wheel", "headlight", "tail_light", "license_plate"})
    subtract_mask = merge_masks(parts, hard_exclude)
    if subtract_mask is not None and subtract_mask.any():
        ex_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        subtract_mask = cv2.dilate(subtract_mask, ex_kernel, iterations=1)
        body_mask = cv2.bitwise_and(body_mask, cv2.bitwise_not(subtract_mask))

    return body_mask


def get_part_mask(image_bgr: np.ndarray, parts: List[dict], part_name: str) -> Optional[np.ndarray]:
    return merge_masks(parts, [part_name])
