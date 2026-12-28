"""Create public synthetic sample pages from vector constructions, without private inputs."""

from math import cos, pi, sin, sqrt, tau
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUTPUT = Path(__file__).resolve().parents[1] / "artifacts" / "demo"
WIDTH, HEIGHT, SCALE = 1600, 1280, 2


class Page:
    """A high resolution ink layer on a slightly shaded synthetic sheet."""

    def __init__(self, title: str, number: int, ink: tuple[int, int, int]):
        self.ink = ink
        self.rng = np.random.default_rng(1117 + number)
        self.layer = Image.new("L", (WIDTH * SCALE, HEIGHT * SCALE))
        self.pen = ImageDraw.Draw(self.layer)
        self.text(800, 93, title, 76)
        self.line([(520, 92), (184, 92)], 3)
        self.line([(1080, 92), (1416, 92)], 3)
        self.star(146, 92, 19)
        self.star(1454, 92, 19)

    def line(self, points: list[tuple[float, float]], width: float = 4, *, erase: bool = False):
        self.pen.line(
            [(round(x * SCALE), round(y * SCALE)) for x, y in points],
            fill=0 if erase else 255,
            width=round(width * SCALE),
            joint="curve",
        )

    def text(self, x: float, y: float, s: str, size: int = 44, font: str = "simkai.ttf"):
        face = ImageFont.truetype(font, size * SCALE)
        self.pen.text((x * SCALE, y * SCALE), s, fill=255, font=face, anchor="mm")

    def arc(self, x, y, r, a=0.0, b=tau, width=4, ratio=1.0):
        n = max(10, int(r * (b - a) / 5))
        points = [(x + r * cos(t), y + ratio * r * sin(t)) for t in np.linspace(a, b, n + 1)]
        self.line(points, width)

    def star(self, x, y, r):
        self.line(
            [
                (
                    x + (r if i % 2 == 0 else r * 0.26) * cos(i * pi / 4),
                    y + (r if i % 2 == 0 else r * 0.26) * sin(i * pi / 4),
                )
                for i in range(9)
            ],
            3,
        )

    def dash(self, x, y, x2, y2, step=22, width=3):
        n = max(1, int(np.hypot(x2 - x, y2 - y) / step))
        for i in range(n):
            self.line([(x + (x2 - x) * k / n, y + (y2 - y) * k / n) for k in (i, i + 0.55)], width)

    def arrow(self, x, y, x2, y2, size=21, width=4):
        self.line([(x, y), (x2, y2)], width)
        angle = np.arctan2(y - y2, x - x2)
        self.line(
            [
                (x2 + size * cos(angle - 0.44), y2 + size * sin(angle - 0.44)),
                (x2, y2),
                (x2 + size * cos(angle + 0.44), y2 + size * sin(angle + 0.44)),
            ],
            width,
        )

    def save(self, name: str):
        mask = self.layer.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        alpha = np.asarray(mask).astype(np.float32) / 255
        y, x = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
        paper = 243 - 42 * ((x / WIDTH - 0.58) ** 2 + (0.32 - y / HEIGHT) ** 2)
        paper -= 15 * np.exp(-x / 180)
        paper += self.rng.normal(0, 0.75, x.shape)
        color = paper[:, :, None] + np.array([3, 1, -5], np.float32)
        result = (
            color * (1 - alpha[:, :, None]) + np.array(self.ink, np.float32) * alpha[:, :, None]
        )
        Image.fromarray(result.clip(0, 255).astype(np.uint8)).save(OUTPUT / name)


def earth(page: Page):
    x, y, r = 800, 678, 178
    page.arc(x, y, r, width=6)
    page.arc(x, y, r + 10, -2.7, -0.8, 2.5)
    page.arc(x, y, r + 10, 0.1, 1.3, 2.5)
    for i in range(-16, 17):
        dy = i * 10
        dx = sqrt(r * r - dy * dy)
        page.line([(x - dx, y + dy), (x + dx, y + dy)], 2.5)
    # Stylized continents in an orthographic view of the Atlantic.
    continents = [
        [
            (-142, -97),
            (-119, -122),
            (-84, -141),
            (-56, -129),
            (-46, -139),
            (-7, -139),
            (7, -125),
            (-15, -113),
            (-43, -109),
            (-34, -84),
            (-12, -88),
            (5, -68),
            (-35, -51),
            (-63, -17),
            (-61, -8),
            (-82, -24),
            (-100, -13),
            (-78, 6),
            (-54, 11),
            (-53, 23),
            (-78, 16),
            (-97, -2),
            (-123, -17),
            (-136, -39),
            (-131, -61),
            (-145, -70),
        ],
        [
            (-61, 14),
            (-32, 11),
            (-7, 25),
            (0, 39),
            (25, 49),
            (6, 77),
            (4, 97),
            (-22, 110),
            (-42, 143),
            (-52, 136),
            (-50, 111),
            (-55, 85),
            (-79, 63),
            (-81, 40),
        ],
        [(10, -118), (18, -146), (41, -157), (73, -144), (68, -124), (41, -104), (24, -89)],
        [
            (82, -58),
            (107, -75),
            (99, -85),
            (126, -100),
            (155, -64),
            (160, -38),
            (138, -44),
            (124, -30),
            (132, -16),
            (105, -25),
            (96, -40),
            (68, -32),
            (65, -44),
            (88, -48),
        ],
        [
            (78, -19),
            (105, -24),
            (119, -11),
            (150, -12),
            (165, 13),
            (153, 48),
            (135, 70),
            (100, 116),
            (87, 101),
            (88, 76),
            (75, 55),
            (78, 38),
            (47, 35),
            (36, 15),
            (55, -9),
        ],
    ]
    for shape in continents:
        poly = [(x + i, y + j) for i, j in shape]
        page.pen.polygon([(i * SCALE, j * SCALE) for i, j in poly], fill=0)
        page.line(poly + poly[:1], 4.5)
    page.dash(870, 508, 901, 432, 14)
    page.dash(730, 848, 699, 924, 14)
    page.text(914, 410, "N", 34, "georgiai.ttf")
    page.text(687, 951, "S", 32, "georgiai.ttf")
    page.text(800, 925, "地球", 46)


