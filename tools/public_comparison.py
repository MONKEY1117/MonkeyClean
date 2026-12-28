"""Draw the public comparison from synthetic test masks only."""

from PIL import Image, ImageDraw, ImageFont

from monkeyclean.core.settings import Mode, Settings
from monkeyclean.image_io.pixels import to_pillow
from monkeyclean.services.processing import process
from tools.fixtures import chart
from tools.p1 import ROOT


def main() -> None:
    sheet = Image.new("RGB", (1530, 804), "#edf2f8")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.load_default(25)
    for i, name in enumerate(["Original", "Adaptive", "Global", "Shadow", "Faint"]):
        draw.text((20 + 302 * i, 15), name, fill="#213955", font=title)
    for j, (case, name) in enumerate(
        [("digital", "Digital"), ("shadow", "Shadow"), ("faint", "Pencil")]
    ):
        x, y = 20, 55 + j * 248
        draw.text((x, y), name, fill="#4b6582", font=ImageFont.load_default(18))
        image, _ = chart(case)
        original = to_pillow(image)
        outputs = [original]
        for mode in Mode:
            rgba = to_pillow(process(image, Settings(mode)))
            white = Image.new("RGB", original.size, "white")
            white.paste(rgba, mask=rgba.getchannel("A"))
            outputs.append(white)
        for i, item in enumerate(outputs):
            sheet.paste(item.crop((162, 184, 448, 384)), (x + 302 * i, y + 30))
    dest = ROOT / "docs/screenshots/algorithms.png"
    dest.parent.mkdir(exist_ok=True, parents=True)
    sheet.save(dest)


if __name__ == "__main__":
    main()
