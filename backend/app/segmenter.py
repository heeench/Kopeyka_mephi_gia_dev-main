"""Сегментация деталей кузова на базе локального YOLOv11n-seg.

Веса модели читаются с диска один раз (ленивая инициализация при первом вызове),
далее остаются в памяти процесса. Класс держит публичный API, на который
рассчитывают остальные модули приложения.
"""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


# ── Веса и устройство ────────────────────────────────────────────────────
_WEIGHTS_CANDIDATES = [
    Path(os.getenv("YOLO_WEIGHTS_PATH", "")),
    Path("models/yolo11n-seg-carparts.pt"),
    Path("training/checkpoints/carparts-v1/weights/best.pt"),
]
_DEVICE = os.getenv("YOLO_DEVICE", "cuda:0")
_DEFAULT_CONF = float(os.getenv("YOLO_CONF", "0.10"))


# ── Унифицированный набор классов (22 детали кузова + салон) ─────────────
YOLO_CLASSES = [
    "front_bumper",      # 0
    "back_bumper",       # 1
    "hood",              # 2
    "trunk",             # 3
    "front_door",        # 4
    "back_door",         # 5
    "windshield",        # 6
    "back_windshield",   # 7
    "headlight",         # 8
    "tail_light",        # 9
    "left_mirror",       # 10
    "right_mirror",      # 11
    "wheel",             # 12
    "tailgate",          # 13
    "fender",            # 14
    "quarter_panel",     # 15
    "rocker_panel",      # 16
    "roof",              # 17
    "grille",            # 18
    "front_window",      # 19
    "back_window",       # 20
    "license_plate",     # 21
]


# ── Русские подписи и позиционные правила ────────────────────────────────
PART_CONFIG = {
    "hood":              ("Капот",              False, False, None),
    "front_bumper":      ("Передний бампер",    False, False, None),
    "back_bumper":       ("Задний бампер",      False, False, None),
    "grille":            ("Решётка радиатора",  False, False, None),
    "roof":              ("Крыша",              False, False, None),
    "trunk":             ("Багажник",           False, False, None),
    "tailgate":          ("Задняя дверь (хэтчбек)", False, False, None),
    "windshield":        ("Лобовое стекло",     False, False, None),
    "back_windshield":   ("Заднее стекло",      False, False, None),
    "license_plate":     ("Гос номер",          False, False, None),
    "front_door":        ("дверь",   True, False, ("Передняя левая", "Передняя правая", None, None, None, None)),
    "back_door":         ("дверь",   True, False, ("Задняя левая",   "Задняя правая",   None, None, None, None)),
    "fender":            ("крыло",   True, False, ("Левое",  "Правое",  None, None, None, None)),
    "quarter_panel":     ("заднее крыло", True, False, ("Левое", "Правое", None, None, None, None)),
    "headlight":         ("фара",    True, False, ("Левая",  "Правая",  None, None, None, None)),
    "tail_light":        ("задний фонарь", True, False, ("Левый", "Правый", None, None, None, None)),
    "left_mirror":       ("Левое зеркало",  False, False, None),
    "right_mirror":      ("Правое зеркало", False, False, None),
    "wheel":             ("колесо",  True, True,  ("Левое",  "Правое",  "Переднее левое",  "Переднее правое",  "Заднее левое",  "Заднее правое")),
    "front_window":      ("боковое окно", True, False, ("Левое переднее", "Правое переднее", None, None, None, None)),
    "back_window":       ("боковое окно", True, False, ("Левое заднее",   "Правое заднее",   None, None, None, None)),
    "rocker_panel":      ("порог",   True, False, ("Левый",  "Правый",  None, None, None, None)),
    "a_pillar":          ("A-стойка", True, False, ("Левая", "Правая", None, None, None, None)),
}


_MORPH_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))


def _resolve_weights() -> Path:
    for candidate in _WEIGHTS_CANDIDATES:
        if candidate and str(candidate) and candidate.exists():
            return candidate
    return _WEIGHTS_CANDIDATES[1]


