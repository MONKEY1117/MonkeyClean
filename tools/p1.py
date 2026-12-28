"""Run with python -m tools.p1 at the repository root."""

import json
import platform
import statistics
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFont

from monkeyclean.core.baseline import remove_background
from monkeyclean.core.extraction import Pixels
from monkeyclean.core.settings import Mode, Settings
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.processing import process
from tools.fixtures import chart, metrics

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/p1"
SAMPLES = ROOT / "samples"


def find_reference(source: Path, folder: Path) -> Path | None:
    for suffix in (".png", "_transparent.png"):
        candidate = folder / f"{source.stem}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def compare(actual: Pixels, expected: Pixels) -> dict:
    """Exact BGRA comparison, including hidden RGB. No resampling."""
    stats = {"actual": list(actual.shape), "expected": list(expected.shape)}
    if actual.shape != expected.shape:
        return {**stats, "equal": False}
    diff = cv2.absdiff(actual, expected)
    alpha = diff[:, :, 3]
    return {
        **stats,
        "equal": not bool(diff.any()),
        "rgb_pixels": int(np.any(diff[:, :, :3], axis=2).sum()),
        "alpha_pixels": int(np.count_nonzero(alpha)),
        "alpha_mae": float(alpha.mean()),
        "alpha_max": int(alpha.max()),
        "different_fraction": float(np.any(diff, axis=2).mean()),
    }


