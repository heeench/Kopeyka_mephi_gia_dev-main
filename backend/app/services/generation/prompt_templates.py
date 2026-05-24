"""Конструкторы промптов для локального движка генерации (FLUX.2 Dev)."""
from __future__ import annotations

TEXT_LOCK = (
    "ABSOLUTE TEXT PRESERVATION RULE: Do NOT alter, redraw, hallucinate, remove, "
    "or in any way change any text, lettering, numbers, or symbols visible in the image. "
    "This includes license plates, brand badges, model lettering, decals, stickers, "
    "tire sidewall text, instrument cluster readouts, interior labels, and any other "
    "text anywhere on the car or in the scene. Every character must remain pixel-accurate "
    "to the original."
)


def describe_target_parts(part_codes: list[str]) -> str:
    if part_codes == ["full_vehicle"]:
        return "all visible painted body panels of the car"
    if len(part_codes) == 1:
        return _part_label(part_codes[0])
    joined = ", ".join(_part_label(code) for code in part_codes)
    return f"these selected vehicle parts only: {joined}"


def build_reference_paint_prompt(part_codes: list[str], reference_text: str, paint_finish: str) -> str:
    target = describe_target_parts(part_codes)
    finish_desc, finish_surface = _describe_finish(paint_finish)
    return (
        "IMAGE 1 is the car. IMAGE 2 is the color/finish reference. "
        f"Apply a {finish_desc} to {target}. "
        "Match the exact color tone and finish shown in IMAGE 2. "
        f"Reference note: {reference_text}. "
        f"CRITICAL FINISH: {finish_surface} "
        "Change ONLY the color and finish of the selected painted/wrapped surfaces. "
        "Preserve every body panel shape, edge, curve, crease line, bumper geometry, grille shape, "
        "hood contour, door line, panel gap, wheel, tire, glass surface, chrome trim, lighting direction, "
        f"shadows, background, camera angle, and perspective. {TEXT_LOCK} "
        "This is a COLOR-ONLY change. Every shape, contour, and edge must remain IDENTICAL to the input. "
        "Maximum photorealism."
    )


def build_palette_paint_prompt(part_codes: list[str], color_hex: str, paint_finish: str) -> str:
    target = describe_target_parts(part_codes)
    finish_desc, finish_surface = _describe_finish(paint_finish)
    return (
        f"Apply a {finish_desc} in the exact color {color_hex} to {target}. "
        f"CRITICAL FINISH: {finish_surface} "
        "Change ONLY the color and finish of the selected painted/wrapped surfaces. "
        "Preserve every body panel shape, edge, curve, crease line, bumper geometry, grille shape, "
        "hood contour, door line, panel gap, wheel, tire, glass surface, chrome trim, lighting direction, "
        f"shadows, background, camera angle, and perspective. {TEXT_LOCK} "
        "This is a COLOR-ONLY change. Every shape, contour, and edge must remain IDENTICAL to the input. "
        "Maximum photorealism."
    )


def build_replace_prompt(part_codes: list[str]) -> str:
    target = describe_target_parts(part_codes)
    labels = [_part_label(code) for code in part_codes]
    if len(part_codes) == 1 and part_codes[0] in _PARTS_BASE:
        base = _PARTS_BASE[part_codes[0]]
    else:
        base = f"Replace ONLY the shape and design of {target} with a clean automotive styling variant."
    preserve = (
        "STRICT LOCAL EDIT: modify ONLY the selected part area named above. "
        "Do NOT recolor the car body, do NOT change paint hue, finish, reflections, exposure, shadows, "
        "windows, lights, wheels, tires, grille, trim, badges, license plates, interior, road, or background "
        "unless that exact item is one of the selected parts. "
        "Do NOT add a full body kit, do NOT redesign neighboring panels, and do NOT change camera angle or crop. "
        "If the selected replacement is a painted body panel, match the existing adjacent body paint exactly; "
        "if a reference image is provided, copy only the part geometry/design from the reference and keep the "
        "installed part color consistent with the original car unless the instruction explicitly asks otherwise."
    )
    return (
        f"{base} "
        f"Selected part labels: {', '.join(labels)}. "
        f"{preserve} "
        f"{TEXT_LOCK} "
        "Zero mutations outside the replaced part. Seamless photorealistic composite."
    )


