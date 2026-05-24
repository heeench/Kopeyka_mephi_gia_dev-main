"""
Шаблоны промптов для локального FLUX.2 Dev.

Здесь только текстовые конструкторы — никаких сетевых вызовов.
Используются модулем backend.flux_engine при формировании условия
для генерации.
"""

import json


# ── UNIVERSAL TEXT PRESERVATION CLAUSE ───────────────────────────────────────
# Вставляется во все промты: модель склонна перерисовывать текст
# на изображении (номерные знаки, логотипы, надписи), что недопустимо.
_TEXT_LOCK = (
    "ABSOLUTE TEXT PRESERVATION RULE: Do NOT alter, redraw, hallucinate, remove, "
    "or in any way change any text, lettering, numbers, or symbols visible in the image. "
    "This includes: license plates, brand badges/emblems/logos, model name lettering "
    "on body panels or trunk, decals, stickers, tire sidewall text, instrument cluster "
    "readouts, interior labels, and any other text anywhere on the car or in the scene. "
    "Every character must remain pixel-accurate to the original. "
)

# ── WRAP / COLOR CHANGE ──────────────────────────────────────────────────────

def get_wrap_prompt_simple(
    color_name: str,
    color_description: str,
    finish_name: str = "Gloss",
) -> str:
    """
    Простой текстовый промпт для diffusion-движка.
    Используется по умолчанию — стабильнее JSON-варианта.
    """
    finish_desc = {
        "Gloss": "high-gloss mirror-like finish with strong reflections and shine",
        "Matte": "fully matte finish with zero sheen, flat and velvety surface that absorbs light",
        "Satin": "satin finish with subtle low sheen, between matte and gloss",
    }.get(finish_name, "standard automotive finish")

    return (
        f"Apply a {finish_name.lower()} vinyl wrap to the entire car body. "
        f"New color: {color_name}. {color_description}. "
        f"Finish: {finish_desc}. "
        f"Paint all body panels uniformly: hood, doors, fenders, roof, trunk, bumpers. "
        f"Do NOT change rocker panels, side sills, or side mirrors — leave them exactly as in the original. "
        f"{_TEXT_LOCK}"
        f"Photorealistic result, preserve original shadows and panel lines."
    )


def get_wrap_prompt(
    color_name: str,
    color_description: str,
    finish_name: str = "Gloss",          # "Gloss" | "Matte" | "Satin"
    brand_name: str = "3M",              # "3M" | "Avery" | "KPMF" | "TeckWrap"
    original_color: str = "unknown",     # исходный цвет авто
) -> str:
    """
    Расширенный JSON-промпт для diffusion-движка.
    Включает финиш, бренд плёнки и описание исходного цвета.
    """
    finish_lower = finish_name.lower()
    is_matte_or_satin = finish_lower in ("matte", "satin")
    is_gloss = finish_lower == "gloss"

    # finish description
    if is_matte_or_satin:
        finish = "fully matte with zero sheen or gloss"
    elif is_gloss:
        finish = "high-gloss mirror-like finish with strong reflections"
    else:
        finish = "standard automotive finish"

    # surface texture
    if is_matte_or_satin:
        surface = "flat, velvety texture that absorbs light completely without any reflective spots or specular highlights"
    elif is_gloss:
        surface = "smooth, reflective surface with mirror-like clarity and depth"
    else:
        surface = "standard automotive surface"

    # reflections
    if is_matte_or_satin:
        reflections = f"transform all reflections on body panels to appear softly diffused and non-shiny, as if on a true matte {color_name.lower()} surface"
    elif is_gloss:
        reflections = "maintain crisp, clear reflections appropriate for high-gloss finish"
    else:
        reflections = f"adjust reflections to match {finish_lower} finish characteristics"

    # highlights
    if is_matte_or_satin:
        highlights = "eliminate any glossy highlights, replace with flat light absorption"
    elif is_gloss:
        highlights = "create bright, sharp highlights with strong specular reflection"
    else:
        highlights = f"adjust highlights to match {finish_lower} finish"

    # style_name
    if finish_lower == "satin":
        style_name = f"Fully Matte {color_name} Automotive Finish"
    else:
        style_name = f"Fully {finish_name} {color_name} Automotive Finish"

    orig_color_str = f"{finish_lower} {original_color}"
    target = f"all visible painted body panels of the car (originally {orig_color_str})"

    negative_elements = [
        f'"no remnants of original {original_color} color on recolored panels"',
        '"no added objects, text, logos, or modifications to non-paint elements"',
    ]
    if is_matte_or_satin:
        negative_elements.append('"no glossy remnants or shine anywhere on recolored panels"')
    elif is_gloss:
        negative_elements.append('"maintain appropriate shine throughout recolored panels"')
    else:
        negative_elements.append('"no unwanted finish variations"')

    neg_str = ",\n    ".join(negative_elements)

    prompt_json = f"""{{
  "style_name": "{style_name}",
  "edit_mode": "color_and_finish",
  "object_analysis": {{
    "target": "{target}",
    "original_color": "{orig_color_str}",
    "new_color": "{color_description}",
    "preserve_silhouette": true,
    "preserve_details": "keep all shadows, panel gaps, badges, windows, wheels, rims, tires, brake calipers, lights, and environmental reflections intact"
  }},
  "material_properties": {{
    "finish": "{finish}",
    "surface": "{surface}",
    "uniformity": "absolute consistency across all targeted body panels (front, sides, roof, rear), especially on curved surfaces"
  }},
  "lighting_adjustment": {{
    "reflections": "{reflections}",
    "shadows": "preserve original shadows unchanged",
    "highlights": "{highlights}"
  }},
  "background": {{
    "type": "unchanged from original"
  }},
  "rendering": {{
    "style": "photorealistic photograph",
    "resolution": "match original",
    "composition": "no cropping, extending, or reframing; maintain exact original layout",
    "hidden_areas": "leave any hidden or out-of-view parts untouched"
  }},
  "negative_elements": [
    {neg_str}
  ]
}}"""

    return f"Retexture and recolor the attached image based on the JSON below:\n{prompt_json}\n\n{_TEXT_LOCK}"


