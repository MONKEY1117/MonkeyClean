"""Regenerate all application icons from the editable SVG, offline."""

from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parents[1] / "src/monkeyclean/assets"
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def main() -> None:
    renderer = QSvgRenderer(str(ASSETS / "monkey.svg"))
    if not renderer.isValid():
        raise ValueError("Invalid mascot SVG")
    frame = QImage(2048, 2048, QImage.Format.Format_RGBA8888)
    frame.fill(Qt.GlobalColor.transparent)
    with QPainter(frame) as painter:
        renderer.render(painter)
    original = Image.frombytes("RGBA", (2048, 2048), bytes(frame.constBits()))
    for size in (512, 1024):
        icon = original.resize((size, size), Image.Resampling.LANCZOS)
        icon.save(ASSETS / f"monkey-{size}.png", optimize=True)
    original.save(ASSETS / "monkey.ico", sizes=[(s, s) for s in ICO_SIZES])


if __name__ == "__main__":
    main()