def build_tint_prompt(side_vlt: int | None = None, windshield_vlt: int | None = None) -> str:
    tint_instructions = []
    if side_vlt is not None:
        tint_instructions.append(f"Side windows, door windows, and rear side glass: {side_vlt}% VLT - {_vlt_description(side_vlt)}")
    if windshield_vlt is not None:
        tint_instructions.append(f"Windshield: {windshield_vlt}% VLT - {_vlt_description(windshield_vlt)}")
    if not tint_instructions:
        tint_instructions.append("All visible car windows: 35% VLT - medium smoke tint")

    tint_text = " ".join(tint_instructions)
    return (
        "You are an expert automotive photo editor. Apply professional window tint film to this car. "
        f"Tint specifications: {tint_text}. "
        "Apply the tint as a semi-transparent dark overlay on the specified windows only. "
        "The tint must look like smooth professional film, uniform with no streaks. "
        "Preserve glass reflections on top of the tint and keep the interior naturally visible according to the VLT. "
        f"Do NOT change the car body color, wheels, lights, trim, background, camera angle, or perspective. {TEXT_LOCK} "
        "Output must be photorealistic."
    )


WHEEL_FINISH = {
    "GLOSS": "glossy finish",
    "MATTE": "matte finish",
    "SATIN": "satin finish",
    "CHROME": "chrome mirror finish",
}

WHEEL_SIZE = {
    "SMALL": "slightly smaller than stock, conservative fitment",
    "MEDIUM": "stock proportions",
    "LARGE": "larger aggressive aftermarket size, still realistic inside wheel arches",
}

WHEEL_FITMENT = {
    "stock": "",
    "lowered": "Slightly lowered stance while preserving realistic suspension geometry.",
    "lifted": "Slightly lifted stance while preserving realistic suspension geometry.",
    "slammed": "Very low stance with tight wheel gap, still photorealistic and drivable.",
}


def build_wheelswap_prompt(
    finish: str = "GLOSS",
    wheel_size: str = "MEDIUM",
    fitment: str = "stock",
    caliper_color: str = "#B7B7B7",
    custom_prompt: str = "",
) -> str:
    finish_desc = WHEEL_FINISH.get(finish, "glossy finish")
    size_desc = WHEEL_SIZE.get(wheel_size, "stock proportions")
    fitment_txt = WHEEL_FITMENT.get(fitment, "")

    parts = [
        "Replace the wheel rims on ALL visible wheels of this car with premium aftermarket alloy wheels.",
        f"New rim finish: {finish_desc}.",
        f"Wheel size: {size_desc}.",
        "The new rims should have a multi-spoke or split-spoke design, photorealistic.",
        f"Brake calipers color: {caliper_color}.",
        "Keep the tires black rubber, preserve tire sidewall height.",
        "Keep all other car details identical - body, windows, lights, background.",
    ]
    if fitment_txt:
        parts.append(fitment_txt)
    if custom_prompt.strip():
        parts.append(custom_prompt.strip())
    parts.append("Photorealistic result, preserve original lighting and shadows.")
    parts.append(TEXT_LOCK)
    return " ".join(parts)


