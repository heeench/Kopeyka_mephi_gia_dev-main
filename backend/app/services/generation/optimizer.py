"""Normalize frontend generation intent into stable engine payload."""
from __future__ import annotations

from dataclasses import dataclass

from app.services.generation.prompt_templates import (
    build_blackout_prompt,
    build_interior_prompt,
    build_palette_paint_prompt,
    build_reference_paint_prompt,
    build_replace_prompt,
    build_tint_prompt,
)
from app.services.segment_codes import normalize_part_code

SUPPORTED_ACTION_CODES = {
    "change_color_reference",
    "change_color_palette",
    "replace_part",
    "tint_windows",
    "blackout",
    "interior_edit",
}


@dataclass(slots=True)
class OptimizedGenerationPayload:
    prompt: str
    options: dict


class GenerationPayloadOptimizer:
    def optimize(self, body) -> OptimizedGenerationPayload:
        action_code = getattr(body, "action_code", None)
        part_code = getattr(body, "part_code", None)
        color_hex = getattr(body, "color_hex", None)
        reference_text = getattr(body, "reference_text", None)
        prompt = getattr(body, "prompt", None)
        options = dict(getattr(body, "options", {}) or {})
        paint_options = options.get("paint", {}) if isinstance(options.get("paint"), dict) else {}
        paint_finish = str(paint_options.get("finish", "matte")).strip().lower() or "matte"
        tint_options = options.get("tint", {}) if isinstance(options.get("tint"), dict) else {}
        blackout_options = options.get("blackout", {}) if isinstance(options.get("blackout"), dict) else {}
        interior_options = options.get("interior", {}) if isinstance(options.get("interior"), dict) else {}

        if not action_code:
            return OptimizedGenerationPayload(
                prompt=(prompt or "").strip(),
                options=options,
            )

        action_code = action_code.strip().lower()
        part_code = (part_code or "").strip().lower()
        part_codes = [code.strip().lower() for code in list(getattr(body, "part_codes", []) or []) if code]
        if action_code not in SUPPORTED_ACTION_CODES:
            raise ValueError(("UNSUPPORTED_ACTION_CODE", "Unsupported generation action code", 422))

        if action_code == "tint_windows":
            side_vlt = self._optional_int(tint_options.get("side_vlt"))
            windshield_vlt = self._optional_int(tint_options.get("windshield_vlt"))
            built_prompt = build_tint_prompt(side_vlt=side_vlt, windshield_vlt=windshield_vlt)
            options["frontend_intent"] = {
                "action_code": action_code,
                "part_code": None,
                "part_codes": ["windows"],
                "color_hex": color_hex,
                "reference_text": reference_text,
                "tint": {
                    "side_vlt": side_vlt,
                    "windshield_vlt": windshield_vlt,
                },
            }
            return OptimizedGenerationPayload(prompt=built_prompt, options=options)

        if action_code == "blackout":
            target = str(blackout_options.get("target") or getattr(body, "blackout_target", None) or "all").strip().lower()
            built_prompt = build_blackout_prompt(target)
            options["frontend_intent"] = {
                "action_code": action_code,
                "part_code": target,
                "part_codes": [target],
                "color_hex": color_hex,
                "reference_text": reference_text,
                "blackout": {"target": target},
            }
            return OptimizedGenerationPayload(prompt=built_prompt, options=options)

        if action_code == "interior_edit":
            built_prompt = build_interior_prompt(
                element=str(interior_options.get("element") or "all"),
                material=str(interior_options.get("material") or "leather"),
                color_hex=str(interior_options.get("color_hex") or color_hex or ""),
                stitch_color=str(interior_options.get("stitch_color") or ""),
                custom_text=str(interior_options.get("custom_text") or ""),
                include_wheel=bool(interior_options.get("include_wheel")),
                include_dash=bool(interior_options.get("include_dash")),
                include_shifter=bool(interior_options.get("include_shifter")),
            )
            options["frontend_intent"] = {
                "action_code": action_code,
                "part_code": str(interior_options.get("element") or "all"),
                "part_codes": [str(interior_options.get("element") or "all")],
                "color_hex": color_hex,
                "reference_text": reference_text,
                "interior": interior_options,
            }
            return OptimizedGenerationPayload(prompt=built_prompt, options=options)

        selected_parts = []
        if part_code:
            selected_parts.append(part_code)
        if part_codes:
            selected_parts.extend(part_codes)
        if not selected_parts:
            raise ValueError(("PART_REQUIRED", "part_code or part_codes is required", 422))
        unique_parts = []
        seen = set()
        for code in selected_parts:
            normalized_code = normalize_part_code(code)
            if not normalized_code:
                raise ValueError(("UNSUPPORTED_PART_CODE", "Unsupported part code", 422))
            if normalized_code in seen:
                continue
            seen.add(normalized_code)
            unique_parts.append(normalized_code)

        if "full_vehicle" in unique_parts:
            unique_parts = ["full_vehicle"]

        if action_code == "change_color_reference":
            reference_text = (reference_text or "").strip()
            if not reference_text:
                raise ValueError(("REFERENCE_REQUIRED", "reference_text is required for reference color action", 422))
            built_prompt = build_reference_paint_prompt(unique_parts, reference_text, paint_finish)
        elif action_code == "change_color_palette":
            color_hex = (color_hex or "").strip().upper()
            if not color_hex:
                raise ValueError(("COLOR_REQUIRED", "color_hex is required for palette color action", 422))
            if not self._is_hex_color(color_hex):
                raise ValueError(("INVALID_COLOR", "color_hex must be in #RRGGBB format", 422))
            built_prompt = build_palette_paint_prompt(unique_parts, color_hex, paint_finish)
        else:
            built_prompt = build_replace_prompt(unique_parts)

        intent_meta = {
            "action_code": action_code,
            "part_code": unique_parts[0] if len(unique_parts) == 1 else None,
            "part_codes": unique_parts,
            "color_hex": color_hex,
            "reference_text": reference_text,
        }
        options["frontend_intent"] = intent_meta
        return OptimizedGenerationPayload(prompt=built_prompt, options=options)

    def _is_hex_color(self, value: str) -> bool:
        if len(value) != 7 or not value.startswith("#"):
            return False
        for ch in value[1:]:
            if ch not in "0123456789ABCDEF":
                return False
        return True

    def _optional_int(self, value) -> int | None:
        if value is None or value == "":
            return None
        try:
            parsed = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(("INVALID_TINT", "Tint VLT values must be integers", 422)) from exc
        if parsed < 0 or parsed > 100:
            raise ValueError(("INVALID_TINT", "Tint VLT values must be between 0 and 100", 422))
        return parsed
