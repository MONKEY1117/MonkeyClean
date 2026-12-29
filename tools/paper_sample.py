"""Generate fictitious, deterministic engineering forms, never private test photos."""

from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path("artifacts/paper")
CASES = ("gray", "gradient", "phone", "deep", "yellow", "blue", "jpeg60", "jpeg93", "mixed", "high")


def reference() -> Image.Image:
    """Draw an original 1200 × 1600 form with a solid emblem, stamp and fine rules."""
    paper = Image.new("RGB", (1200, 1600), "white")
    d = ImageDraw.Draw(paper)
    black = "#1e2732"
    blue = "#15559b"
    red = "#b63330"
    light = "#a4acb2"

    def label(x, y, txt, size, ink=black, *, bold=False, anchor="lm"):
        font = ImageFont.truetype("msyhbd.ttc" if bold else "msyh.ttc", size)
        d.text((x, y), txt, font=font, fill=ink, anchor=anchor)

    def line(x, y, x1, y1, ink=black, width=2):
        d.line((x, y, x1, y1), ink, width)

    def center(x, y, txt, size, ink=black, *, bold=False):
        label(x, y, txt, size, ink, bold=bold, anchor="mm")

    d.ellipse((92, 66, 200, 174), fill=blue)
    d.ellipse((100, 74, 192, 166), outline="white", width=2)
    d.polygon([(107, 130), (131, 105), (141, 116), (160, 96), (185, 130)], fill="white")
    d.polygon([(140, 128), (160, 106), (169, 117), (161, 113)], fill=blue)
    for y, offset in ((137, 0), (144, 6)):
        line(117 + offset, y, 175 - offset, y, "white", 3)
    d.ellipse((128, 91, 139, 102), fill="white")
    label(224, 101, "云 岭 理 工 大 学", 39, blue, bold=True)
    label(226, 151, "YUNLING UNIVERSITY OF TECHNOLOGY", 16, blue, bold=True)
    label(1108, 107, "机 械 工 程 学 院", 26, blue, anchor="rm")
    label(1108, 150, "ENGINEERING   /   ME–04", 18, blue, anchor="rm")
    line(92, 201, 1108, 201, blue, 4)
    line(92, 210, 1108, 210, blue, 1)
    center(600, 286, "实 验 报 告", 57, bold=True)
    center(600, 346, "L A B O R A T O R Y     R E P O R T", 18, blue, bold=True)
    for i, titles in enumerate(
        (("实验名称", "实验日期"), ("专业班级", "指导教师"), ("姓      名", "学      号"))
    ):
        y = 426 + i * 65
        for x, end, t in zip((92, 632), (568, 1108), titles, strict=True):
            label(x, y, t, 26)
            line(x + 125, y + 21, end, y + 21, "#59616d")
    line(92, 622, 1108, 622)
    label(94, 664, "一、实验目的与原理", 30, bold=True)
    for y in (746, 808, 870):
        line(94, y, 1106, y, "#d7dde3", 1)
    label(94, 929, "二、实验数据记录", 30, bold=True)
    label(1108, 934, "单位按国际单位制填写", 19, anchor="rm")
    xs = (92, 244, 465, 681, 891, 1108)
    titles = ("序号", "压力  p / MPa", "流量  Q / (L/min)", "转速  n / rpm", "备 注")
    for x in xs:
        line(x, 982, x, 1330, width=2 if x in (92, 1108) else 1)
    for row in range(7):
        y = 982 + row * 58
        line(92, y, 1108, y, width=2 if row in (0, 1, 6) else 1)
        if 0 < row < 6:
            center(168, y + 29, str(row), 22)
    for j, t in enumerate(titles):
        center((xs[j] + xs[j + 1]) // 2, 1011, t, 21)
    label(92, 1365, "注   请记录测量值及有效数字，注明设备编号。", 19, "#56616d")
    label(92, 1435, "教师签字", 24)
    line(206, 1456, 490, 1456)
    d.rounded_rectangle((864, 1398, 1108, 1466), radius=8, outline=red, width=3)
    center(986, 1430, "实验中心 · 归档", 26, red, bold=True)
    line(92, 1500, 1108, 1500, light, 1)
    d.rectangle((92, 1523, 188, 1549), fill=black)
    center(140, 1536, "ME  04", 15, "white", bold=True)
    label(205, 1536, "教学用表   /   模拟样张", 18, "#59616d")
    label(1108, 1536, "第       页    共       页", 18, "#59616d", anchor="rm")
    return paper


def photo(image: Image.Image, case: str) -> tuple[Image.Image, bytes]:
    """Apply multiplicative lighting, paper tint, sensor noise and JPEG coding."""
    if case not in CASES:
        raise ValueError(case)
    w, h = image.size
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    light = np.full((h, w), 0.89, np.float32)
    tint = (1, 1, 1)
    if case == "gray":
        light.fill(0.71)
    if case in ("gradient", "mixed", "high"):
        light -= 0.18 * x + 0.055 * y
    if case in ("yellow", "mixed", "high"):
        tint = (1, 0.96, 0.84)
    if case == "blue":
        tint = (0.82, 0.90, 1)
    if case == "deep":
        light -= 0.59 * np.exp(-((x - 0.48) ** 2 / 0.034 + (y - 0.48) ** 2 / 0.10))
    if case in ("phone", "mixed", "high"):
        dx = np.abs(x + 0.06 * y - 0.61) - 0.184
        dy = np.abs(y - 0.60) - 0.256
        distance = np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) + np.minimum(
            np.maximum(dx, dy), 0
        )
        light -= 0.31 / (1 + np.exp((distance - 0.026) / 0.012))
    rng = np.random.default_rng(110)
    noise = 1.9 if case in ("mixed", "high", "jpeg60", "jpeg93") else 0.7
    data = np.array(image)
    grain = rng.standard_normal((h, w), dtype=np.float32) * noise
    for i, factor in enumerate(tint):
        data[:, :, i] = np.clip(np.rint(data[:, :, i] * factor * light + grain), 0, 255).astype(
            np.uint8
        )
    quality = {"jpeg60": 60, "jpeg93": 93, "mixed": 89, "high": 90}.get(case, 97)
    buf = BytesIO()
    Image.fromarray(data).save(buf, "JPEG", quality=quality, subsampling=0)
    return Image.open(buf).convert("RGB"), buf.getvalue()


def main() -> None:
    OUT.mkdir(exist_ok=True, parents=True)
    original = reference()
    original.save(OUT / "reference.png")
    (OUT / "photo.jpg").write_bytes(photo(original, "mixed")[1])


if __name__ == "__main__":
    main()