def moon(page: Page, x, y, index):
    r = 80
    page.arc(x, y, r, width=5.5)
    page.arc(x, y, r + 6, pi * 1.15, pi * 1.7, 2)
    # Illuminated fraction changes as (1 - cos(theta)) / 2.
    side = 1 if index <= 4 else -1
    k = cos(index * pi / 4)
    if index != 4:
        for h in range(-75, 76, 7):
            w = sqrt(r * r - h * h)
            page.line([(x - side * w, y + h), (x + side * w * k, y + h)], 3.6)
    if index % 4:
        path = [
            (x + side * k * r * cos(t), y + r * sin(t)) for t in np.linspace(-pi / 2, pi / 2, 48)
        ]
        page.line(path, 4)
    if 2 <= index <= 6:
        for cx, cy, cr in [(31, -28, 14), (20, 40, 12), (49, 11, 7)]:
            page.arc(x + side * cx, y + cy, cr, width=2.5)
            page.arc(x + side * cx, y + cy, cr - 5, pi, pi * 1.6, 2)
    if index == 4:
        page.arc(x - 30, y - 5, 19, width=3)
        page.arc(x - 27, y - 4, 14, pi, pi * 1.7, 2)
    page.text(
        x,
        y + 118,
        ("新月", "蛾眉月", "上弦月", "盈凸月", "满月", "亏凸月", "下弦月", "残月")[index],
        44,
    )


def lunar():
    p = Page("月 相 观 测 图", 1, (24, 58, 99))
    earth(p)
    for j in range(8):
        a = j * pi / 4
        moon(p, 800 + 537 * cos(a), 678 - 412 * sin(a), j)

    def orbit(t):
        return (800 + 537 * cos(t * tau / 96), 678 - 412 * sin(t * tau / 96))

    for i in range(96):
        if i % 12 not in range(4, 9) or i in (16, 17, 18, 29, 30, 31, 51, 52, 90, 91):
            continue
        p.line([orbit(i), orbit(i + 0.57)], 3.8)
        if i % 12 == 6 or i == 88:
            p.arrow(*orbit(i), *orbit(i + 0.8), size=20)
    for x, y, r in [
        (181, 344, 24),
        (236, 300, 12),
        (1428, 356, 20),
        (1356, 282, 11),
        (595, 543, 16),
        (1045, 783, 17),
        (535, 746, 10),
        (982, 482, 10),
        (186, 934, 16),
        (230, 982, 10),
        (1370, 932, 25),
        (1422, 987, 11),
    ]:
        p.star(x, y, r)
    for x, y in [
        (195, 391),
        (351, 216),
        (151, 593),
        (1135, 167),
        (1375, 428),
        (1246, 835),
        (543, 459),
        (1045, 571),
        (562, 883),
        (1440, 912),
    ]:
        p.arc(x, y, 4, width=5)
    for y in [639, 678, 717]:
        p.arrow(1540, y, 1453, y, 16, 3.5)
    p.text(1494, 587, "日光", 36)
    p.text(253, 1162, "T ≈ 29.53 d", 48, "georgiai.ttf")
    p.line([(111, 1207), (382, 1202)], 3)
    p.text(1328, 1176, "Lunar phases", 42, "segoepr.ttf")
    p.save("01 月相观测.png")


