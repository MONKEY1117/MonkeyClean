"""Lossless image-only PDF 1.4. Stream rows and retain only object offsets between pages."""

from typing import BinaryIO
from zlib import compressobj

import cv2

from monkeyclean.core.extraction import Pixels
from monkeyclean.core.layout import SIZES
from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Settings


def page_points(width: int, height: int, settings: Settings | PaperSettings) -> tuple[float, float]:
    if isinstance(settings, PaperSettings) and settings.size != "Original":
        short, long = sorted(SIZES.get(settings.size, (settings.width_mm, settings.height_mm)))
        w, h = (long, short) if settings.landscape else (short, long)
        return w * 72 / 25.4, h * 72 / 25.4
    dpi = settings.dpi if isinstance(settings, PaperSettings) else 300
    return width * 72 / dpi, height * 72 / dpi


class ImagePDF:
    """Write an image per page, with a separate soft mask for transparent images."""

    def __init__(self, stream: BinaryIO):
        self.file = stream
        self.offsets = {}
        self.pages = []
        stream.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        self._object(1, "<< /Type /Catalog /Pages 2 0 R >>")

    def _write(self, text: str):
        self.file.write(text.encode("ascii"))

    def _object(self, num: int, body: str):
        self.offsets[num] = self.file.tell()
        self._write(f"{num} 0 obj\n{body}\nendobj\n")

    def _image(self, pixels: Pixels, mask: bool = False, alpha: int | None = None) -> int:
        height, width = pixels.shape[:2]
        num = len(self.offsets) + 2  # Object 2 is reserved for the page tree.
        color = "DeviceGray" if mask else "DeviceRGB"
        smask = f" /SMask {alpha} 0 R" if alpha else ""
        self.offsets[num] = self.file.tell()
        self._write(
            f"{num} 0 obj\n<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
            f"/ColorSpace /{color} /BitsPerComponent 8{smask} /Filter /FlateDecode "
            f"/Length {num + 1} 0 R >>\nstream\n"
        )
        begin = self.file.tell()
        encoder = compressobj(4)
        for start in range(0, height, 128):
            rows = pixels[start : start + 128]
            if mask:
                data = rows[:, :, 3].tobytes()
            else:
                rgb = cv2.cvtColor(rows, cv2.COLOR_BGR2RGB)
                if alpha:
                    rgb[rows[:, :, 3] == 0] = 0
                data = rgb.tobytes()
            self.file.write(encoder.compress(data))
        self.file.write(encoder.flush())
        length = self.file.tell() - begin
        self._write("\nendstream\nendobj\n")
        self._object(num + 1, str(length))
        return num

    def add(self, pixels: Pixels, settings: Settings | PaperSettings):
        h, w = pixels.shape[:2]
        pw, ph = page_points(w, h, settings)
        if max(pw, ph) > 14400:
            raise ValueError("PDF 页面过大，请提高 DPI 或选择标准纸张")
        alpha = self._image(pixels, mask=True) if pixels.shape[2] == 4 else None
        image = self._image(pixels, alpha=alpha)
        content = image + 2
        ops = f"q\n{pw:.6f} 0 0 {ph:.6f} 0 0 cm\n/Im Do\nQ\n"
        self._object(content, f"<< /Length {len(ops)} >>\nstream\n{ops}endstream")
        self._object(
            content + 1,
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw:.6f} {ph:.6f}] "
            f"/Resources << /XObject << /Im {image} 0 R >> >> /Contents {content} 0 R >>",
        )
        self.pages.append(content + 1)

    def finish(self):
        kids = " ".join(f"{n} 0 R" for n in self.pages)
        self._object(2, f"<< /Type /Pages /Count {len(self.pages)} /Kids [{kids}] >>")
        start = self.file.tell()
        if start >= 10**10:
            raise ValueError("PDF 文件过大，请分批导出")
        size = len(self.offsets) + 1
        self._write(f"xref\n0 {size}\n0000000000 65535 f \n")
        for num in range(1, size):
            self._write(f"{self.offsets[num]:010d} 00000 n \n")
        self._write(f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n")
