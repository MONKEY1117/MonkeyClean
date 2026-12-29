"""Evaluate detection and the real auto cleanup pipeline against a known clean form."""

import json
from time import perf_counter

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from monkeyclean.core.detection import detect_page
from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.image_io.pixels import to_pillow
from tools.paper_sample import reference
from tools.perspective_sample import OUT, SCENES, SIZE, capture


def grid_error(gray):
    """Fit actual horizontal and vertical grid lines in reference coordinates."""
    errors = []
    angles = []
    for img, cols, low, high in (
        (gray, [982, 1040, 1330], 102, 1095),
        (gray.T, [92, 465, 681, 1108], 986, 1324),
    ):
        for row in cols:
            ribbon = img[row - 7 : row + 8, low:high]
            valid = (ribbon.min(axis=0) < 200) & (ribbon.max(axis=0) > 235)
            assert valid.mean() > 0.75
            loc = ribbon.argmin(axis=0)[valid] - 7
            slope, _ = np.polyfit(np.arange(low, high)[valid], loc, 1)
            angles.append(abs(float(np.degrees(np.arctan(slope)))))
            errors.append(float(np.abs(loc).mean()))
    return max(angles), np.mean(errors)


def contrast(gray):
    # Peak step at the top and bottom of the black table, ignoring crossings.
    rows = []
    for y in (982, 1330):
        patch = gray[y - 8 : y + 9, 105:1092].astype(float)
        rows.extend(np.abs(np.diff(patch, axis=0)).max(axis=0))
    return np.median(rows)


def measure(clean, output):
    aligned = cv2.resize(output, (1200, 1600), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
    target = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
    blank = cv2.erode(target, np.ones((11, 11), np.uint8)) == 255
    blank[:8] = blank[-8:] = False
    blank[:, :8] = blank[:, -8:] = False
    text = np.s_[408:598, 92:1090]
    printed = target[text] < 128
    legible = cv2.erode(gray, np.ones((7, 7), np.uint8))[text] < 195
    ink = cv2.subtract(clean.max(axis=2), clean.min(axis=2)) > 75
    solid = cv2.erode(ink.astype("uint8"), np.ones((5, 5), np.uint8)) > 0
    angle, error = grid_error(gray)
    return {
        "grid_max_deg": angle,
        "grid_mae_px": error,
        "blank_white_pct": 100 * np.mean((aligned[blank] == 255).all(axis=1)),
        "text_retained_pct": 100 * np.mean(legible[printed]),
        "color_mae": cv2.absdiff(clean, aligned)[solid].mean(),
        "color_retained_pct": 100
        * np.mean((aligned.max(axis=2) - aligned.min(axis=2))[solid] > 40),
        "edge_step_retained_pct": 100 * contrast(gray) / contrast(target),
    }


def compare(items, name):
    canvas = Image.new("RGB", (len(items) * 540 + 20, 734), "#edf3fa")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("msyhbd.ttc", 23)
    for i, (title, image, q) in enumerate(items):
        x = i * 540 + 20
        draw.text((x, 18), title, fill="#143657", font=font)
        pic = to_pillow(image)
        pic.thumbnail((520, 643), Image.Resampling.LANCZOS)
        if q:
            pen = ImageDraw.Draw(pic)
            points = [(round(a * (pic.width - 1)), round(b * (pic.height - 1))) for a, b in q]
            pen.line([*points, points[0]], fill="#2581ff", width=3)
            for a, b in points:
                pen.ellipse((a - 6, b - 6, a + 6, b + 6), fill="white", outline="#2581ff", width=3)
        canvas.paste(pic, (x + (520 - pic.width) // 2, 65 + (643 - pic.height) // 2))
    canvas.save(OUT / name)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    source = reference()
    clean = np.asarray(source)[:, :, ::-1].copy()
    result = []
    examples = {}
    for case in SCENES:
        image, dest, jpeg = capture(source, case)
        image.setflags(write=False)
        started = perf_counter()
        q = detect_page(image)
        dt = (perf_counter() - started) * 1000
        out = clean_paper(image, PaperSettings(auto=True))
        numbers = {
            "case": case,
            "detected": q is not None,
            "detect_ms": dt,
            "width": out.shape[1],
            "height": out.shape[0],
        }
        examples[case] = (image, q, out)
        if q is None:
            assert case in ("partial", "ambiguous")
            np.testing.assert_array_equal(out, clean_paper(image))
            numbers["full_frame_equal"] = True
        else:
            assert case not in ("partial", "ambiguous")
            errors = np.linalg.norm(q * np.subtract(SIZE, 1) - dest, axis=1)
            numbers.update(
                {
                    "corner_mean_px": errors.mean(),
                    "corner_max_px": errors.max(),
                    **measure(clean, out),
                }
            )
        result.append(
            {k: round(float(v), 4) if isinstance(v, float) else v for k, v in numbers.items()}
        )
        print(result[-1], flush=True)
        if case == "irregular":
            (OUT / "camera.jpg").write_bytes(jpeg)
            to_pillow(out).save(OUT / "corrected.png")
    frame, q, out = examples["irregular"]
    compare(
        [("模拟拍摄   /   原图", frame, None), ("自动矫正   /   纸张净化", out, None)],
        "before-after.png",
    )
    compare(
        [
            (title, *examples[case][:2])
            for title, case in (
                ("成功   /   复杂桌面", "complex"),
                ("成功   /   浅色桌面", "white"),
                ("保留整图   /   缺角", "partial"),
                ("保留整图   /   边界不可辨", "ambiguous"),
            )
        ],
        "detection.png",
    )
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