# ── PATTERN WRAP ─────────────────────────────────────────────────────────────

def get_pattern_prompt(description: str = "",
                       pattern_color: str = "",
                       body_color: str = "",
                       finish_name: str = "Gloss") -> str:
    finish_visual = {
        "Gloss":  "high-gloss mirror-like finish with strong reflections",
        "Matte":  "100% matte flat finish, zero shine, zero specular highlights",
        "Satin":  "satin finish, low subtle sheen, no mirror-like reflections",
    }.get(finish_name, "standard finish")

    lines = [
        "Using the reference image, apply the visual pattern or texture shown in it "
        "as a vinyl wrap across all painted body panels of this car: "
        "hood, roof, doors, fenders, trunk, bumpers.",
        "Tile or scale the pattern to cover the panels evenly.",
        f"Finish: {finish_name.lower()} — {finish_visual}.",
    ]
    if description.strip():
        lines.append(f"Pattern: {description.strip()}.")
    if pattern_color.strip():
        lines.append(f"Pattern color: {pattern_color.strip()}.")
    if body_color.strip():
        lines.append(f"Body background color: {body_color.strip()}.")
    lines.append(
        "Keep unchanged: wheels, tires, windows, lights, bumpers chrome, "
        "interior, license plates, background. Photorealistic result."
    )
    lines.append(_TEXT_LOCK)
    return " ".join(lines)


# ── PARTS REPLACEMENT ────────────────────────────────────────────────────────

_PARTS_BASE = {
    "front_bumper": (
        "Replace the front bumper of this car with a sporty aftermarket M-Sport style front bumper. "
        "The new bumper must have aggressive lower air intakes, sporty splitter, and a performance aesthetic. "
        "Match the exact body color of the car. The bumper must fit perfectly to the car body with clean panel gaps. "
        "Everything else — headlights, hood, fenders, wheels, interior, background — stays 100% identical."
    ),
    "rear_bumper": (
        "Replace the rear bumper of this car with a sporty aftermarket rear bumper featuring a diffuser. "
        "The new bumper should have a carbon fiber or body-colored diffuser element at the bottom. "
        "Match the exact body color of the car. Everything else stays 100% identical."
    ),
    "hood": (
        "Replace the hood of this car with a vented performance hood. "
        "The new hood should have hood vents or a scoop for a sporty look, finished in carbon fiber or body color. "
        "The fit must be perfect with clean panel gaps on both sides. "
        "Everything else — windshield, fenders, lights, wheels, background — stays 100% identical."
    ),
    "spoiler": (
        "Add a sporty rear trunk lid spoiler to this car. "
        "The spoiler should be a lip or duck-tail style, color-matched to the car body. "
        "It must look factory-fitted on top of the trunk lid. "
        "Everything else on the car and background stays 100% identical."
    ),
    "widebody": (
        "Add a wide body kit to this car — flared front and rear fenders and side skirts. "
        "The wide body kit should be color-matched to the car body and look professionally installed. "
        "The fender flares should extend the wheel arches by 30–50mm on each side. "
        "Everything else — roof, windows, lights, wheels, background — stays 100% identical."
    ),
    "skirts": (
        "Add sporty side skirts to this car along the lower rocker panels on both sides. "
        "The side skirts should be color-matched to the car body and look factory-fitted. "
        "Everything else stays 100% identical."
    ),
    "grille_sport": (
        "Replace the front grille of this car with a sporty honeycomb mesh grille in gloss black. "
        "The new grille should have a fine honeycomb pattern and fit exactly in the same grille opening. "
        "Keep the surrounding bumper, headlights, and all other parts identical."
    ),
    "headlights": (
        "Replace the headlights of this car with modern LED matrix-style headlights with black inner housing. "
        "The new headlights must fit exactly in the same headlight openings, same shape. "
        "Keep the surrounding bumper, hood, fenders, and all other parts identical."
    ),
    "rims": (
        "Replace all four wheel rims of this car with premium aftermarket split-spoke alloy wheels. "
        "The new rims should have a multi-spoke or split-spoke design, same diameter and fitment as the originals. "
        "Keep the tire size, brake calipers, and all other parts of the car identical. "
        "The rims should look polished and high-end, photorealistic."
    ),
}

def get_rims_ref_prompt(custom_text: str = "") -> str:
    """Промпт для замены дисков с референсом через /web/reangle.
    Явно запрещаем поворот авто — только перенос геометрии дисков."""
    custom_note = f" {custom_text.strip()}" if custom_text.strip() else ""
    return (
        "IMAGE EDITING TASK — wheel spoke geometry transfer only, NOT a color change or viewpoint change. "
        "The REFERENCE IMAGE shows a specific wheel/rim spoke design. "
        "Replace the rims on ALL visible wheels of the car in the MAIN IMAGE with rims that have "
        "the EXACT same spoke pattern, number of spokes, spoke shape, and center cap design "
        "as shown in the reference image. "
        "CRITICAL COLOR RULES: "
        "DO NOT copy the colors from the reference image. "
        "The new rims must use the same color/finish as the ORIGINAL rims on the car in the main image. "
        "IGNORE any red, colored, or unusual tones in the reference — only copy the 3D spoke geometry. "
        "The tires must remain black rubber. "
        "The car's viewing angle, camera position, body color, brake calipers, and background must "
        "stay IDENTICAL to the original. Only the spoke pattern/design changes."
        f"{custom_note} "
        f"{_TEXT_LOCK}"
        "Photorealistic result."
    )


