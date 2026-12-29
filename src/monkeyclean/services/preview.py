"""Bounded, single-worker preview snapshots. No GUI dependencies."""

from math import sqrt
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from monkeyclean.core.detection import detect_page
from monkeyclean.core.extraction import Pixels
from monkeyclean.core.layout import Quad, fit_page, rectify
from monkeyclean.core.paper import PaperSettings, PaperSnapshot, prepare_paper
from monkeyclean.core.settings import Mode, Settings
from monkeyclean.image_io.pixels import load_image
from monkeyclean.services.paths import native_path
from monkeyclean.services.processing import PreparedImage, prepare

SUPPORTED = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".webp"})
FORMATS = frozenset({"PNG", "JPEG", "BMP", "WEBP"})
MAX_PREVIEW_PIXELS = 6_000_000


def thumbnail(path: Path) -> tuple[bytes, tuple[int, int], tuple[int, int]]:
    """Return owned RGBA bytes, thumbnail size, and EXIF-oriented full size."""
    if path.suffix.lower() not in SUPPORTED:
        raise ValueError("不支持此格式，请选择 PNG、JPEG、BMP 或 WebP")
    with Image.open(native_path(path)) as image:
        if image.format not in FORMATS:
            raise ValueError("图片内容格式不受支持")
        width, height = image.size
        if image.getexif().get(274, 1) in (5, 6, 7, 8):
            width, height = height, width
        image.thumbnail((128, 128), Image.Resampling.LANCZOS)
        oriented = ImageOps.exif_transpose(image)
        return oriented.convert("RGBA").tobytes(), oriented.size, (width, height)


def _pixels(path: Path) -> Pixels:
    with Image.open(path) as source:
        scale = sqrt(MAX_PREVIEW_PIXELS / (source.width * source.height))
        if scale < 1:
            size = max(1, int(source.width * scale)), max(1, int(source.height * scale))
            # Pillow filters RGBA in premultiplied space. RGB hidden under zero
            # opacity must not contaminate adjacent areas during resampling.
            if source.has_transparency_data:
                image = source.convert("RGBA")
                code = cv2.COLOR_RGBA2BGRA
            else:
                image = source.convert("RGB")
                code = cv2.COLOR_RGB2BGR
            image = image.resize(size, Image.Resampling.LANCZOS)
            return cv2.cvtColor(np.asarray(ImageOps.exif_transpose(image)), code)
    return load_image(path)


class PreviewCache:
    """Only one source and its most recent preparation are retained, per worker."""

    def __init__(self) -> None:
        self.quad: Quad | None = None
        self._auto: Quad | None = None
        self._detected = False
        self._key: tuple | None = None
        self._image: Pixels | None = None
        self._prepared: PreparedImage | PaperSnapshot | None = None

    def render(self, path: Path, settings: Settings | PaperSettings) -> tuple[Pixels, Pixels]:
        """Return read-only BGR(A) source and an independent BGR paper or straight BGRA result."""
        path = native_path(path)
        meta = path.stat()
        key = (path, meta.st_mtime_ns, meta.st_ctime_ns, meta.st_size, meta.st_ino)
        if key != self._key:
            self._detected = False
            self._auto = None
            self.quad = None
            self._prepared = None
            self._image = None
            self._key = None
            self._image = _pixels(path)
            self._image.setflags(write=False)
            self._key = key
        assert self._image is not None
        snapshot = self._prepared
        if isinstance(settings, PaperSettings):
            quad = settings.corners
            if settings.auto and quad is None:
                if not self._detected:
                    # Run on the same EXIF-oriented pixels as export, even above 6 MP.
                    with Image.open(path) as src:
                        full = src.width * src.height > MAX_PREVIEW_PIXELS
                    self._auto = detect_page(load_image(path) if full else self._image)
                    self._detected = True
                quad = self._auto
            if not isinstance(snapshot, PaperSnapshot) or quad != self.quad:
                source = self._image if quad is None else rectify(self._image, quad)
                self._prepared = prepare_paper(source)
                self.quad = quad
            rendered = self._prepared.render(settings)
            return self._image, fit_page(rendered, settings, limit=MAX_PREVIEW_PIXELS)
        self.quad = None
        if (
            not isinstance(snapshot, PreparedImage)
            or snapshot.mode != settings.mode
            or (settings.mode != Mode.GLOBAL and snapshot.radius_percent != settings.radius_percent)
        ):
            self._prepared = prepare(self._image, settings)
        return self._image, self._prepared.render(settings)
