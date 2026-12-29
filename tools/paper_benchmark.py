"""Run independent A/B/C comparisons on deterministic synthetic paper captures."""

import ctypes
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from monkeyclean.core.extraction import Pixels
from monkeyclean.core.paper import clean_paper
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.processing import process
from tools.paper_sample import CASES, OUT, photo, reference


def composite(image: Pixels) -> Pixels:
    transparent = to_pillow(process(image))
    white = Image.new("RGB", transparent.size, "white")
    white.paste(transparent, mask=transparent.getchannel("A"))
    return cv2.cvtColor(np.asarray(white), cv2.COLOR_RGB2BGR)


def normalize(image: Pixels) -> Pixels:
    k = max(5, int(min(image.shape[:2]) * 0.018) | 1)
    field = cv2.morphologyEx(image, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    field = cv2.GaussianBlur(field, (0, 0), k / 5)
    return cv2.divide(image, np.maximum(field, 1), scale=255)


METHODS = {"A": composite, "B": normalize, "C": clean_paper}


def memory_mib() -> float:
    """Process high water mark, including the input image and Python runtime."""
    if sys.platform == "win32":
        from ctypes import wintypes

        class Info(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t),
                ("counters", ctypes.c_size_t * 7),
            ]

        info = Info()
        info.cb = ctypes.sizeof(info)
        proc = ctypes.windll.kernel32.GetCurrentProcess
        proc.restype = wintypes.HANDLE
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            wintypes.HANDLE(proc()), ctypes.byref(info), info.cb
        ):
            raise ctypes.WinError()
        return info.peak / (1024**2)
    import resource

    units = 1024**2 if sys.platform == "darwin" else 1024
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / units


def measure(source: Pixels, ref: Pixels, output: Pixels) -> dict:
    """Use masks from the clean reference, never masks from the output."""
    target = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)
    visible = cv2.cvtColor(output, cv2.COLOR_BGR2GRAY)
    blank = np.all(ref == 255, axis=2)
    foreground = target <= 227
    color = cv2.subtract(ref.max(axis=2), ref.min(axis=2)) > 75
    # Reject antialias fringes around pale text when estimating print legibility.
    scale = target.shape[1] / 1200

    def region(x, y, x2, y2):
        return np.s_[round(y * scale) : round(y2 * scale), round(x * scale) : round(x2 * scale)]

    def retained(rect, threshold):
        mask = target[rect] < threshold
        return float(np.mean(visible[rect][mask] < 250) * 100)

    return {
        "white_pct": float(np.all(output[blank] == 255, axis=1).mean() * 100),
        "blank_sd": float(visible[blank].std()),
        "text_pct": retained(region(95, 1341, 840, 1390), 155),
        "grid_pct": retained(region(92, 1050, 1108, 1330), 150),
        "pale_pct": retained(region(92, 740, 1108, 884), 245),
        "ink_lost_pct": float(np.mean(visible[foreground] >= 250) * 100),
        "color_mae": float(cv2.absdiff(output, ref)[color].mean()),
        "photo_sd": float(cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)[blank].std()),
    }


def worker(method: str, case: str, folder: str) -> None:
    workspace = Path(folder)
    source = load_image(workspace / "input.jpg")
    source.setflags(write=False)
    start = perf_counter()
    result = METHODS[method](source)
    elapsed = (perf_counter() - start) * 1000
    peak = memory_mib()
    ref = load_image(workspace / "expected.png")
    if case == "mixed":
        to_pillow(result).save(OUT / ("result.png" if method == "C" else method + ".png"))
    data = measure(source, ref, result) | {"ms": elapsed, "peak_mib": peak}
    print(json.dumps({"case": case, "method": method, **{k: round(v, 4) for k, v in data.items()}}))


def plate(images: list[tuple[str, Image.Image]], name: str, width: int, *, detail=False):
    """Lay out unretouched results and identical crops for visual inspection."""
    margin, gap = 24, 16
    height = round(width * 4 / 3) if not detail else 660
    content = Image.new(
        "RGB", (margin * 2 + (width + gap) * len(images) - gap, margin * 2 + height + 64), "#ecf1f7"
    )
    draw = ImageDraw.Draw(content)
    font = ImageFont.truetype("msyhbd.ttc", 22 if width < 500 else 28)
    for i, (label, im) in enumerate(images):
        x = margin + i * (gap + width)
        draw.text((x + 4, margin + 26), label, fill="#193552", font=font, anchor="lm")
        y = margin + 64
        if detail:
            for area in ((88, 64, 256, 176), (554, 957, 722, 1069), (88, 1312, 256, 1424)):
                crop = im.crop(area).resize((width, width * 2 // 3), Image.Resampling.NEAREST)
                content.paste(crop, (x, y))
                y += width * 2 // 3 + 10
        else:
            content.paste(im.resize((width, height), Image.Resampling.LANCZOS), (x, y))
    content.save(OUT / name)


def plates():
    names = ["reference.png", "photo.jpg", "A.png", "B.png", "result.png"]
    labels = ["干净参考底版", "模拟照片", "A   白底合成", "B   光照归一化", "C   纸张净化（默认）"]
    images = [(s, Image.open(OUT / n).convert("RGB")) for s, n in zip(labels, names, strict=True)]
    plate([images[1], ("纸张净化   /   默认参数", images[-1][1])], "comparison.png", 660)
    plate(images, "candidates.png", 320)
    plate(images, "detail.png", 320, detail=True)


def benchmark(workspace: Path):
    OUT.mkdir(parents=True, exist_ok=True)
    ref = reference()
    ref.save(OUT / "reference.png")
    results = []
    for case in CASES:
        expected = ref.resize((3000, 4000), Image.Resampling.LANCZOS) if case == "high" else ref
        expected.save(workspace / "expected.png")
        _, raw = photo(expected, case)
        (workspace / "input.jpg").write_bytes(raw)
        if case == "mixed":
            (OUT / "photo.jpg").write_bytes(raw)
        for method in METHODS:
            msg = subprocess.check_output(
                [sys.executable, "-m", "tools.paper_benchmark", method, case, str(workspace)]
            )
            row = json.loads(msg)
            results.append(row)
            print(row, flush=True)
    (OUT / "metrics.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    plates()


if __name__ == "__main__":
    if len(sys.argv) == 4:
        worker(*sys.argv[1:])
    elif len(sys.argv) == 2 and sys.argv[1] == "plates":
        plates()
    else:
        with TemporaryDirectory() as temp:
            benchmark(Path(temp))