BLACKOUT_PROMPTS = {
    "all": (
        "You are an expert automotive photo editor. Perform a full chrome delete on this car. "
        "Blackout ALL chrome and silver trim elements simultaneously: window surrounds, body side trims, "
        "door handle chrome accents, front grille chrome, front bumper chrome strips, trunk chrome, "
        "rear chrome moldings, license plate chrome surround, and side mirror caps. "
        "Change all target trim to gloss or matte black. Do NOT change the main body color, windows, wheels, "
        f"lights, badges, license plates, or background. {TEXT_LOCK} "
        "The result must look factory-executed and photorealistic."
    ),
    "trims": (
        "Blackout ONLY the exterior trim pieces on this car: window surrounds, body side trim strips, "
        "moldings, door handle surrounds, and chrome/silver accent strips. Do NOT change body paint, windows, "
        f"wheels, lights, or background. {TEXT_LOCK} Photorealistic factory-fitted result."
    ),
    "grille": (
        "Perform a chrome delete ONLY on the front grille: grille mesh, slats, bars, surrounding frame, "
        "and chrome accents immediately around the grille. Do NOT change bumper color, headlights, hood, "
        f"or background. {TEXT_LOCK} Photorealistic result."
    ),
    "front_bumper": (
        "Perform a chrome delete ONLY on the front bumper trim: chrome strips, chrome accent pieces, "
        "and chrome surrounds on bumper vents. Do NOT change the main bumper color, grille, headlights, "
        f"or hood. {TEXT_LOCK} Photorealistic result."
    ),
    "trunk": (
        "Perform a chrome delete ONLY on trunk/rear chrome trim: trunk lid chrome strip, rear chrome moldings, "
        "license plate chrome surround, and badge frames but not badges. Do NOT change taillights, bumper, "
        f"badges, body paint, or background. {TEXT_LOCK} Photorealistic result."
    ),
    "roof": (
        "Paint ONLY the roof panel, visible pillars, and roof rails if present in gloss black. "
        "Do NOT change other body panels, windows, interior, wheels, or background. "
        f"{TEXT_LOCK} Photorealistic contrast-roof result."
    ),
    "mirrors": (
        "Paint ONLY the side mirror housings/caps in gloss black. Do NOT change mirror glass, door panels, "
        f"body paint, or any other part. {TEXT_LOCK} Photorealistic result."
    ),
}


def build_blackout_prompt(target: str = "all") -> str:
    normalized = (target or "all").strip().lower()
    return BLACKOUT_PROMPTS.get(normalized, BLACKOUT_PROMPTS["all"])


INTERIOR_ELEMENT_LABELS = {
    "all": "seats, door panels, center console upholstery, and armrests",
    "seats": "car seats",
    "wheel": "steering wheel",
    "doors": "door panels",
    "ceiling": "headliner / ceiling",
    "dash": "dashboard",
    "console": "center console",
    "shifter": "gear shifter",
    "trim": "interior trim inserts",
}

INTERIOR_MATERIALS = {
    "original": "original material",
    "leather": "full-grain leather",
    "alcantara": "Alcantara suede microfiber",
    "eco": "eco-leather / vinyl",
    "carbon": "carbon fiber",
    "wood": "wood veneer",
    "metal": "brushed metal / aluminum",
}

_INTERIOR_HARD = {"carbon", "wood", "metal"}


def build_interior_prompt(
    *,
    element: str = "all",
    material: str = "original",
    color_hex: str = "",
    stitch_color: str = "",
    custom_text: str = "",
    include_wheel: bool = False,
    include_dash: bool = False,
    include_shifter: bool = False,
) -> str:
    element = (element or "all").strip().lower()
    material = (material or "original").strip().lower()
    label = INTERIOR_ELEMENT_LABELS.get(element, element.replace("_", " "))
    material_label = INTERIOR_MATERIALS.get(material, material)
    custom = f" Additional instruction: {custom_text.strip()}." if custom_text.strip() else ""

    if element == "all":
        extras = []
        if include_wheel:
            extras.append("steering wheel rim")
        if include_dash:
            extras.append("dashboard leather/fabric sections")
        if include_shifter:
            extras.append("gear shifter knob")
        if extras:
            label = f"{label}, {', '.join(extras)}"

    if material == "original":
        surface = f"Keep the exact original material and texture of {label}."
    elif material in _INTERIOR_HARD:
        surface = f"Replace the selected interior surfaces ({label}) with {material_label} finish."
    else:
        surface = f"Re-trim the selected interior surfaces ({label}) in {material_label}."

    color = f" Apply the color {color_hex} uniformly." if color_hex else ""
    stitch = ""
    if material not in _INTERIOR_HARD and material != "original":
        stitch = (
            f" Use {stitch_color} contrast stitching on all seams."
            if stitch_color and stitch_color != "original"
            else " Preserve the original stitching color exactly as-is."
        )

    preserve = (
        "PRESERVE UNCHANGED: all non-selected interior surfaces, glass, exterior body panels, wheels, "
        "background, lighting direction, camera angle, and perspective."
    )

    return (
        f"SURGICAL INTERIOR EDIT. Change ONLY {label}. {surface}{color}{stitch} "
        f"Match material texture, grain, seams, and finish precisely.{custom} "
        f"{preserve} {TEXT_LOCK} Photorealistic result."
    )