_PART_LABELS = {
    "front_bumper": "front bumper", "rear_bumper": "rear bumper",
    "hood": "hood", "spoiler": "rear spoiler", "widebody": "wide body kit",
    "skirts": "side skirts", "grille_sport": "front grille",
    "headlights": "headlights", "rims": "wheel rims",
}


def get_parts_prompt(part: str, custom_text: str = "", has_ref: bool = False) -> str:
    custom_note = f" {custom_text.strip()}" if custom_text.strip() else ""
    if has_ref:
        # Специальный промпт для дисков с референсом — точный перенос геометрии без цвета
        if part == "rims":
            return get_rims_ref_prompt(custom_text)
        label = _PART_LABELS.get(part, part.replace("_", " "))
        return (
            f"Replace the {label} on this car with the one shown in the reference image. "
            f"Match its shape and design exactly.{custom_note} "
            f"Keep everything else on the car unchanged. {_TEXT_LOCK}Photorealistic result."
        )
    base = _PARTS_BASE.get(part, f"Replace the {part} of this car with a sporty aftermarket version.")
    return f"{base}{custom_note} {_TEXT_LOCK}Photorealistic result, preserve original lighting and shadows."


# ── BLACKOUT / CHROME DELETE ─────────────────────────────────────────────────

BLACKOUT_PROMPTS = {
    "all": """You are an expert automotive photo editor. Your task is to perform a full chrome delete on this car — blackout ALL chrome and silver trim elements simultaneously.

Target elements (ALL of these must be changed):
- Window surrounds and moldings (frames around all windows)
- Body side trim strips and moldings
- Door handle surrounds and chrome accents
- Front grille mesh, slats, bars, and surrounding frame
- Front bumper chrome trim strips and accent pieces
- Trunk lid chrome trim strip or garnish
- Rear chrome moldings and accent strips
- Chrome surround of the license plate area
- Both side mirror housings/caps

Critical rules:
- Change ALL of the above elements to gloss or matte black in a single pass
- Do NOT change the main body color, windows, wheels, taillights, headlights, or background
- The result should look like a factory-executed full chrome delete package
- Preserve all original lighting conditions and photorealistic quality
- Output must be photorealistic""",

    "trims": """You are an expert automotive photo editor. Your task is to blackout (darken to matte/gloss black) ALL exterior trim pieces on this car.

Target elements to blackout:
- Window surrounds and moldings (the frames around all windows)
- Body side trim strips and moldings
- Door handle surrounds
- Any chrome or silver accent strips on the body

Critical rules:
- Change ONLY the trim/molding elements to gloss or matte black
- Do NOT change the main body color, windows, wheels, lights, or background
- The result should look factory-fitted, not painted over
- Preserve all original lighting and reflections appropriate for black surfaces
- The car's overall shape and all other details must remain identical
- Output must be photorealistic""",

    "grille": """You are an expert automotive photo editor. Your task is to perform a chrome delete on the front grille of this car, replacing all chrome/silver elements with matte black or gloss black.

Target elements:
- Front grille mesh, slats, bars, and surrounding frame
- Any chrome accents on or immediately around the grille
- Grille badge surround (not the badge itself)

Critical rules:
- Change ONLY the grille chrome elements to black (matte or gloss black finish)
- Do NOT change the bumper color, headlights, hood, or any other body panel
- Do NOT alter the background or any other part of the car
- The result must look professionally executed, as if factory-installed
- Preserve original lighting conditions
- Output must be photorealistic""",

    "front_bumper": """You are an expert automotive photo editor. Your task is to perform a chrome delete on the front bumper trim of this car, replacing chrome/silver accents with matte black.

Target elements:
- Chrome trim strips on the front bumper
- Chrome accent pieces integrated into the bumper
- Chrome surrounds on bumper vents or openings (not the main bumper body)

Critical rules:
- Change ONLY the chrome trim accents on the bumper to matte black
- Do NOT change the main bumper color, grille, headlights, or hood
- The result must look clean and factory-fitted
- Preserve original lighting and all other car details exactly
- Output must be photorealistic""",

    "trunk": """You are an expert automotive photo editor. Your task is to perform a chrome delete on the trunk/rear area trim of this car, replacing chrome elements with matte black.

Target elements:
- Trunk lid chrome trim strip or garnish
- Rear chrome moldings and accent strips
- Chrome surround of the license plate area
- Any chrome lettering or badge frames on the rear (not the badges themselves)

Critical rules:
- Change ONLY the chrome trim pieces to matte or gloss black
- Do NOT change taillights, bumper, badges, or body panel colors
- The result must look professionally done
- Preserve all lighting and other details exactly
- Output must be photorealistic""",

    "roof": """You are an expert automotive photo editor. Your task is to paint the roof of this car in gloss black (a "black roof" or "contrast roof" mod).

Target elements:
- The entire roof panel from the windshield header to the rear window
- Include the A-pillars, B-pillars, and C-pillars if they are body-colored (paint them black too)
- The roof rails if present

Critical rules:
- Paint ONLY the roof (and pillars) to gloss black
- Do NOT change any other body panels, windows, or interior
- The gloss black roof must have appropriate reflections and highlights
- The transition/line between roof and body color must be clean and sharp
- Preserve all other details exactly
- Output must be photorealistic""",

    "mirrors": """You are an expert automotive photo editor. Your task is to paint the side door mirrors of this car in gloss black.

Target elements:
- Both left and right side mirror housings/caps
- The entire mirror cap/housing exterior

Critical rules:
- Paint ONLY the mirror housings to gloss black
- Do NOT change the mirror glass, door panels, or any other part of the car
- The gloss black mirrors must have appropriate shine and reflections
- Both mirrors must be consistently colored
- Preserve all other details exactly
- Output must be photorealistic""",
}


