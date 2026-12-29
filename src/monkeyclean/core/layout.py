"""Page geometry in EXIF-oriented coordinates. No Qt or file I/O."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from math import hypot, sqrt
from typing import TYPE_CHECKING

import cv2
import numpy as np

from .extraction import Pixels

if TYPE_CHECKING:
    from .paper import PaperSettings

type Quad = tuple[tuple[float, float], ...]
type Size = tuple[int, int]

SIZES = {
    "A3": (297, 420),
    "A4": (210, 297),
    "A5": (148, 210),
    "A6": (105, 148),
    "ISO B5": (176, 250),
    "JIS B5": (182, 257),
    "Letter": (215.9, 279.4),
    "Legal": (215.9, 355.6),
}


def valid_quad(quad: Quad | None) -> bool:
    if quad is None:
        return False
    points = np.asarray(quad, dtype=np.float64)
    if points.shape != (4, 2) or not ((points >= 0) & (points <= 1)).all():
        return False
    edges = np.roll(points, -1, axis=0) - points
    x, y = edges.T
    cross = x * np.roll(y, -1) - y * np.roll(x, -1)
    return bool(np.all(cross > 0.0005) and np.min(np.hypot(x, y)) > 0.015 and cross.sum() > 0.02)


def natural(original: Size, quad: Quad | None) -> Size:
    if quad is None:
        return original
    if not valid_quad(quad):
        raise ValueError("四角需按左上、右上、右下、左下围成凸四边形")
    w, h = original
    pts = np.asarray(quad) * (w - 1, h - 1)
    lengths = [hypot(*delta) for delta in np.roll(pts, -1, axis=0) - pts]
    return tuple(max(2, round(max(lengths[i], lengths[i + 2])) + 1) for i in range(2))


def output_size(original: Size, settings: PaperSettings, quad: Quad | None = None) -> Size:
    if settings.size == "Original":
        size = natural(original, quad if quad is not None else settings.corners)
        return size[::-1] if settings.rotation in (90, 270) else size
    mm = SIZES.get(settings.size, (settings.width_mm, settings.height_mm))
    short, long = sorted(
        max(
            1,
            int(
                (Decimal(str(length)) * settings.dpi / Decimal("25.4")).to_integral_value(
                    rounding=ROUND_HALF_UP
                )
            ),
        )
        for length in mm
    )
    if short * long > 85_000_000 or long > 32000:
        raise ValueError("输出过大，请降低 DPI 或缩小纸张（上限 8500 万像素、长边 32000）")
    return (long, short) if settings.landscape else (short, long)


def on_white(image: Pixels) -> Pixels:
    if (
        not isinstance(image, np.ndarray)
        or image.dtype != np.uint8
        or not image.size
        or image.ndim not in (2, 3)
        or (image.ndim == 3 and image.shape[2] not in (1, 3, 4))
    ):
        raise ValueError("Expected nonempty uint8 gray, BGR or BGRA pixels")
    if image.ndim == 2 or image.shape[2] == 1:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 3:
        return image
    # A fully transparent pixel must contribute no ink, whatever the hidden RGB.
    bgr = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    mask = cv2.cvtColor(cv2.extractChannel(image, 3), cv2.COLOR_GRAY2BGR)
    return cv2.bitwise_not(cv2.multiply(cv2.bitwise_not(bgr), mask, scale=1 / 255))


def rectify(image: Pixels, quad: Quad) -> Pixels:
    """Sample a clockwise quad at the larger opposing edge lengths."""

    src = on_white(image)
    h, w = src.shape[:2]
    width, height = natural((w, h), quad)
    if max(w, h, width, height) >= 32767 or width * height > max(85_000_000, w * h):
        raise ValueError("透视矫正区域过大，请减小输入图片或调整角点")
    points = np.float32(quad) * np.float32([w - 1, h - 1])
    dest = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    matrix = cv2.getPerspectiveTransform(points, dest)
    return cv2.warpPerspective(
        src,
        matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )


def fit_page(image: Pixels, settings: PaperSettings, *, limit: int | None = None) -> Pixels:
    """Rotate losslessly, then sample once. Crop before allocating any resized pixels."""
    if settings.rotation:
        code = {
            90: cv2.ROTATE_90_CLOCKWISE,
            180: cv2.ROTATE_180,
            270: cv2.ROTATE_90_COUNTERCLOCKWISE,
        }
        image = cv2.rotate(image, code[settings.rotation])
    h, w = image.shape[:2]
    tw, th = (w, h) if settings.size == "Original" else output_size((w, h), settings)
    if limit and tw * th > limit:
        scale = sqrt(limit / (tw * th))
        tw, th = max(1, int(tw * scale)), max(1, int(th * scale))
    if (tw, th) == (w, h):
        return image
    dw, dh = tw, th
    if settings.fit == "contain":
        ratio = min(tw / w, th / h)
        dw, dh = max(1, round(w * ratio)), max(1, round(h * ratio))
    elif settings.fit == "cover":
        ratio = min(w / tw, h / th)
        cw, ch = max(1, round(tw * ratio)), max(1, round(th * ratio))
        x, y = (w - cw) // 2, (h - ch) // 2
        image = image[y : y + ch, x : x + cw]
    method = cv2.INTER_AREA if dw <= image.shape[1] and dh <= image.shape[0] else cv2.INTER_CUBIC
    result = cv2.resize(image, (dw, dh), interpolation=method)
    if (dw, dh) == (tw, th):
        return result
    x, y = (tw - dw) // 2, (th - dh) // 2
    return cv2.copyMakeBorder(
        result, y, th - dh - y, x, tw - dw - x, cv2.BORDER_CONSTANT, value=(255, 255, 255)
    )
