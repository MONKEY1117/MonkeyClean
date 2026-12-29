"""Verify dimensions and DPI by reading real batch exports, and make synthetic sample plates."""

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
from PIL import Image, ImageDraw, ImageFont

from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.export import export_batch
from tools.paper_sample import photo, reference

OUT = Path("artifacts/geometry")

# Independent reference, not imported from the code under test.
PAGES = {
    "A3": (297, 420),
    "A4": (210, 297),
    "A5": (148, 210),
    "A6": (105, 148),
    "ISO B5": (176, 250),
    "JIS B5": (182, 257),
    "Letter": (215.9, 279.4),
    "Legal": (215.9, 355.6),
    "Custom": (153.7, 221.4),
}
DPIS = (150, 200, 300, 600, 237)


def expected_size(mm, dpi):
    def px(n):
        return int(
            (Decimal(str(n)) * dpi / Decimal("25.4")).to_integral_value(rounding=ROUND_HALF_UP)
        )

    return px(mm[0]), px(mm[1])


def verify(folder):
    path = folder / "规格样张.png"
    im = Image.new("RGB", (480, 640), (220, 215, 208))
    draw = ImageDraw.Draw(im)
    draw.rectangle((40, 40, 440, 600), outline=(26, 55, 72), width=3)
    draw.line((50, 320, 430, 320), fill=(16, 93, 166), width=6)
    im.save(path)
    matrix = []
    for name, measures in PAGES.items():
        for landscape in (False, True):
            mm = measures[::-1] if landscape else measures
            for dpi in DPIS:
                settings = PaperSettings(
                    size=name,
                    dpi=dpi,
                    landscape=landscape,
                    width_mm=PAGES["Custom"][0],
                    height_mm=PAGES["Custom"][1],
                )
                expected = expected_size(mm, dpi)
                row = {
                    "size": name,
                    "landscape": landscape,
                    "mm": mm,
                    "dpi": dpi,
                    "pixels": expected,
                }
                for jpeg in (False, True):
                    result = export_batch([(path, settings)], folder, jpeg=jpeg)
                    if result.errors or result.count != 1:
                        raise RuntimeError((row, result.errors))
                    target = result.files[0]
                    with Image.open(target) as out:
                        assert out.size == expected and out.mode == "RGB", (row, out.size)
                        assert out.format == ("JPEG" if jpeg else "PNG")
                        actual = out.info["dpi"]
                        assert all(abs(x - dpi) < 0.013 for x in actual), (row, actual)
                        row["jpg_dpi" if jpeg else "png_dpi"] = actual
                    with Image.open(target) as out:
                        out.verify()
                    target.unlink()
                matrix.append(row)
        print(name, "OK", flush=True)
    return matrix


def plate(filename, title, samples):
    width = 478 if len(samples) == 3 else 610
    height = round(width * 3508 / 2480)
    image = Image.new("RGB", (40 + (width + 20) * len(samples) + 20, height + 204), "#eaf0f8")
    draw = ImageDraw.Draw(image)

    def label(x, y, text, size, ink="#172f4e", bold=False):
        font = ImageFont.truetype("msyhbd.ttc" if bold else "msyh.ttc", size)
        draw.text((x, y), text, font=font, fill=ink, anchor="lm")

    label(40, 42, title, 30, bold=True)
    for i, (heading, note, example) in enumerate(samples):
        x = 40 + (width + 20) * i
        label(x, 100, heading, 24, ink="#1763c2", bold=True)
        label(x, 139, note, 18, ink="#415e82")
        example.thumbnail((width, height), Image.Resampling.LANCZOS)
        image.paste(
            example, (x + (width - example.width) // 2, 166 + (height - example.height) // 2)
        )
    image.save(OUT / filename)


def examples(folder):
    path = folder / "模拟宽页.jpg"
    # Deliberately alter the aspect ratio to show differences in fit and cropping.
    wide = reference().resize((1440, 1440), Image.Resampling.LANCZOS)
    path.write_bytes(photo(wide, "mixed")[1])
    src = load_image(path)
    results = {}
    for fit in ("stretch", "contain", "cover"):
        params = PaperSettings(size="A4", fit=fit)
        report = export_batch([(path, params)], folder)
        assert report.count == 1 and not report.errors
        with Image.open(report.files[0]) as im:
            assert im.size == (2480, 3508)
            results[fit] = im.copy()
    plate(
        "a4.png",
        "从非标准比例到 A4 纵向 · 强制拉伸",
        [
            ("模拟照片", "1440 × 1440 px    /    已模拟横向比例失真", to_pillow(src)),
            (
                "净化并适配 A4",
                "2480 × 3508 px    /    210 × 297 mm    /    300 DPI",
                results["stretch"].copy(),
            ),
        ],
    )
    plate(
        "fits.png",
        "同一张正方形样张 · A4 纵向 · 300 DPI",
        [
            ("强制拉伸", "铺满纸面，完整显示，图形比例会改变", results["stretch"]),
            ("等比例缩放并补白", "保留全部内容，顶部和底部补白", results["contain"]),
            ("等比例缩放并裁剪", "填满纸面，左右各裁去约 14.7%", results["cover"]),
        ],
    )
    assert clean_paper(src).shape == src.shape


def main():
    cv2.setNumThreads(4)
    OUT.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        examples(folder)
        rows = verify(folder)
    data = {"matrix": rows, "files_verified": 2 * len(rows)}
    (OUT / "sizes.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