def get_blackout_prompt(target: str = "all") -> str:
    """Возвращает blackout-промт с _TEXT_LOCK."""
    base = BLACKOUT_PROMPTS.get(target, BLACKOUT_PROMPTS["all"])
    return base + "\n" + _TEXT_LOCK


def get_reangle_prompt(view: str = "", lighting: str = "") -> str:
    """Возвращает reangle/lighting промт с _TEXT_LOCK."""
    if view and view in REANGLE_VIEWS:
        return REANGLE_VIEWS[view] + " " + _TEXT_LOCK
    if lighting and lighting in REANGLE_LIGHTING:
        return REANGLE_LIGHTING[lighting] + " " + _TEXT_LOCK
    return ""


# ── RIMS COLOR ────────────────────────────────────────────────────────────────

def get_rims_prompt(color_name: str, hex_color: str) -> str:
    """Prompt for wheel/rim color change."""
    return f"""You are an expert automotive photo editor. Your task is to change the color of ALL wheels/rims on this car.

New rim color: {color_name} ({hex_color})

Critical rules:
- Change the color of ALL visible wheels/rims to {color_name}
- Apply the color to the entire wheel face (spokes, barrel rim face)
- Do NOT change the tires (keep them black rubber)
- Do NOT change the car body, brakes, or any other part
- If the color is chrome/silver, apply a metallic mirror-like finish
- If the color is matte/dark, apply an appropriate flat finish
- Preserve the wheel design, spoke pattern, and center cap details
- All four visible wheels must be consistently colored
- Preserve all original lighting and shadows
- Output must be photorealistic
- {_TEXT_LOCK}"""


RIM_COLORS = [
    {"name": "Black", "value": "#000000"},
    {"name": "White", "value": "#FFFFFF"},
    {"name": "Chrome", "value": "#E0E0E0"},
    {"name": "Gunmetal", "value": "#808080"},
    {"name": "Dark Graphite", "value": "#4A4A4A"},
    {"name": "Bronze", "value": "#CD7F32"},
    {"name": "Dark Gold", "value": "#B8860B"},
    {"name": "Red", "value": "#FF0000"},
    {"name": "Deep Blue", "value": "#0066CC"},
    {"name": "Navy Blue", "value": "#1E3A8A"},
    {"name": "Dark Burgundy", "value": "#4A1C1C"},
    {"name": "Military Green", "value": "#2D5016"},
]


# ── WINDOW TINT ───────────────────────────────────────────────────────────────

def get_tint_prompt(side_vlt: int = None, windshield_vlt: int = None) -> str:
    """
    Prompt for window tinting.
    VLT = Visible Light Transmission percentage (lower = darker).
    side_vlt: tint darkness for side windows (5=limo, 20=dark, 35=medium, 50=light)
    windshield_vlt: tint darkness for windshield
    """
    side_desc = _vlt_description(side_vlt) if side_vlt is not None else None
    wind_desc = _vlt_description(windshield_vlt) if windshield_vlt is not None else None

    tint_instructions = []
    if side_desc:
        tint_instructions.append(f"Side windows (doors + rear): {side_vlt}% VLT — {side_desc}")
    if wind_desc:
        tint_instructions.append(f"Windshield: {windshield_vlt}% VLT — {wind_desc}")

    tint_text = "\n".join(f"- {t}" for t in tint_instructions)

    return f"""You are an expert automotive photo editor. Your task is to apply window tint film to this car's windows.

Tint specifications:
{tint_text}

VLT (Visible Light Transmission) guide: 5% = limo/very dark, 20% = dark, 35% = medium, 50% = light.

Critical rules:
- Apply the tint as a semi-transparent dark overlay on the specified windows only
- The tint should look like professional window film — uniform, smooth, no streaks
- You can still see through the windows (unless 5% VLT) but they should appear darker
- Do NOT change the car body color, wheels, or any exterior panel
- Do NOT change the background
- Preserve all reflections on the glass surface (tint goes UNDER the reflections)
- The tint must appear consistent and professional
- Output must be photorealistic
- {_TEXT_LOCK}"""


def _vlt_description(vlt: int) -> str:
    if vlt <= 5:
        return "limo tint (nearly opaque, very dark black)"
    elif vlt <= 15:
        return "very dark tint (almost opaque)"
    elif vlt <= 25:
        return "dark tint (cannot clearly see inside)"
    elif vlt <= 35:
        return "medium tint (popular street legal level)"
    elif vlt <= 50:
        return "light tint (subtle darkening, see-through)"
    else:
        return "very light tint (barely noticeable)"


# ── REANGLE / VIEW CHANGE ─────────────────────────────────────────────────────

