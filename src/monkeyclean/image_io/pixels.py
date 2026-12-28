"""Pillow boundary. Always return newly owned, oriented pixel data."""

from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageOps


def load_image(path: Path | str) -> NDArray[np.uint8]:
    """Decode local images to H×W×3 BGR or H×W×4 straight BGRA uint8."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        if image.has_transparency_data:
            return cv2.cvtColor(np.asarray(image.convert("RGBA")), cv2.COLOR_RGBA2BGRA)
        return cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)


def to_pillow(pixels: NDArray[np.uint8]) -> Image.Image:
    """Create a detached RGB(A) image from BGR(A) pixels."""
    code = cv2.COLOR_BGRA2RGBA if pixels.shape[2] == 4 else cv2.COLOR_BGR2RGB
    return Image.fromarray(cv2.cvtColor(pixels, code))
