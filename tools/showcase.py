"""Generate a public background comparison from the synthetic lunar chart."""

from PIL import Image, ImageDraw, ImageFont

from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.processing import process
from tools.p1 import ROOT


def main() -> None:
    path = ROOT / "artifacts/demo/01 月相观测.png"
    original = load_image(path)
    result = to_pillow(process(original))
    left = to_pillow(original)
    grid = Image.new("RGB", left.size, "white")
    draw = ImageDraw.Draw(grid)
    for row in range(0, left.height, 40):
        for col in range(row % 80, left.width, 80):
            draw.rectangle((col, row, col + 39, row + 39), fill="#e2e8f0")
    grid.paste(result, mask=result.getchannel("A"))
    tint = Image.new("RGB", left.size, "#d5edff")
    tint.paste(result, mask=result.getchannel("A"))
    card = Image.new("RGB", (1836, 556), "#f1f5fa")
    draw = ImageDraw.Draw(card)
    font = ImageFont.truetype("segoeuib.ttf", 25)
    for i, (image, title) in enumerate(
        [(left, "Original"), (grid, "Transparent PNG"), (tint, "On blue")]
    ):
        x = 18 + i * 606
        draw.text((x + 4, 16), title, fill="#183555", font=font)
        card.paste(image.resize((588, 470), Image.Resampling.LANCZOS), (x, 62))
    dest = ROOT / "docs/screenshots/comparison.png"
    dest.parent.mkdir(exist_ok=True, parents=True)
    card.save(dest)


if __name__ == "__main__":
    main()