REANGLE_VIEWS = {
    "front": "Using the provided image, generate a direct front view of the identical car. It is crucial that the model, color, headlights, grille, badges, and all specific details remain the exact same as the original image, just shown from directly in front.",
    "front_3q": "Using the provided image, generate a front three-quarter (3/4) view of the identical car. It is crucial that the model, color, headlights, grille, wheels, and all specific details remain the exact same as the original image.",
    "side": "Using the provided image, generate a full side profile view of the identical car. It is crucial that the model, color, wheels, and all specific details (like decals, spoilers, or trim) remain the exact same as the original image, just shown from a 90-degree side angle.",
    "rear_3q": "Using the provided image, generate a rear three-quarter (3/4) view of the identical car. It is crucial that the model, color, taillights, wheels, and all specific details remain the exact same as the original image.",
    "rear": "Using the provided image, generate a direct rear view of the identical car. It is crucial that the model, color, taillights, exhaust, badges, and all specific details remain the exact same as the original image, just shown from directly behind.",
}

REANGLE_LIGHTING = {
    "shadow": "Change the lighting of this scene to bright daytime, but with the car positioned entirely within a soft, expansive shadow. The background environment must remain exactly the same as in the original photo. Only the time of day and its corresponding lighting should change. The overall scene should be clearly bright and sunny in the background, with strong light visible on surrounding elements (if applicable), but the car must be enveloped in a soft, diffused shadow, as if under a large cloud, a building's shade, or a tree canopy. This should result in minimal, very soft shadows on the car itself, with its surfaces appearing more evenly lit and less reflective than in direct sun, emphasizing its color and form without harsh highlights. Crucial: Do not alter the car's model, color, or any of its features. The background's physical elements must also remain identical. Only the intensity, direction, and quality of the light on the existing scene should be changed to simulate the car being in daytime shadow while the surrounding environment remains bright.",

    "sunrise": "Change the lighting of this scene to early morning sunrise (dawn). The background environment must remain exactly the same as in the original photo. Only the time of day and its corresponding lighting should change. The light should be extremely soft, low-angle, and gently warming. Hints of cool blue or purple should be present in the shadowed areas, contrasting with the soft, golden light hitting the car. The scene should appear fresh, possibly with a subtle mist or haze in the distance. Crucial: The car itself—its model, color, and all details—must remain exactly the same. The background's objects and structure must also stay the same. Only the lighting and atmospheric mood of the existing scene should be altered to reflect sunrise.",

    "rain": "Change the lighting of this scene to a darker, moody overcast evening, making all surfaces appear thoroughly wet. The background environment must remain exactly the same as in the original photo. Only the time of day and its corresponding lighting should change. The light level should be significantly reduced (late twilight/early evening), but the light that remains should be highly diffused and soft, typical of a heavy overcast sky, creating minimal, vague shadows. The entire scene must be moody, with slightly desaturated colors and a cool color cast. Crucially, all surfaces (roads, pavement, car body) must reflect light as if they are glistening with water, and the car's paint should appear darker and more reflective due to the wetness. Introduce visible puddles where appropriate. Subtle, localized light sources (streetlights, if present, or distant lights) should create soft, glowing reflections on the wet surfaces. Crucial: Do not alter the car's model, color, or any of its features. The background's physical elements must also remain identical. Only the intensity, color temperature, and atmospheric mood of the light, along with the added visual effect of rain and wetness on the existing scene, should be changed to simulate a moody, overcast evening.",

    "night": "Change the lighting of this scene to night with intense, focused overhead spotlights AND soft frontal fill light. The background environment must remain exactly the same as in the original photo. Only the time of day and its corresponding lighting should change. The scene should be dark, as if it's late evening or night. The car must be dramatically lit by one or more powerful spotlights from above, creating sharp highlights on the top surfaces and strong cast shadows. Additionally, a soft, broad light source should illuminate the car from the direction of the camera's perspective (frontal light). This frontal light should gently fill in the shadows on the front and side panels facing the camera, ensuring the car's details are visible without washing out the overhead shadows. The light should be bright and possibly cool in tone, emphasizing the car's form. Crucial: Do not change the car's model, color, paint, wheels, or the actual structural elements/objects of the background environment in any way. Only the illumination of the existing scene should be altered to simulate this dual-source, spotlighted night scene.",

    "midday": "Change the lighting of this scene to intense, direct midday sun, with the car directly exposed to bright sunshine. The background environment must remain exactly the same as in the original photo. Only the time of day and its corresponding lighting should change. The scene should be lit by a very strong, high-angle sun, creating extremely sharp, well-defined, and dark shadows directly beneath and around the car. The car's upper surfaces and panels facing the sun should have brilliant, crisp highlights and reflections, showcasing its contours and paintwork in vivid detail. The overall impression should be that of a clear, cloudless, very sunny day with maximum light intensity on the subject. Crucial: Do not alter the car's model, color, or any of its features. The background's physical elements must also remain identical. Only the intensity, direction, and color temperature of the light on the existing scene should be changed to simulate intense, direct midday sunlight.",
}


# ── WHEEL SWAP ───────────────────────────────────────────────────────────────
# Тематические наборы для контролируемой замены дисков:
# fitment / finish / wheel_size — три независимых оси.

WHEELBLEND_FITMENT = {
    "lowered": "Lower the car 3 inches on coilover suspension (aggressive stance).",
    "lifted":  "Raise the car 2-3 inches.",
    "slammed": "Set slammed ride height, sitting extremely low to the ground.",
    "extreme-lifted": "Raise the car dramatically (around 5-8 inches) for off-road stance.",
    "stock":   "",
}