def _describe_finish(paint_finish: str) -> tuple[str, str]:
    normalized = (paint_finish or "matte").strip().lower()
    if normalized == "gloss":
        return (
            "high-gloss vinyl wrap",
            "high-gloss surface with strong mirror-like reflections, deep wet shine, and vivid saturated color. "
            "NO matte or flat areas on the selected body panels.",
        )
    if normalized == "satin":
        return (
            "satin vinyl wrap",
            "satin surface with very subtle silk-like low-angle sheen, no bright mirror reflections, "
            "not fully flat.",
        )
    return (
        "matte vinyl wrap",
        "fully matte surface with ZERO shine, ZERO specular highlights, ZERO mirror reflections, "
        "flat chalky light-absorbing appearance.",
    )


def _vlt_description(vlt: int) -> str:
    if vlt <= 5:
        return "limo tint, very dark, almost black but still glass-like"
    if vlt <= 20:
        return "dark smoke tint"
    if vlt <= 35:
        return "medium smoke tint"
    return "light transparent tint"


def _part_label(part_code: str) -> str:
    return _PART_LABELS.get(part_code, part_code.replace("_", " "))


_PART_LABELS = {
    "full_vehicle": "all visible painted body panels",
    "front_bumper": "front bumper",
    "back_bumper": "rear bumper",
    "rear_bumper": "rear bumper",
    "hood": "hood",
    "spoiler": "rear spoiler",
    "widebody": "wide body kit",
    "rocker_panel": "side skirts / rocker panels",
    "skirts": "side skirts",
    "grille": "front grille",
    "grille_sport": "front grille",
    "headlight": "headlights",
    "headlights": "headlights",
    "tail_light": "tail lights",
    "wheel": "wheel rims",
    "rims": "wheel rims",
    "wheels": "wheel rims",
    "mirrors": "side mirror housings",
    "trunk": "trunk lid",
    "front_door": "front door",
    "back_door": "rear door",
    "windshield": "windshield",
    "back_windshield": "rear windshield",
    "left_mirror": "left side mirror housing",
    "right_mirror": "right side mirror housing",
    "tailgate": "tailgate",
    "fender": "fender",
    "quarter_panel": "quarter panel",
    "roof": "roof panel",
    "front_window": "front side window glass",
    "back_window": "rear side window glass",
    "license_plate": "license plate holder",
    "body": "selected body panel",
}