def checker(size: tuple[int, int]) -> Image.Image:
    x, y = size
    pattern = (np.arange(y)[:, None] // 16 + np.arange(x) // 16) % 2
    return Image.fromarray((216 + 28 * pattern).astype(np.uint8)).convert("RGB")


def board(images: dict[str, Image.Image], path: Path) -> None:
    """Four same-scale composites, each with a 1:1 ink detail."""
    panel = Image.new("RGB", (1520, 1120), "#e6ebef")
    canvas = ImageDraw.Draw(panel)
    title = ImageFont.load_default(26)
    small = ImageFont.load_default(17)
    ink = 255 - np.asarray(images["adaptive"].convert("L"))
    h, w = ink.shape
    if h >= 466 and w >= 206:
        density = cv2.boxFilter(ink, cv2.CV_32F, (206, 466), normalize=False)
        _, _, _, (left, top) = cv2.minMaxLoc(density[233 : h - 232, 103 : w - 102])
    else:
        left, top = 0, 0
    for i, (label, im) in enumerate(images.items()):
        x, y = 20 + 750 * (i % 2), 16 + 552 * (i // 2)
        canvas.rounded_rectangle((x, y, x + 730, y + 536), radius=12, fill="white")
        canvas.text((x + 18, y + 10), label.title(), font=title, fill="#123452")
        canvas.text((x + 510, y + 18), f"1:1   /   x{left}   y{top}", font=small, fill="#34526a")
        thumb = im.copy()
        thumb.thumbnail((485, 470), Image.Resampling.LANCZOS)
        panel.paste(thumb, (x + 10 + (485 - thumb.width) // 2, y + 56 + (470 - thumb.height) // 2))
        tile = im.crop((left, top, min(w, left + 206), min(h, top + 466)))
        panel.paste(tile, (x + 510, y + 56))
        canvas.rectangle((x + 509, y + 55, x + 716, y + 522), outline="#d3dce5")
    panel.save(path)


def evaluate(
    bgr: Pixels, folder: Path, mask: Pixels | None = None, reference: Path | None = None
) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    to_pillow(bgr).save(folder / "source.png")
    if mask is not None:
        Image.fromarray(mask).save(folder / "mask.png")
    report = {}
    previews = {}
    strong = None
    for mode in Mode:
        start = perf_counter()
        out = process(bgr, Settings(mode))
        row = {"ms": round(1000 * (perf_counter() - start), 3)}
        if mask is not None:
            row.update(metrics(out[:, :, 3], mask))
        image = to_pillow(out)
        path = folder / f"{mode}.png"
        image.save(path)
        if not np.array_equal(load_image(path), out):
            raise AssertionError(f"PNG round-trip failed for {path}")
        if mode == Mode.ADAPTIVE:
            if bgr.shape[2] == 3:
                row["baseline"] = compare(out, remove_background(bgr))
            if reference is not None and reference.is_file():
                row["expected_png"] = compare(out, load_image(reference))
            row["historical_png"] = (
                ("passed" if row["expected_png"]["equal"] else "failed")
                if "expected_png" in row
                else "not_run"
            )
            strong = out[:, :, 3] > 200
        if strong is not None:
            row["baseline_strong_below_128"] = int(np.sum(strong & (out[:, :, 3] < 128)))
        white = Image.new("RGB", image.size, "white")
        white.paste(image, mask=image.getchannel("A"))
        white.save(folder / f"{mode}_white.png")
        grid = checker(image.size)
        grid.paste(image, mask=image.getchannel("A"))
        grid.save(folder / f"{mode}_checker.png")
        previews[str(mode)] = white
        report[str(mode)] = row
    board(previews, folder / "comparison.png")
    return report


def overview(names: list[str]) -> None:
    """Summarize full-frame composites in groups of three samples."""
    for offset in range(0, len(names), 3):
        group = names[offset : offset + 3]
        sheet = Image.new("RGB", (1516, 76 + len(group) * 370), "#e7edf2")
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default(26)
        for column, key in enumerate(["source", *(f"{m}_white" for m in Mode)]):
            x = 18 + column * 300
            label = key.split("_")[0].title()
            draw.text((x + 4, 20), label, font=font, fill="#15384e")
            for row, name in enumerate(group):
                y = 66 + row * 370
                draw.rectangle((x, y, x + 280, y + 320), fill="white")
                with Image.open(OUT / name / f"{key}.png") as img:
                    img.thumbnail((280, 320), Image.Resampling.LANCZOS)
                    sheet.paste(img, (x + (280 - img.width) // 2, y + (320 - img.height) // 2))
                if column == 0:
                    draw.text((x, y + 326), name, font=ImageFont.load_default(16), fill="#324a60")
        sheet.save(OUT / f"overview_{1 + offset // 3}.png")


def benchmark() -> dict:
    timings = {}
    for w, h in [(1920, 1080), (4000, 3000), (5120, 3840)]:
        img, _ = chart("shadow", w, h)
        table = {}
        for mode in Mode:
            settings = Settings(mode)
            runs = []
            for _ in range(3):
                start = perf_counter()
                output = process(img, settings)
                runs.append(round(1000 * (perf_counter() - start), 2))
                del output
            table[str(mode)] = {"ms": runs, "median_ms": statistics.median(runs)}
        timings[f"{w}x{h}"] = table
        print(w, h, [v["median_ms"] for v in table.values()], flush=True)
    return timings


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    samples = {}
    failed = []
    for path in sorted((SAMPLES / "input").glob("*")):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
            continue
        try:
            rows = evaluate(
                load_image(path),
                OUT / path.name,
                reference=find_reference(path, SAMPLES / "expected"),
            )
            samples[path.name] = rows
            checks = rows["adaptive"]
            print(
                path.name,
                "independent baseline:",
                checks.get("baseline", {}).get("equal", "not_run"),
                "historical PNG:",
                checks["historical_png"],
            )
            for key in ("baseline", "expected_png"):
                if not rows["adaptive"].get(key, {}).get("equal", True):
                    failed.append(f"{path.name} {key}")
        except (OSError, ValueError, cv2.error) as error:
            failed.append(f"{path.name} {error}")
    overview(list(samples))
    synthetic = {}
    for kind in ("digital", "shadow", "faint"):
        pixels, mask = chart(kind)
        synthetic[kind] = evaluate(pixels, OUT / kind, mask)
    report = {
        "system": platform.platform(),
        "cpu": platform.processor(),
        "python": platform.python_version(),
        "opencv": cv2.__version__,
        "threads": cv2.getNumThreads(),
        "numpy": np.__version__,
        "pillow": PIL.__version__,
        "samples": samples,
        "synthetic": synthetic,
        "failures": failed,
        "performance": benchmark(),
    }
    (OUT / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8"
    )
    print(OUT)
    if failed:
        raise SystemExit(str(failed))


if __name__ == "__main__":
    main()
