"""Frozen P1 reference. The production pipeline is tested against this implementation."""

import cv2
import numpy as np
from numpy.typing import NDArray


def remove_background(img: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Read H×W×3 BGR uint8, return a new straight BGRA uint8 image."""
    if (
        not isinstance(img, np.ndarray)
        or img.dtype != np.uint8
        or img.ndim != 3
        or img.shape[2] != 3
        or not img.size
    ):
        raise ValueError("Expected a nonempty BGR uint8 image")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    k = max(15, int(min(gray.shape) * 0.018) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    bg = cv2.GaussianBlur(bg, (0, 0), k / 5)
    diff = np.maximum(bg.astype("float32") - gray, 0)
    alpha = np.clip(
        (diff - 9) / np.maximum(bg.astype("float32") - 9, 1) * 255 * 1.25, 0, 255
    ).astype("uint8")
    return np.dstack([img, alpha])
