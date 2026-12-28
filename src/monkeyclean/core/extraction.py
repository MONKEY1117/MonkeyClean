"""Separate local background estimation from cheap parameter changes."""

from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray

from .settings import Mode, Settings

Pixels = NDArray[np.uint8]


def _closed(gray: Pixels, k: int) -> Pixels:
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    return cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)


@dataclass(frozen=True, slots=True, eq=False)
class Background:
    gray: Pixels
    smooth: Pixels | None
    local: Pixels | None


def estimate(bgr: Pixels, settings: Settings) -> Background:
    """Estimate illumination once per mode and scale. Input is read-only BGR."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if settings.mode == Mode.GLOBAL:
        return Background(gray, None, None)
    base = max(15, int(min(gray.shape) * 0.018) | 1)
    k = int(base * settings.radius_percent / 100) | 1
    if settings.mode == Mode.FAINT:
        # Reduce high-frequency texture before estimating the light paper envelope.
        denoised = cv2.GaussianBlur(gray, (3, 3), 0.65)
        smooth = cv2.GaussianBlur(_closed(denoised, k), (0, 0), k / 5)
        # Local contrast rejects broad paper texture. Preserve the envelope
        # signal for the insides of high-contrast, solid marks.
        contrast = cv2.subtract(cv2.blur(denoised, (7, 7)), denoised)
        deficit = cv2.subtract(smooth, denoised)
        support = cv2.min(deficit, cv2.add(contrast, contrast))
        support[deficit >= 20] = deficit[deficit >= 20]
        return Background(gray, smooth, support)
    closed = _closed(gray, k)
    smooth = cv2.GaussianBlur(closed, (0, 0), k / 5)
    local = None
    if settings.mode == Mode.SHADOW:
        # An unblurred, smaller closing follows abrupt illumination boundaries.
        # The larger scale limits bright outliers in the local estimate.
        fine = _closed(gray, max(5, (k // 2) | 1))
        # Narrow closing can classify a filled arrowhead as shadow. When only
        # that scale loses the stroke, fall back to the full-size envelope.
        local = cv2.min(fine, smooth)
        recover = cv2.subtract(closed, fine) > 32
        local[recover] = np.minimum(closed[recover], smooth[recover])
    return Background(gray, smooth, local)


def extract(bg: Background, settings: Settings) -> Pixels:
    """Map intensity deficits to a new H×W uint8 opacity plane."""
    gray = bg.gray
    cutoff = settings.filter_level * 0.3
    if settings.mode == Mode.GLOBAL:
        distance = (settings.threshold - cutoff) - gray.astype(np.float32)
        return np.clip(distance * (255 / settings.transition), 0, 255).astype(np.uint8)

    assert bg.smooth is not None
    if settings.mode == Mode.FAINT:
        assert bg.local is not None
        # A narrow line needs both a dark pixel and support from its surroundings.
        support = bg.local.astype(np.float32)
        signal = np.minimum(cv2.subtract(bg.smooth, gray), 2.5 * support)
        floor = settings.filter_level * 0.15
        signal = np.maximum(signal - floor, 0)
        # Suppress isolated, weak responses with a soft knee.
        signal *= np.clip((support - floor * 0.75) / 2, 0, 1)
        return (255 * signal / (signal + 16)).astype(np.uint8)

    light = bg.smooth.astype(np.float32)
    if settings.mode == Mode.SHADOW:
        assert bg.local is not None
        strength = settings.shadow_percent / 100
        light += strength * (bg.local.astype(np.float32) - light)
    diff = np.maximum(light - gray, 0)
    alpha = (diff - cutoff) / np.maximum(light - cutoff, 1) * 255 * 1.25
    return np.clip(alpha, 0, 255).astype(np.uint8)