_PARTS_BASE = {
    "front_bumper": (
        "Replace ONLY the front bumper with a sporty aftermarket M-Sport style front bumper. "
        "The new bumper must have aggressive lower air intakes, a sporty splitter, and a performance aesthetic. "
        "It must fit perfectly to the car body with clean panel gaps."
    ),
    "rear_bumper": (
        "Replace ONLY the rear bumper with a sporty aftermarket rear bumper featuring a diffuser. "
        "The new bumper should have a carbon fiber or body-colored diffuser element at the bottom."
    ),
    "back_bumper": (
        "Replace ONLY the rear bumper with a sporty aftermarket rear bumper featuring a diffuser. "
        "The new bumper should have a carbon fiber or body-colored diffuser element at the bottom."
    ),
    "hood": (
        "Replace ONLY the hood with a vented performance hood. "
        "The new hood should have hood vents or a scoop for a sporty look, finished in carbon fiber or body color. "
        "The fit must be perfect with clean panel gaps on both sides."
    ),
    "trunk": (
        "Replace ONLY the trunk lid with a clean sporty trunk lid variant. "
        "Keep the original trunk opening, rear glass, tail lights, bumper, badges, and panel gaps unchanged."
    ),
    "spoiler": (
        "Add ONLY a sporty rear trunk lid spoiler. "
        "The spoiler should be a lip or duck-tail style, color-matched to the car body, and factory-fitted on the trunk lid."
    ),
    "widebody": (
        "Add ONLY a wide body kit: flared front and rear fenders plus side skirts. "
        "The kit should be color-matched and professionally installed, extending wheel arches by about 30-50mm."
    ),
    "skirts": (
        "Add ONLY sporty side skirts along the lower rocker panels on both sides. "
        "The side skirts should be color-matched and factory-fitted."
    ),
    "rocker_panel": (
        "Add ONLY sporty side skirts along the lower rocker panels on both sides. "
        "The side skirts should be color-matched and factory-fitted."
    ),
    "grille_sport": (
        "Replace ONLY the front grille with a sporty honeycomb mesh grille in gloss black. "
        "The new grille must fit exactly in the same grille opening."
    ),
    "grille": (
        "Replace ONLY the front grille with a sporty honeycomb mesh grille in gloss black. "
        "The new grille must fit exactly in the same grille opening."
    ),
    "headlights": (
        "Replace ONLY the headlights with modern LED matrix-style headlights with black inner housing. "
        "The new headlights must fit exactly in the same openings and preserve the same outline."
    ),
    "headlight": (
        "Replace ONLY the headlights with modern LED matrix-style headlights with black inner housing. "
        "The new headlights must fit exactly in the same openings and preserve the same outline."
    ),
    "tail_light": (
        "Replace ONLY the tail lights with modern LED tail lights. "
        "The new tail lights must fit exactly in the same openings and preserve surrounding trunk, bumper, and quarter panels."
    ),
    "front_door": (
        "Replace ONLY the visible front door skin/design with a clean OEM-plus variant. "
        "Preserve the door outline, handle position, mirror, glass, fender, rear door, and panel gaps."
    ),
    "back_door": (
        "Replace ONLY the visible rear door skin/design with a clean OEM-plus variant. "
        "Preserve the door outline, handle position, glass, front door, quarter panel, and panel gaps."
    ),
    "left_mirror": (
        "Replace ONLY the left side mirror housing with a sporty mirror cap/housing. "
        "Preserve mirror glass, door paint, window, A-pillar, and all surrounding body panels."
    ),
    "right_mirror": (
        "Replace ONLY the right side mirror housing with a sporty mirror cap/housing. "
        "Preserve mirror glass, door paint, window, A-pillar, and all surrounding body panels."
    ),
    "fender": (
        "Replace ONLY the selected fender shape with a subtle sporty fender variant. "
        "Preserve hood, bumper, door, wheel, tire, lights, and all panel gaps."
    ),
    "quarter_panel": (
        "Replace ONLY the selected rear quarter panel shape with a subtle sporty quarter panel variant. "
        "Preserve rear door, trunk, tail light, bumper, wheel, tire, and all panel gaps."
    ),
    "roof": (
        "Replace ONLY the roof panel surface/shape with a clean OEM-style roof panel variant. "
        "Preserve pillars, glass, doors, hood, trunk, body color, and background."
    ),
    "tailgate": (
        "Replace ONLY the tailgate with a clean sporty tailgate variant. "
        "Preserve rear glass, tail lights, bumper, badges, license plate, and panel gaps."
    ),
    "windshield": (
        "Replace ONLY the windshield glass surface with a clean equivalent windshield. "
        "Preserve body paint, roof, hood, pillars, interior, reflections, and surrounding trim."
    ),
    "back_windshield": (
        "Replace ONLY the rear windshield glass surface with a clean equivalent rear windshield. "
        "Preserve body paint, roof, trunk, pillars, interior, reflections, and surrounding trim."
    ),
    "front_window": (
        "Replace ONLY the front side window glass surface with a clean equivalent window. "
        "Preserve door paint, mirror, trim, interior, reflections, and surrounding panels."
    ),
    "back_window": (
        "Replace ONLY the rear side window glass surface with a clean equivalent window. "
        "Preserve door/quarter paint, trim, interior, reflections, and surrounding panels."
    ),
    "license_plate": (
        "Replace ONLY the license plate holder/bracket area with a clean holder variant. "
        "Preserve the plate text, bumper, trunk, grille, lights, and body paint."
    ),
    "rims": (
        "Replace ONLY all visible wheel rims with premium aftermarket split-spoke alloy wheels. "
        "Keep tire size, tire sidewalls, brake calipers, suspension stance, and all other car parts identical."
    ),
    "wheel": (
        "Replace ONLY all visible wheel rims with premium aftermarket split-spoke alloy wheels. "
        "Keep tire size, tire sidewalls, brake calipers, suspension stance, and all other car parts identical."
    ),
}
