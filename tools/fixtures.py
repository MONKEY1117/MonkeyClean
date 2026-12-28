"""Reproducible line art with separate ground-truth stroke coverage."""

import cv2
import numpy as np

from monkeyclean.core.extraction import Pixels


def chart(kind: str, width: int = 960, height: int = 600) -> tuple[Pixels, Pixels]:
    """Return BGR and independent 8-bit geometric coverage (not ink darkness)."""
    mask = np.zeros((height, width), np.uint8)
    for y in range(45, height - 30, 110):
        cv2.arrowedLine(mask, (25, y), (width - 30, y), 255, 1, cv2.LINE_AA, tipLength=24 / width)
        for x in range(40, width - 35, 125):
            cv2.rectangle(mask, (x, y + 20), (x + 45, y + 55), 255, 2, cv2.LINE_AA)
            cv2.line(mask, (x, y + 55), (x + 45, y + 20), 255, 1, cv2.LINE_AA)
            cv2.circle(mask, (x + 75, y + 37), 14, 255, 1, cv2.LINE_AA)
            for offset in range(0, 70, 14):
                cv2.line(mask, (x + offset, y - 20), (x + offset + 6, y - 20), 255, 1, cv2.LINE_AA)
    paper = np.full(mask.shape, 255, np.uint8)
    darkness = 1.0
    if kind == "shadow":
        paper[:] = np.linspace(235, 165, width, dtype=np.uint8)
        cv2.ellipse(
            paper,
            (width // 2, height // 2),
            (width // 4, height // 3),
            15,
            0,
            360,
            82,
            -1,
            cv2.LINE_AA,
        )
        paper = cv2.GaussianBlur(paper, (5, 5), 0.9)
        darkness = 0.90
    elif kind == "faint":
        noise = np.random.default_rng(1117).normal(0, 1.4, mask.shape)
        paper = np.rint(noise + 220).astype(np.uint8)
        darkness = 0.052
    elif kind != "digital":
        raise ValueError(kind)
    gray = np.rint(paper * (1 - mask.astype(np.float32) * (darkness / 255))).astype(np.uint8)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), mask


def metrics(alpha: Pixels, mask: Pixels) -> dict[str, float]:
    """Measure background leakage, core coverage, and geometric MAE in alpha units."""
    core = alpha[mask >= 200]
    paper = alpha[mask == 0]
    return {
        "paper_mean": float(paper.mean()),
        "paper_nonzero_pct": float(100 * np.count_nonzero(paper) / paper.size),
        "paper_max": int(paper.max()),
        "stroke_mean": float(core.mean()),
        "stroke_nonzero_pct": float(100 * np.count_nonzero(core) / core.size),
        "coverage_mae": float(cv2.absdiff(alpha, mask).mean()),
    }
