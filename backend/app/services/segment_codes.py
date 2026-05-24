"""Utilities for stable segment codes and part-code normalization."""
from __future__ import annotations

import re


SUPPORTED_PART_CODES = {
    "full_vehicle",
    "body",
    "front_bumper",
    "back_bumper",
    "hood",
    "trunk",
    "front_door",
    "back_door",
    "windshield",
    "back_windshield",
    "headlight",
    "tail_light",
    "left_mirror",
    "right_mirror",
    "wheel",
    "tailgate",
    "fender",
    "quarter_panel",
    "rocker_panel",
    "roof",
    "grille",
    "front_window",
    "back_window",
    "license_plate",
}


PART_ALIASES = {
    "hood": "hood",
    "bonnet": "hood",
    "trunk": "trunk",
    "boot": "trunk",
    "tailgate": "tailgate",
    "roof": "roof",
    "grille": "grille",
    "grille_sport": "grille",
    "wheel": "wheel",
    "wheels": "wheel",
    "rims": "wheel",
    "headlight": "headlight",
    "headlights": "headlight",
    "tail_light": "tail_light",
    "taillight": "tail_light",
    "taillights": "tail_light",
    "windshield": "windshield",
    "back_windshield": "back_windshield",
    "front_door": "front_door",
    "back_door": "back_door",
    "door_front": "front_door",
    "door_back": "back_door",
    "fender": "fender",
    "quarter_panel": "quarter_panel",
    "rocker_panel": "rocker_panel",
    "front_window": "front_window",
    "back_window": "back_window",
    "license_plate": "license_plate",
    "plate": "license_plate",
    "left_mirror": "left_mirror",
    "right_mirror": "right_mirror",
    "mirror_left": "left_mirror",
    "mirror_right": "right_mirror",
    "front_bumper": "front_bumper",
    "back_bumper": "back_bumper",
    "rear_bumper": "back_bumper",
    "bumper_f": "front_bumper",
    "bumper_r": "back_bumper",
    "skirts": "rocker_panel",
    "side_skirts": "rocker_panel",
    "body": "body",
    "full_vehicle": "full_vehicle",
    # RU words frequently returned by segment labels
    "капот": "hood",
    "передний_бампер": "front_bumper",
    "задний_бампер": "back_bumper",
    "лобовое_стекло": "windshield",
    "заднее_стекло": "back_windshield",
    "передняя_дверь": "front_door",
    "задняя_дверь": "back_door",
    "зеркало_левое": "left_mirror",
    "зеркало_правое": "right_mirror",
    "крыло": "fender",
    "порог": "rocker_panel",
    "решетка": "grille",
    "гос_номер": "license_plate",
    "кузов": "body",
}


PREFIX_BY_PART = {
    "body": "BODY",
    "front_bumper": "BUMPER_F",
    "back_bumper": "BUMPER_R",
    "hood": "HOOD",
    "trunk": "TRUNK",
    "front_door": "DOOR_F",
    "back_door": "DOOR_R",
    "windshield": "WINDSHIELD_F",
    "back_windshield": "WINDSHIELD_R",
    "headlight": "HEADLIGHT",
    "tail_light": "TAIL_LIGHT",
    "left_mirror": "MIRROR_L",
    "right_mirror": "MIRROR_R",
    "wheel": "WHEEL",
    "tailgate": "TAILGATE",
    "fender": "FENDER",
    "quarter_panel": "QUARTER",
    "rocker_panel": "ROCKER",
    "roof": "ROOF",
    "grille": "GRILLE",
    "front_window": "WINDOW_F",
    "back_window": "WINDOW_R",
    "license_plate": "PLATE",
    "full_vehicle": "FULL_VEHICLE",
}


def normalize_part_code(value: str) -> str | None:
    raw = (value or "").strip().lower()
    if not raw:
        return None
    token = raw.replace("-", "_").replace(" ", "_")
    if token in SUPPORTED_PART_CODES:
        return token
    if token in PART_ALIASES:
        return PART_ALIASES[token]

    # Try to parse frontend segment code pattern like HOOD_021 or BUMPER_F_014.
    no_suffix = re.sub(r"_[0-9]+$", "", token)
    if no_suffix in PART_ALIASES:
        return PART_ALIASES[no_suffix]
    if no_suffix in SUPPORTED_PART_CODES:
        return no_suffix
    return None


def canonical_part_from_label(label: str) -> str:
    value = (label or "").strip().lower().replace("-", "_").replace(" ", "_")
    normalized = normalize_part_code(value)
    if normalized:
        return normalized
    # Heuristics for partial label matches.
    if "капот" in value or "hood" in value:
        return "hood"
    if "перед" in value and "бампер" in value:
        return "front_bumper"
    if "зад" in value and "бампер" in value:
        return "back_bumper"
    if "лоб" in value or "windshield" in value:
        return "windshield"
    if "двер" in value and ("перед" in value or "front" in value):
        return "front_door"
    if "двер" in value:
        return "back_door"
    if "колес" in value or "wheel" in value:
        return "wheel"
    if "зеркал" in value and ("лев" in value or "left" in value):
        return "left_mirror"
    if "зеркал" in value:
        return "right_mirror"
    if "кузов" in value or "body" in value:
        return "body"
    return "body"


def build_segment_code(part_code: str, sequence: int) -> str:
    prefix = PREFIX_BY_PART.get(part_code, "SEGMENT")
    return f"{prefix}_{sequence:03d}"
