"""Thread-independent processing. No global cache or Qt dependency."""

from dataclasses import dataclass, field

import cv2
import numpy as np

from monkeyclean.core.extraction import Background, Pixels, estimate, extract
from monkeyclean.core.postprocess import apply_ink
from monkeyclean.core.settings import Mode, Settings

DEFAULTS = Settings()


@dataclass(frozen=True, slots=True, eq=False)
class PreparedImage:
    """Opaque read-only snapshot, reusable concurrently for the same mode and scale."""

    _bgr: Pixels = field(repr=False)
    _opacity: Pixels | None = field(repr=False)
    _background: Background = field(repr=False)
    mode: Mode
    radius_percent: int

    def render(self, settings: Settings) -> Pixels:
        """Produce an independent BGRA result without changing the snapshot."""
        if self.mode != settings.mode or (
            self.mode != Mode.GLOBAL and self.radius_percent != settings.radius_percent
        ):
            raise ValueError("Mode or background scale changed. Prepare the original again.")
        alpha = extract(self._background, settings)
        result = apply_ink(self._bgr, alpha, settings)
        if self._opacity is not None:
            result[:, :, 3] = cv2.multiply(result[:, :, 3], self._opacity, scale=1 / 255)
        return result


def _prepare(image: Pixels, settings: Settings, *, snapshot: bool) -> PreparedImage:
    if (
        not isinstance(image, np.ndarray)
        or image.dtype != np.uint8
        or not image.size
        or image.ndim not in (2, 3)
        or (image.ndim == 3 and image.shape[2] not in (1, 3, 4))
    ):
        raise ValueError("Expected nonempty uint8 gray, BGR or BGRA pixels")
    opacity = None
    if image.ndim == 2 or image.shape[2] == 1:
        bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    elif image.shape[2] == 4:
        bgr = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        opacity = cv2.extractChannel(image, 3)
        bgr[opacity == 0] = 255
    else:
        bgr = image.copy() if snapshot else image
    background = estimate(bgr, settings)
    if snapshot:
        for plane in (bgr, opacity, background.gray, background.local, background.smooth):
            if plane is not None:
                plane.setflags(write=False)
    return PreparedImage(bgr, opacity, background, settings.mode, settings.radius_percent)


def prepare(image: Pixels, settings: Settings = DEFAULTS) -> PreparedImage:
    """Capture an owned snapshot for repeated parameter edits."""
    return _prepare(image, settings, snapshot=True)


def process(image: Pixels, settings: Settings = DEFAULTS) -> Pixels:
    """Borrow oriented gray/BGR/BGRA uint8 until return. Return a fresh BGRA array."""
    return _prepare(image, settings, snapshot=False).render(settings)
