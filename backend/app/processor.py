"""Image processing: wrap, recolor, gradient, and overlay operations."""
import cv2
import numpy as np


def _smooth_mask(mask: np.ndarray, ksize: int = 31, sigma: float = 7.0) -> np.ndarray:
    """Feather mask edges for smooth, natural blending between adjacent parts."""
    mask_f = mask.astype(np.float32)
    return np.clip(cv2.GaussianBlur(mask_f, (ksize, ksize), sigma), 0, 1)


def apply_wrap(image: np.ndarray, mask: np.ndarray, target_rgb: list[int],
               intensity: float = 0.9) -> np.ndarray:
    """Apply vinyl wrap / film recoloring using LAB color space.

    Works correctly on ANY base color including white, black, silver.
    Preserves: shadows, highlights, reflections, surface texture.
    Replaces: the actual color of the surface.

    Algorithm:
      1. Convert original to LAB (L = lightness, A/B = color)
      2. Take L channel from original (keeps all lighting detail)
      3. Take A,B channels from target color (sets the new color)
      4. Adjust L to account for target color brightness
      5. Blend back using the mask
    """
    h, w = image.shape[:2]

    # Smooth mask edges
    mask_smooth = _smooth_mask(mask)
    mask_3ch = np.stack([mask_smooth] * 3, axis=-1) * intensity

    # Convert to LAB
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float64)

    # Target color in LAB
    target_bgr = np.uint8([[[target_rgb[2], target_rgb[1], target_rgb[0]]]])
    target_lab = cv2.cvtColor(target_bgr, cv2.COLOR_BGR2LAB)[0][0].astype(np.float64)

    target_L = target_lab[0]
    orig_L = lab[:, :, 0]

    # Normalize original luminance to [0, 1] to use as a lighting map
    # This captures shadows, reflections, edges — everything we want to keep
    L_min = orig_L.min()
    L_max = orig_L.max()
    L_range = L_max - L_min if L_max > L_min else 1.0
    L_normalized = (orig_L - L_min) / L_range  # [0..1]

    # Apply target brightness modulated by original lighting
    # Dark target color (e.g. dark green) = lower overall L
    # Light target color (e.g. yellow) = higher overall L
    # Original texture (reflections, dents, edges) is preserved via L_normalized
    new_L = L_normalized * target_L * 1.1  # slight boost for vibrancy
    new_L = np.clip(new_L, 0, 255)

    # Build new LAB image
    new_lab = lab.copy()
    new_lab[:, :, 0] = new_L
    new_lab[:, :, 1] = target_lab[1]  # A channel (green-red)
    new_lab[:, :, 2] = target_lab[2]  # B channel (blue-yellow)

    new_bgr = cv2.cvtColor(np.clip(new_lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)

    # Blend
    result = image.astype(np.float64) * (1 - mask_3ch) + new_bgr.astype(np.float64) * mask_3ch
    return np.clip(result, 0, 255).astype(np.uint8)


def apply_gradient_wrap(image: np.ndarray, mask: np.ndarray,
                        color1_rgb: list[int], color2_rgb: list[int],
                        direction: str = "horizontal",
                        intensity: float = 0.9) -> np.ndarray:
    """Apply a gradient vinyl wrap across the masked area.

    direction: 'horizontal', 'vertical', 'diagonal'
    """
    h, w = image.shape[:2]

    # Build gradient interpolation factor t ∈ [0, 1]
    if direction == "vertical":
        t = np.linspace(0, 1, h, dtype=np.float64).reshape(h, 1)
        t = np.broadcast_to(t, (h, w))
    elif direction == "diagonal":
        tx = np.linspace(0, 1, w, dtype=np.float64).reshape(1, w)
        ty = np.linspace(0, 1, h, dtype=np.float64).reshape(h, 1)
        t = (tx + ty) / 2.0
    else:  # horizontal
        t = np.linspace(0, 1, w, dtype=np.float64).reshape(1, w)
        t = np.broadcast_to(t, (h, w))

    # Interpolate colors in BGR
    c1 = np.array([color1_rgb[2], color1_rgb[1], color1_rgb[0]], dtype=np.float64)
    c2 = np.array([color2_rgb[2], color2_rgb[1], color2_rgb[0]], dtype=np.float64)
    gradient_bgr = (c1[None, None, :] * (1 - t[:, :, None]) +
                    c2[None, None, :] * t[:, :, None]).astype(np.uint8)

    # Convert gradient to LAB for proper blending
    gradient_lab = cv2.cvtColor(gradient_bgr, cv2.COLOR_BGR2LAB).astype(np.float64)

    # Smooth mask
    mask_smooth = _smooth_mask(mask)
    mask_3ch = np.stack([mask_smooth] * 3, axis=-1) * intensity

    # Original in LAB
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float64)

    orig_L = lab[:, :, 0]
    L_min = orig_L.min()
    L_max = orig_L.max()
    L_range = L_max - L_min if L_max > L_min else 1.0
    L_normalized = (orig_L - L_min) / L_range

    # Apply gradient color with original lighting
    new_lab = lab.copy()
    new_lab[:, :, 0] = np.clip(L_normalized * gradient_lab[:, :, 0] * 1.1, 0, 255)
    new_lab[:, :, 1] = gradient_lab[:, :, 1]
    new_lab[:, :, 2] = gradient_lab[:, :, 2]

    new_bgr = cv2.cvtColor(np.clip(new_lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)

    result = image.astype(np.float64) * (1 - mask_3ch) + new_bgr.astype(np.float64) * mask_3ch
    return np.clip(result, 0, 255).astype(np.uint8)


def recolor_segment(image: np.ndarray, mask: np.ndarray, target_rgb: list[int]) -> np.ndarray:
    """Перекраска LAB-методом. Работает на любом исходном цвете."""
    return apply_wrap(image, mask, target_rgb)


def apply_texture(image: np.ndarray, mask: np.ndarray, texture: np.ndarray, opacity: float = 0.7) -> np.ndarray:
    """Apply a texture/pattern within the masked area."""
    h, w = image.shape[:2]

    tex_h, tex_w = texture.shape[:2]
    tiles_y = (h // tex_h) + 1
    tiles_x = (w // tex_w) + 1
    tiled = np.tile(texture, (tiles_y, tiles_x, 1))[:h, :w]

    mask_f = _smooth_mask(mask)
    mask_3ch = np.stack([mask_f] * 3, axis=-1)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float64) / 255.0
    gray_3ch = np.stack([gray] * 3, axis=-1)

    textured = tiled.astype(np.float64) * gray_3ch * 1.5
    textured = np.clip(textured, 0, 255)

    blended = image.astype(np.float64) * (1 - mask_3ch * opacity) + textured * (mask_3ch * opacity)
    return np.clip(blended, 0, 255).astype(np.uint8)


def create_overlay(image: np.ndarray, masks: list[dict], colors: list[tuple]) -> np.ndarray:
    """Create an image with colored semi-transparent mask overlays and contours."""
    overlay = image.copy()

    for i, mask_data in enumerate(masks):
        mask = mask_data["mask"]
        color = colors[i % len(colors)]
        mask_bool = mask > 0

        overlay[mask_bool] = (
            overlay[mask_bool].astype(np.float64) * 0.65 + np.array(color, dtype=np.float64) * 0.35
        ).astype(np.uint8)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(overlay, contours, -1, color, 2)

    return overlay


def create_mask_index_map(masks: list[dict], shape: tuple[int, int]) -> np.ndarray:
    """Create a mask index map where each pixel value = mask_id (1-indexed), 0 = background."""
    h, w = shape
    index_map = np.zeros((h, w), dtype=np.uint8)

    sorted_masks = sorted(enumerate(masks), key=lambda x: x[1]["area"], reverse=True)

    for idx, mask_data in sorted_masks:
        mask_bool = mask_data["mask"] > 0
        index_map[mask_bool] = idx + 1

    return index_map