# Финиш диска
WHEELBLEND_FINISH = {
    "GLOSS":     "glossy mirror-like finish with strong reflections",
    "MATTE":     "fully matte flat finish with zero shine",
    "SATIN":     "satin finish with subtle low sheen",
    "CHROME":    "chrome mirror finish, highly reflective silver",
    "BRUSHED":   "brushed metal finish with fine directional texture",
    "POLISHED":  "polished to a near-mirror shine",
    "ANODIZED":  "anodized aluminum finish",
    "DIAMOND":   "diamond-cut finish with machine-faced facets",
    "BRONZE":    "warm bronze metallic finish",
    "ANTHRACITE":"dark anthracite grey metallic",
}

# Размер диска
WHEELBLEND_WHEEL_SIZE = {
    "EXTRA_SMALL": "outer diameter roughly 30-40% smaller than stock",
    "SMALL":       "roughly 10-15% smaller than stock",
    "MEDIUM":      "match stock-like proportions",
    "LARGE":       "roughly 10-15% larger than stock",
    "EXTRA_LARGE": "outer diameter roughly 30-40% larger than stock",
}


def get_wheelswap_prompt(
    finish: str = "GLOSS",
    wheel_size: str = "MEDIUM",
    fitment: str = "stock",
    caliper_color: str = "#B7B7B7",
    custom_prompt: str = "",
) -> str:
    """
    Промпт для замены дисков. Используется вместе с маской колёс
    от локального YOLOv11n-seg.
    """
    finish_desc = WHEELBLEND_FINISH.get(finish, "glossy finish")
    size_desc   = WHEELBLEND_WHEEL_SIZE.get(wheel_size, "stock proportions")
    fitment_txt = WHEELBLEND_FITMENT.get(fitment, "")

    parts = [
        "Replace the wheel rims on ALL visible wheels of this car with premium aftermarket alloy wheels.",
        f"New rim finish: {finish_desc}.",
        f"Wheel size: {size_desc}.",
        "The new rims should have a multi-spoke or split-spoke design, photorealistic.",
        f"Brake calipers color: {caliper_color}.",
        "Keep the tires black rubber, preserve tire sidewall height.",
        "Keep all other car details identical — body, windows, lights, background.",
    ]
    if fitment_txt:
        parts.append(fitment_txt)
    if custom_prompt.strip():
        parts.append(custom_prompt.strip())
    parts.append("Photorealistic result, preserve original lighting and shadows.")
    parts.append(_TEXT_LOCK)
    return " ".join(parts)


# ── WRAP COLORS LIST ──────────────────────────────────────────────────────────

WRAP_COLORS = [
    # Reds
    {"name": "Gloss Hot Rod Red", "value": "hot_rod_red", "description": "Exceptionally luminous and pure red"},
    {"name": "Gloss Dragon Fire Red", "value": "dragon_fire_red", "description": "Dynamic, high-chroma red"},
    {"name": "Gloss Red Metallic", "value": "red_metallic", "description": "Gorgeous deep mid to dark metallic red"},
    # Oranges
    {"name": "Gloss Bright Orange", "value": "bright_orange", "description": "Vivid, light-toned orange"},
    {"name": "Gloss Fiery Orange", "value": "fiery_orange", "description": "Vibrant, high-gloss reddish-orange"},
    {"name": "Gloss Deep Orange", "value": "deep_orange", "description": "Bold, bright orange with a profound gloss"},
    {"name": "Gloss Liquid Copper", "value": "liquid_copper", "description": "Vibrant, metallic copper-orange"},
    # Yellows
    {"name": "Gloss Lucid Yellow", "value": "lucid_yellow", "description": "Ultra-intense, fluorescent highlighter yellow"},
    {"name": "Gloss Bright Yellow", "value": "bright_yellow", "description": "Bright, vibrant yellow with a glossy sheen"},
    {"name": "Gloss Sunflower", "value": "sunflower", "description": "Ultra-vibrant, golden sunflower yellow"},
    # Greens
    {"name": "Gloss Light Green", "value": "light_green", "description": "Ultra-intense, fluorescent highlighter green"},
    {"name": "Gloss Kelly Green", "value": "kelly_green", "description": "Vivid, highly saturated emerald-green"},
    {"name": "Gloss Green Envy", "value": "green_envy", "description": "Bold, high-impact metallic green"},
    # Blues/Teals
    {"name": "Vibrant Gloss Atomic Teal", "value": "atomic_teal", "description": "Bright, mid-tone cyan-teal"},
    {"name": "Gloss Sky Blue", "value": "sky_blue", "description": "Bright, airy sky blue"},
    {"name": "Gloss Intense Blue", "value": "intense_blue", "description": "Vibrant, electric blue"},
    {"name": "Gloss Blue Fire", "value": "blue_fire", "description": "Intense mid-bright blue with fiery gradients"},
    {"name": "Gloss Cosmic Blue", "value": "cosmic_blue", "description": "Ethereal, mid-to-deep blue"},
    {"name": "Gloss Blue Metallic", "value": "blue_metallic", "description": "Shimmering mid-tone blue metallic"},
    {"name": "Gloss Midnight Blue", "value": "midnight_blue", "description": "Deep, very dark navy blue"},
    # Purples
    {"name": "Gloss Blue Raspberry", "value": "blue_raspberry", "description": "Profound, velvety blue with purple undertones"},
    {"name": "Gloss Fierce Fuchsia", "value": "fierce_fuchsia", "description": "Bold, mid-bright fuchsia purple"},
    {"name": "Gloss Plum Explosion", "value": "plum_explosion", "description": "Vivid, mid-tone bold purple"},
    # Whites/Silvers/Grays
    {"name": "Gloss White", "value": "white", "description": "Pure, uniform white"},
    {"name": "Gloss White Aluminum", "value": "white_aluminum", "description": "Light, metallic white-gray"},
    {"name": "Gloss Sterling Silver", "value": "sterling_silver", "description": "Cool, mid-light silver"},
    {"name": "Gloss Storm Gray", "value": "storm_gray", "description": "Neutral, mid-dark gray"},
    {"name": "Gloss Anthracite", "value": "anthracite", "description": "Medium-dark gray"},
    {"name": "Gloss Charcoal Metallic", "value": "charcoal_metallic", "description": "Deep metallic gunmetal gray"},
    # Blacks
    {"name": "Gloss Black", "value": "black", "description": "Deep, uniform gloss black"},
    {"name": "Gloss Ember Black", "value": "ember_black", "description": "Deep glossy black with reddish-brown tones"},
    # Special/Flip
    {"name": "Gloss Flip Psychedelic", "value": "flip_psychedelic", "description": "Ultra high gloss holographic rainbow"},
    {"name": "Gloss Flip Deep Space", "value": "flip_deep_space", "description": "Iridescent chameleon wrap"},
    {"name": "Gloss Flip Ghost Pearl", "value": "flip_ghost_pearl", "description": "Shimmering pearl whites with color shift"},
    # Satin
    {"name": "Satin Black", "value": "satin_black", "description": "Deep, uniform matte black"},
    {"name": "Satin White", "value": "satin_white", "description": "Clean, bright matte white"},
    {"name": "Satin Pearl White", "value": "pearl_white", "description": "Classic, matte white with pearlescent shimmer"},
    {"name": "Satin Perfect Blue", "value": "perfect_blue", "description": "Pure, vibrant matte blue"},
    {"name": "Satin Dark Gray", "value": "dark_gray", "description": "Deep, dark matte gray"},
    {"name": "Satin Battleship Gray", "value": "battleship_gray", "description": "Soft, muted matte light gray"},
    {"name": "Satin Apple Green", "value": "apple_green", "description": "Crisp, bright matte green"},
    {"name": "Satin Canyon Copper", "value": "canyon_copper", "description": "Rich, metallic matte copper"},
    {"name": "Satin Ocean Shimmer", "value": "ocean_shimmer", "description": "Vibrant, cool-toned turquoise matte"},
]


