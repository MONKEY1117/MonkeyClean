"""Stroke-selective enhancement for cleaned paper, before print scaling."""

from typing import TYPE_CHECKING

import cv2
import numpy as np

from .extraction import Pixels

if TYPE_CHECKING:
    from .paper import PaperSettings

# Sharpness, midtone darkening, noise suppression, fine strokes, monochrome.
PRESETS = {
    "自然增强": (32, 32, 25, True, False),
    "印刷增强": (65, 80, 35, True, False),
    "高清黑白": (78, 94, 55, True, True),
}


def enhance_text(image: Pixels, settings: "PaperSettings") -> Pixels:
    """Bound memory to strips. Preserve pure white and avoid dark sharpening rings."""
    if not settings.enhance:
        return image
    result = np.empty_like(image)
    height, width = image.shape[:2]
    amount = settings.sharpness / 100
    noise = settings.denoise / 100
    gain = settings.blackness / 100
    sigma = min(1.65, max(0.84, min(height, width) / 1250))
    for start in range(0, height, 384):
        end = min(height, start + 384)
        y = max(0, start - 12)
        tile = image[y : end + 12]
        ink = cv2.bitwise_not(cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY))
        if not ink.any():
            result[start:end] = 255
            continue
        base = ink.astype(np.float32)
        if noise:
            smooth = cv2.bilateralFilter(ink, 5, 12 + noise * 32, 1.3)
            base += noise * (smooth.astype(np.float32) - base)
        detail = base - cv2.GaussianBlur(base, (0, 0), sigma)
        signal = np.clip((base - 6) / 48, 0, 1)
        if settings.fine_lines:
            detail = np.maximum(detail, -base * 0.35)
        boosted = np.clip(base + amount * 1.65 * detail * signal, 0, 255)
        # Smooth bounded S curve for darkening midtones without filling letter counters.
        lifted = boosted + gain * 1.4 * signal * boosted * (1 - boosted / 255)
        if settings.monochrome:
            bw = np.clip((lifted - 85) * 1.65 + 85, 0, 255)
            lifted = np.maximum(bw, lifted * 0.75) if settings.fine_lines else bw
        if settings.fine_lines:
            lifted = np.maximum(lifted, ink * 0.75)
        adjusted = np.rint(np.clip(lifted, 0, 255)).astype(np.uint8)
        adjusted[ink == 0] = 0
        output = cv2.cvtColor(255 - adjusted, cv2.COLOR_GRAY2BGR)
        if settings.keep_color and not settings.monochrome:
            b, g, r = cv2.split(tile)
            chroma = cv2.subtract(cv2.max(cv2.max(b, g), r), cv2.min(cv2.min(b, g), r))
            # Preserve saturated stamps, including their antialiased margins.
            weight = cv2.dilate(chroma, np.ones((3, 3), np.uint8))
            weight = np.clip((weight.astype(np.float32) - 18) / 38, 0, 1)
            for channel in range(3):
                plane = output[:, :, channel]
                plane[:] = np.rint(
                    plane + (tile[:, :, channel].astype(np.float32) - plane) * weight
                )
        result[start:end] = output[start - y : end - y]
    return result