def circuit():
    p = Page("低 通 滤 波 器", 2, (59, 43, 79))
    p.text(800, 210, "RC low-pass filter", 48, "segoepr.ttf")
    # A series resistor and a shunt capacitor with an AC input.
    p.line([(255, 452), (255, 314), (531, 314)], 6)
    p.line([(531, 314), (531, 270), (795, 270), (795, 358), (531, 358), (531, 314)], 6)
    p.line([(795, 314), (1352, 314)], 6)
    p.line([(255, 582), (255, 720), (1352, 720)], 6)
    p.line([(1001, 314), (1001, 489)], 6)
    p.line([(1001, 549), (1001, 720)], 6)
    for y in (489, 549):
        p.line([(902, y), (1100, y)], 8)
    for y in (314, 720):
        p.arc(1368, y, 16, width=5)
        p.arc(1001, y, 6, width=12)
    p.text(660, 423, "R", 58, "georgiai.ttf")
    p.text(1172, 510, "C", 58, "georgiai.ttf")
    p.arc(255, 517, 65, width=5)
    p.line([(215 + x, 517 - 21 * sin(x * tau / 80)) for x in range(81)], 4)
    p.arrow(425, 390, 425, 645, 25)
    p.arrow(1368, 390, 1368, 645, 25)
    p.text(527, 511, "Vin", 48, "georgiai.ttf")
    p.text(1470, 511, "Vout", 48, "georgiai.ttf")
    p.line([(945, 720), (945, 775)], 6)
    for i in range(3):
        d = 60 - i * 18
        p.line([(945 - d, 775 + i * 16), (945 + d, 775 + i * 16)], 5)
    p.arrow(187, 1137, 790, 1137, 26)
    p.arrow(187, 1137, 187, 851, 26)
    p.text(738, 1195, "f", 44, "georgiai.ttf")
    p.text(161, 813, "|H|", 44, "georgiai.ttf")
    p.line([(187 + x, 1137 - 236 / sqrt(1 + (x / 160) ** 2)) for x in range(540)], 6)
    p.dash(187, 970, 347, 970)
    p.dash(347, 970, 347, 1137)
    p.text(347, 1181, "fc", 46, "georgiai.ttf")
    p.text(1124, 939, "截止频率", 54)
    p.text(965, 1074, "fc =", 63, "georgiai.ttf")
    p.text(1204, 1022, "1", 64, "georgiai.ttf")
    p.line([(1060, 1074), (1347, 1074)], 4)
    p.text(1204, 1126, "2πRC", 64, "georgiai.ttf")
    p.save("02 电路笔记.png")


def function():
    p = Page("三 角 函 数", 3, (18, 80, 83))
    p.text(800, 200, "y = sin x", 64, "georgiai.ttf")
    # Unit circle and the phase of the matching sine wave.
    angle = pi / 3
    cx, cy, r = 339, 653, 225
    p.arrow(61, cy, 619, cy)
    p.arrow(cx, 936, cx, 356)
    p.arc(cx, cy, r, width=6)
    p.arc(cx, cy, 65, -angle, 0, 4)
    p.text(417, 597, "x", 38, "georgiai.ttf")
    p.text(cx - 31, cy + 36, "O", 39, "georgiai.ttf")
    dx, dy = cx + r * cos(angle), cy - r * sin(angle)
    p.line([(cx, cy), (dx, dy), (dx, cy)], 5)
    p.line([(dx - 27, cy), (dx - 27, cy - 27), (dx, cy - 27)], 4)
    p.arc(dx, dy, 6, width=12)
    p.text(dx + 73, dy - 54, "P", 55, "georgiai.ttf")
    p.arrow(690, cy, 1536, cy, 28, 5)
    p.arrow(741, 964, 741, 335, 28, 5)
    p.text(1518, 709, "x", 46, "georgiai.ttf")
    p.text(722, 294, "y", 46, "georgiai.ttf")
    p.text(703, cy + 35, "O", 38, "georgiai.ttf")
    wavelength = 722
    x0 = 741
    for j in [1, 3]:
        x = x0 + j * wavelength / 4
        y = cy - r if j == 1 else cy + r
        p.dash(x0, y, x, y)
        p.dash(x, y, x, cy)
        p.text(x0 - 49, y, str(2 - j), 39, "georgiai.ttf")
    p.dash(dx, dy, x0 + wavelength / 6, dy)
    p.line([(x0 + x, cy - r * sin(x * tau / wavelength)) for x in range(wavelength + 1)], 7)
    p.arc(x0 + wavelength / 6, dy, 6, width=12)
    p.line([(x0 + wavelength / 6, dy), (x0 + wavelength / 6, cy)], 4)
    p.text(x0 + wavelength / 6, cy + 47, "x", 50, "georgiai.ttf")
    p.text(x0 + wavelength / 2 - 22, cy + 47, "π", 47, "georgiai.ttf")
    p.text(x0 + wavelength - 29, cy - 59, "2π", 47, "georgiai.ttf")
    p.text(341, 1050, "单位圆", 54)
    p.text(1124, 1050, "正弦曲线", 54)
    p.text(801, 1167, "sin (x + 2π) = sin x", 53, "georgiai.ttf")
    p.save("03 函数图像.png")


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    lunar()
    circuit()
    function()