# ── INTERIOR ──────────────────────────────────────────────────────────────────

INTERIOR_ELEMENT_LABELS = {
    "seats":   "car seats",
    "wheel":   "steering wheel",
    "doors":   "door panels",
    "ceiling": "headliner / ceiling",
    "dash":    "dashboard",
    "console": "center console",
    "shifter": "gear shifter",
    "trim":    "interior trim inserts",
}

INTERIOR_MATERIALS = {
    "leather":   "full-grain leather",
    "alcantara": "Alcantara suede microfiber",
    "eco":       "eco-leather / vinyl",
    "carbon":    "carbon fiber",
    "wood":      "wood veneer",
    "metal":     "brushed metal / aluminum",
}

_INTERIOR_HARD = {"carbon", "wood", "metal"}


_ALL_INTERIOR_PARTS = (
    "seats, door panels, dashboard, center console, steering wheel rim, "
    "headliner, gear shifter, and all decorative trim inserts"
)


def _render_zone_block(label: str, cfg: dict, has_stitch: bool = True) -> str:
    mat    = cfg.get("mat", "original")
    color  = cfg.get("color", "")
    stitch = cfg.get("stitch", "")
    if mat == "original":
        line = f"  - {label}: keep ORIGINAL material and texture"
        if color:
            line += f", apply color {color}"
    else:
        mat_name = INTERIOR_MATERIALS.get(mat, mat)
        is_hard  = mat in _INTERIOR_HARD
        line = f"  - {label}: re-trim in {mat_name}"
        if color:
            line += f", color {color}"
        if has_stitch and stitch and stitch != "original" and not is_hard:
            line += f", {stitch} contrast stitching"
    return line + "."


