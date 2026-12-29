"""Local document restoration. BGR paper output has no alpha channel."""

from dataclasses import dataclass, field

import cv2
import numpy as np

from .extraction import Pixels


@dataclass(frozen=True, slots=True)
class PaperSettings:
    strength: int = 60
    density: int = 100
    protect: int = 65
    keep_color: bool = True

    def __post_init__(self) -> None:
        for name, low, high in (("strength", 0, 100), ("density", 50, 150), ("protect", 0, 100)):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be an integer in [{low}, {high}]")
        if type(self.keep_color) is not bool:
            raise ValueError("keep_color must be a boolean")

    def reset(self) -> "PaperSettings":
        return PaperSettings()


_DEFAULTS = PaperSettings()


def _on_white(image: Pixels) -> Pixels:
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


def _envelope(image: Pixels, diameter: int) -> Pixels:
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (diameter, diameter))
    return cv2.morphologyEx(image, cv2.MORPH_CLOSE, kernel)


def _solid_support(low: Pixels, size: tuple[int, int]) -> Pixels:
    """Identify broad dark solids by the sharpness of each region's boundary."""
    small = cv2.resize(low, size, interpolation=cv2.INTER_AREA)
    # At a blurred shadow boundary, brightness changes gradually over many rows.
    # Printed fills have steep edges. Vote only along the inner perimeter so that
    # a single dark spot cannot punch through the middle of a large stamp.
    mask = (small < 150).astype(np.uint8)
    n, labels = cv2.connectedComponents(mask)
    kernel = np.ones((3, 3), np.uint8)
    ring = cv2.subtract(mask, cv2.erode(mask, kernel)) > 0
    jumps = cv2.morphologyEx(small, cv2.MORPH_GRADIENT, kernel)
    ids = labels[ring]
    counts = np.bincount(ids, minlength=n)
    strong = np.bincount(ids, weights=jumps[ring] > 42, minlength=n)
    filled = (strong > counts * 0.32).astype(np.uint8) * 255
    # Cover fractional edge cells before interpolation to avoid pale ink rims.
    support = cv2.dilate(filled[labels], kernel)
    return cv2.resize(support, (low.shape[1], low.shape[0]), interpolation=cv2.INTER_LINEAR)


def _illumination(image: Pixels) -> Pixels:
    """Track casts per channel. Use the wider envelope only inside substantial ink."""
    h, w = image.shape[:2]
    scale = min(1.0, 1500 / max(h, w))
    small = (
        image
        if scale == 1
        else cv2.resize(
            image,
            (max(1, round(w * scale)), max(1, round(h * scale))),
            interpolation=cv2.INTER_AREA,
        )
    )
    side = min(small.shape[:2])
    base = cv2.GaussianBlur(small, (3, 3), 0.8)
    k = max(5, int(side * 0.018) | 1)
    local = _envelope(base, k)
    # A reduced field keeps a large structural element inexpensive.
    lh, lw = local.shape[:2]
    size = (max(1, lw // 4), max(1, lh // 4))
    coarse = cv2.resize(local, size, interpolation=cv2.INTER_AREA)
    wide = _envelope(coarse, max(5, int(min(size) * 0.5) | 1))
    wide = cv2.resize(wide, (lw, lh), interpolation=cv2.INTER_LINEAR)
    ratio = cv2.divide(local, np.maximum(wide, 1), scale=255)
    b, g, r = cv2.split(ratio)
    low = cv2.min(cv2.min(b, g), r)
    spread = cv2.subtract(cv2.max(cv2.max(b, g), r), low)
    # The broad estimate corrects solid stamps where local closing sees only ink.
    ink = cv2.max(
        _solid_support(low, size),
        cv2.convertScaleAbs(np.maximum(spread, 24) - 24, alpha=6),
    )
    weight = cv2.cvtColor(ink, cv2.COLOR_GRAY2BGR)
    field = cv2.add(local, cv2.multiply(cv2.subtract(wide, local), weight, scale=1 / 255))
    # Limit white balance in near-black regions with no observable paper.
    field = np.maximum(cv2.GaussianBlur(field, (0, 0), max(0.8, k / 7)), 68)
    return field if scale == 1 else cv2.resize(field, (w, h), interpolation=cv2.INTER_LINEAR)


@dataclass(frozen=True, slots=True, eq=False)
class PaperSnapshot:
    """Owned arrays hold compensated ink and line support. Rendering is stateless."""

    _ink: Pixels = field(repr=False)
    _contrast: Pixels = field(repr=False)
    _lines: Pixels = field(repr=False)

    def render(self, settings: PaperSettings = _DEFAULTS) -> Pixels:
        # Map the full 8-bit range once. The soft knee retains antialiased edges.
        levels = np.arange(256, dtype=np.float32)
        floor = 3 + settings.strength * 0.16
        ramp = np.clip((levels - floor) / 7, 0, 1)
        normal = (255 * ramp * ramp * (3 - 2 * ramp)).round().astype(np.uint8)
        line = np.clip((levels - floor * (1 - settings.protect * 0.0085)) / 5, 0, 1)
        support = (255 * line * line * (3 - 2 * line)).round().astype(np.uint8)
        mask = cv2.max(cv2.LUT(self._contrast, normal), cv2.LUT(self._lines, support))
        ink = self._ink if settings.keep_color else cv2.cvtColor(self._ink, cv2.COLOR_BGR2GRAY)
        if settings.keep_color:
            mask = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        result = cv2.multiply(ink, mask, scale=settings.density / 25500)
        cv2.bitwise_not(result, dst=result)
        return result if settings.keep_color else cv2.cvtColor(result, cv2.COLOR_GRAY2BGR)


def prepare_paper(image: Pixels) -> PaperSnapshot:
    """Estimate the background from original pixels once, independent of sliders."""
    bgr = _on_white(image)
    light = _illumination(bgr)
    ink = cv2.divide(bgr, light, scale=255)
    del light
    cv2.bitwise_not(ink, dst=ink)
    gray = cv2.cvtColor(ink, cv2.COLOR_BGR2GRAY)
    # Require coherent support along either axis to recover fine pale ruling.
    # Distinguish narrow rules from broad, low-contrast JPEG block boundaries.
    length = min(23, max(11, int(min(gray.shape) * 0.012) | 1))
    width = min(11, max(5, int(min(gray.shape) * 0.0035) | 1))
    clipped = np.minimum(gray, 24)
    horizontal = cv2.morphologyEx(clipped, cv2.MORPH_TOPHAT, np.ones((width, 1), np.uint8))
    vertical = cv2.morphologyEx(clipped, cv2.MORPH_TOPHAT, np.ones((1, width), np.uint8))
    lines = cv2.max(cv2.blur(horizontal, (length, 1)), cv2.blur(vertical, (1, length)))
    b, g, r = cv2.split(ink)
    contrast = cv2.max(gray, cv2.convertScaleAbs(cv2.max(cv2.max(b, g), r), alpha=0.7))
    for array in (ink, contrast, lines):
        array.setflags(write=False)
    return PaperSnapshot(ink, contrast, lines)


def clean_paper(image: Pixels, settings: PaperSettings = _DEFAULTS) -> Pixels:
    """Return independent, opaque BGR pixels at the original resolution."""
    return prepare_paper(image).render(settings)