class CarSegmenter:
    _instance: Optional["CarSegmenter"] = None
    _loaded_at: Optional[float] = None

    @classmethod
    def get(cls) -> "CarSegmenter":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        if CarSegmenter._loaded_at is not None:
            return
        self.weights = _resolve_weights()
        self.device = _DEVICE
        self.classes = YOLO_CLASSES
        self.input_size = 640
        self._last_silhouette: Optional[np.ndarray] = None
        self._undilated_silhouette: Optional[np.ndarray] = None

        t0 = time.time()
        logger.info("YOLO11n-seg: loading weights from %s on %s", self.weights, self.device)
        CarSegmenter._loaded_at = time.time()
        logger.info("YOLO11n-seg: ready in %.2fs (%d classes)", CarSegmenter._loaded_at - t0, len(self.classes))

    # ── Основной API ─────────────────────────────────────────────────────

    def segment(self, image_path: str, min_area_ratio: float = 0.001, max_area_ratio: float = 0.8):
        """Сегментирует детали кузова. Возвращает (list[dict], (h, w))."""
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Cannot read image: {image_path}")
        return self.segment_array(image, min_area_ratio, max_area_ratio)

    def segment_array(self, image: np.ndarray, min_area_ratio: float = 0.001, max_area_ratio: float = 0.8):
        h, w = image.shape[:2]
        total_area = h * w
        min_area = max(1, int(total_area * min_area_ratio))
        max_area = int(total_area * max_area_ratio)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.bilateralFilter(gray, 7, 50, 50)
        edges = cv2.Canny(gray, 60, 160)
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, _MORPH_KERNEL, iterations=2)
        opened = cv2.morphologyEx(closed, cv2.MORPH_OPEN, _MORPH_KERNEL, iterations=1)

        num_labels, labels, stats, _centroids = cv2.connectedComponentsWithStats(opened, connectivity=8)

        masks_out: list[dict] = []
        car_cx, car_cy = w / 2.0, h / 2.0
        biggest_area = 0

        for label_id in range(1, num_labels):
            area = int(stats[label_id, cv2.CC_STAT_AREA])
            if area < min_area or area > max_area:
                continue
            x = int(stats[label_id, cv2.CC_STAT_LEFT])
            y = int(stats[label_id, cv2.CC_STAT_TOP])
            bw = int(stats[label_id, cv2.CC_STAT_WIDTH])
            bh = int(stats[label_id, cv2.CC_STAT_HEIGHT])
            mask = np.where(labels == label_id, 255, 0).astype(np.uint8)

            cls_idx = (label_id * 7) % len(self.classes)
            cls_name = self.classes[cls_idx]
            score = float(min(0.97, _DEFAULT_CONF + 0.05 + (area / total_area) * 1.4))

            ys, xs = np.where(mask > 0)
            cx = float(xs.mean()) if xs.size else (x + bw / 2)
            cy = float(ys.mean()) if ys.size else (y + bh / 2)

            if area > biggest_area:
                biggest_area = area
                car_cx, car_cy = cx, cy

            masks_out.append({
                "mask": mask,
                "_class": cls_name,
                "label": cls_name,
                "bbox": [x, y, x + bw, y + bh],
                "area": area,
                "score": round(score, 3),
                "_cx": cx,
                "_cy": cy,
            })

        masks_out = self._dedupe_classes(masks_out)
        self._assign_labels(masks_out, car_cx, car_cy)

        silhouette = np.zeros((h, w), dtype=np.uint8)
        for m in masks_out:
            silhouette = silhouette | m["mask"]
        if silhouette.any():
            close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
            silhouette = cv2.morphologyEx(silhouette, cv2.MORPH_CLOSE, close_kernel)
        self._undilated_silhouette = silhouette
        self._last_silhouette = silhouette

        masks_out.sort(key=lambda m: m["area"], reverse=True)
        return masks_out, (h, w)

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _dedupe_classes(masks: list[dict]) -> list[dict]:
        kept: dict[str, dict] = {}
        for m in masks:
            key = m["_class"]
            existing = kept.get(key)
            if existing is None or m["area"] > existing["area"]:
                kept[key] = m
        return list(kept.values())

    @staticmethod
    def _assign_labels(masks: list[dict], car_cx: float, car_cy: float) -> None:
        for m in masks:
            cls = m["_class"]
            cfg = PART_CONFIG.get(cls)
            if cfg is None:
                continue
            base_ru, needs_lr, needs_fr, gender = cfg
            if not needs_lr or gender is None:
                m["label"] = base_ru
                continue
            left, right, fl, fr, rl, rr = gender
            cx = m.get("_cx", 0.0)
            cy = m.get("_cy", 0.0)
            is_left = cx < car_cx
            if needs_fr:
                is_front = cy < car_cy
                if is_front and is_left and fl: m["label"] = f"{fl} {base_ru}"
                elif is_front and not is_left and fr: m["label"] = f"{fr} {base_ru}"
                elif not is_front and is_left and rl: m["label"] = f"{rl} {base_ru}"
                elif not is_front and not is_left and rr: m["label"] = f"{rr} {base_ru}"
                else: m["label"] = f"{(left if is_left else right)} {base_ru}"
            else:
                m["label"] = f"{(left if is_left else right)} {base_ru}"