def get_interior_prompt(
    element: str,
    material: str,
    stitch_color: str = "",
    ref_desc: str = "",
    custom_text: str = "",
    color_hex: str = "",
    include_wheel: bool = False,
    include_dash: bool = False,
    include_shifter: bool = False,
    door_zones: dict | None = None,
    seat_zones: dict | None = None,
) -> str:
    is_all   = element == "all"

    # Базовые части «весь салон» — всегда перекрашиваемые мягкие поверхности
    _base_parts = "seats, door panels, center console upholstery, armrests"
    if is_all:
        extra = []
        if include_wheel:
            extra.append("steering wheel rim")
        if include_dash:
            extra.append("dashboard leather/fabric sections")
        if include_shifter:
            extra.append("gear shifter knob")
        label = _base_parts + (", " + ", ".join(extra) if extra else "")
    else:
        label = INTERIOR_ELEMENT_LABELS.get(element, element.replace("_", " "))
    is_orig  = material == "original"
    is_hard  = material in _INTERIOR_HARD
    mat_name = INTERIOR_MATERIALS.get(material, material)

    ref_block = (
        f"REFERENCE SPECIFICATION (copy this design exactly):\n{ref_desc}\n\n"
        if ref_desc else ""
    )
    custom = f"{custom_text.strip()} " if custom_text.strip() else ""

    # ── Руль с референсом — прямое копирование как front_bumper ─────────
    if element == "wheel" and ref_desc:
        return (
            "IMAGE 1 is the car interior. IMAGE 2 is a reference steering wheel. "
            "TASK: Replace the steering wheel in IMAGE 1 with an exact copy of the steering wheel from IMAGE 2. "
            "Copy every detail from IMAGE 2 with pixel-level precision: "
            "rim shape, spoke count, spoke geometry, all materials, all colors, all textures, "
            "all stitching, all decorative inserts, all hub graphics, all buttons and paddles — "
            "everything visible on the steering wheel in IMAGE 2 must appear identically on the result. "
            "Do NOT change anything else in IMAGE 1: seats, dashboard, door panels, center console, "
            "headliner, glass, exterior, background, lighting. "
            f"{_TEXT_LOCK}"
            "Photorealistic result."
        )

    # ── Ветки с подзонами ────────────────────────────────────────────────
    if element == "doors" and door_zones:
        header = "SURGICAL INTERIOR EDIT — change ONLY the door panels (per-zone breakdown below)."
        surface = (
            "Apply the following per-zone treatment to the door panels:\n"
            + _render_zone_block("Soft upholstery panels", door_zones["soft"], has_stitch=True) + "\n"
            + _render_zone_block("Hard plastic door trim",  door_zones["hard"], has_stitch=False) + "\n"
        )
        color = stitch = ""
        preserve = (
            "PRESERVE UNCHANGED: seats, dashboard, center console, steering wheel, headliner, "
            "gear shifter, glass, exterior body panels, background, lighting direction, camera angle. "
        )
        return (
            f"{header}\n\n{ref_block}{surface}"
            f"Match the material texture, grain, and finish precisely. "
            f"{custom}{preserve}Photorealistic result."
        )

    if element == "seats" and seat_zones:
        header = "SURGICAL INTERIOR EDIT — change ONLY the car seats (per-zone breakdown below)."
        surface = (
            "Apply the following per-zone treatment to the seats:\n"
            + _render_zone_block("Center insert panel", seat_zones["center"],  has_stitch=True) + "\n"
            + _render_zone_block("Side bolsters",        seat_zones["bolster"], has_stitch=True) + "\n"
        )
        color = stitch = ""
        preserve = (
            "PRESERVE UNCHANGED: door panels, dashboard, center console, steering wheel, headliner, "
            "gear shifter, glass, exterior body panels, background, lighting direction, camera angle. "
        )
        return (
            f"{header}\n\n{ref_block}{surface}"
            f"Match the material texture, grain, and finish precisely. "
            f"{custom}{preserve}Photorealistic result."
        )

    # ── Обычные ветки ───────────────────────────────────────────────────
    # Header
    if is_all:
        header = "FULL INTERIOR RE-TRIM — change ALL interior elements simultaneously."
    else:
        header = f"SURGICAL INTERIOR EDIT — change ONLY the {label}. Do NOT alter any other part of the interior or exterior."

    # Surface instruction
    if is_orig:
        surface = (
            f"Keep the EXACT original material and texture of the {label}. Change ONLY the color. "
            if color_hex else
            f"Keep the EXACT original material, texture and finish of the {label}. Do NOT change the material. "
        )
    elif is_hard:
        surface = (
            f"Replace ALL interior surfaces ({label}) with {mat_name} finish. "
            if is_all else
            f"Replace the {label} surface with {mat_name} finish. "
        )
    else:
        surface = (
            f"Re-trim the ENTIRE interior in {mat_name}: {label}. "
            if is_all else
            f"Re-trim the {label} in {mat_name}. "
        )

    color = f"Apply the color {color_hex} uniformly. " if color_hex else ""

    if is_hard or is_orig:
        stitch = ""
    elif stitch_color:
        stitch = f"Use {stitch_color} contrast stitching on all seams. "
    else:
        stitch = "Preserve the original stitching color exactly as-is. "

    if is_all:
        skip_wheel   = "" if include_wheel   else "steering wheel (rim, spokes, hub, airbag cover), "
        skip_dash    = "" if include_dash    else "entire dashboard (ALL surfaces — hard plastic, soft leather inserts, instrument cluster, infotainment screen, vents, trim strips), "
        skip_shifter = "" if include_shifter else "gear shifter knob, "
        preserve = (
            f"PRESERVE UNCHANGED — do NOT recolor or reupholster ANY of these: "
            f"{skip_wheel}{skip_dash}{skip_shifter}"
            f"headliner, carpets, seatbelts, all hard plastic trim, "
            f"exterior body panels, glass, wheels, background, lighting direction, camera angle. "
        )
        # Добавляем zone breakdown для дверей и сидений если есть
        zone_suffix = ""
        if door_zones:
            zone_suffix += (
                "\nDoor panels — per-zone treatment:\n"
                + _render_zone_block("Soft upholstery", door_zones["soft"], True) + "\n"
                + _render_zone_block("Hard plastic trim", door_zones["hard"], False) + "\n"
            )
        if seat_zones:
            zone_suffix += (
                "\nSeats — per-zone treatment:\n"
                + _render_zone_block("Center insert", seat_zones["center"],  True) + "\n"
                + _render_zone_block("Side bolsters",  seat_zones["bolster"], True) + "\n"
            )
        surface += zone_suffix
    else:
        preserve = (
            "PRESERVE UNCHANGED: all other interior surfaces, dashboard, glass, exterior body panels, "
            "background, lighting direction, camera angle. "
        )

    return (
        f"{header}\n\n"
        f"{ref_block}"
        f"{surface}{color}{stitch}"
        f"Match the material texture, grain, and finish precisely. "
        f"{custom}"
        f"{preserve}"
        f"{_TEXT_LOCK}"
        f"Photorealistic result."
    )
