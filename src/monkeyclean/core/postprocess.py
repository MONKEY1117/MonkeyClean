"""Ink adjustments on a fresh output buffer. All inputs are read-only."""

import cv2
import numpy as np

from .extraction import Pixels
from .settings import Settings


def _grow(colors: Pixels, alpha: Pixels, radius: int) -> tuple[Pixels, Pixels]:
    """Copy color and opacity from the same strongest ink pixel, never from paper."""
    size = 2 * radius + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    grown = cv2.dilate(alpha, kernel)
    pending = grown > alpha
    result = colors.copy()
    h, w = alpha.shape
    # Iterate over at most 33 kernel offsets, not individual image pixels.
    offsets = sorted(
        zip(*np.nonzero(kernel), strict=True),
        key=lambda pos: (pos[0] - radius) ** 2 + (pos[1] - radius) ** 2,
    )
    for y, x in offsets:
        dy, dx = int(y) - radius, int(x) - radius
        if abs(dy) >= h or abs(dx) >= w or (dy == 0 and dx == 0):
            continue
        dst = np.s_[max(0, -dy) : min(h, h - dy), max(0, -dx) : min(w, w - dx)]
        src = np.s_[max(0, dy) : min(h, h + dy), max(0, dx) : min(w, w + dx)]
        take = pending[dst] & (grown[dst] == alpha[src])
        cv2.copyTo(colors[src], take.view(np.uint8), result[dst])
        pending[dst][take] = False
    return result, grown


def apply_ink(bgr: Pixels, alpha: Pixels, settings: Settings) -> Pixels:
    """Combine H×W×3 BGR and H×W opacity into independent straight BGRA uint8."""
    colors = bgr
    radius = abs(settings.thickness)
    if radius:
        size = 2 * radius + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
        if settings.thickness < 0:
            alpha = cv2.erode(alpha, kernel)
        elif settings.keep_color:
            colors, alpha = _grow(colors, alpha, radius)
        else:
            alpha = cv2.dilate(alpha, kernel)

    if settings.softness:
        sigma = 0.3 + 1.7 * settings.softness / 100
        weight = alpha.astype(np.float32)
        blurred = cv2.GaussianBlur(weight, (0, 0), sigma)
        if settings.keep_color:
            # Blur premultiplied channels individually to bound peak memory.
            out = np.empty_like(colors)
            divisor = np.maximum(blurred, 1e-6)
            for c in range(3):
                channel = cv2.GaussianBlur(colors[:, :, c] * weight, (0, 0), sigma)
                out[:, :, c] = np.clip(np.rint(channel / divisor), 0, 255)
            colors = out
        alpha = np.rint(blurred).astype(np.uint8)

    if settings.density != 100:
        alpha = cv2.convertScaleAbs(alpha, alpha=settings.density / 100)
    if settings.keep_color:
        return cv2.merge((colors, alpha))
    result = np.empty((*alpha.shape, 4), np.uint8)
    result[:, :, :3] = settings.color[::-1]
    result[:, :, 3] = alpha
    return result
