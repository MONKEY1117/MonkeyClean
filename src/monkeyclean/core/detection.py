"""Conservative document boundary detection on a bounded, EXIF-oriented frame."""

import cv2
import numpy as np

from .extraction import Pixels

type Quad = tuple[tuple[float, float], ...]


def order_corners(points) -> Quad:
    """Return cyclic TL, TR, BR, BL coordinates without changing their units."""
    p = np.asarray(points, dtype=np.float32)
    if p.shape != (4, 2) or not np.isfinite(p).all():
        raise ValueError("Expected four finite points")
    vec = p - p.mean(axis=0)
    p = p[np.argsort(np.arctan2(vec[:, 1], vec[:, 0]))]
    if not cv2.isContourConvex(p) or cv2.contourArea(p) < 1e-8:
        raise ValueError("Expected a convex quadrilateral")
    p = np.roll(p, -int(p.sum(axis=1).argmin()), axis=0)
    return tuple((float(x), float(y)) for x, y in p)


def _candidates(gray):
    """Contour proposals from edge chains and both intensity polarities."""
    edges = cv2.Canny(gray, 18, 54, L2gradient=True)
    joined = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    _, segment = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU)
    smooth = cv2.GaussianBlur(gray, (0, 0), 6)
    local = cv2.compare(cv2.absdiff(gray, smooth), 4, cv2.CMP_GT)
    area = gray.size
    seen = []
    for binary in (joined, segment, local):
        contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            if cv2.contourArea(c) < area * 0.21:
                continue
            hull = cv2.convexHull(c)
            length = cv2.arcLength(hull, True)
            for tol in (0.008, 0.019, 0.036):
                approx = cv2.approxPolyDP(hull, tol * length, True)
                if len(approx) != 4:
                    continue
                p = np.array(order_corners(approx[:, 0]), np.float32)
                if any(np.max(np.abs(p - a)) < 2 for a in seen):
                    break
                seen.append(p)
                yield p
                break


def _evaluate(gray, p):
    h, w = gray.shape
    if np.min(p) < 3 or np.min((w - 1, h - 1) - p) < 3:
        return None
    sides = np.roll(p, -1, axis=0) - p
    lengths = np.linalg.norm(sides, axis=1)
    if lengths.min() < min(h, w) * 0.24:
        return None
    unit = sides / lengths[:, None]
    if abs((unit * np.roll(unit, 1, axis=0)).sum(axis=1)).max() > 0.72:
        return None
    centers = (
        p[:, None, :]
        + sides[:, None, :] * np.linspace(0.04, 0.96, 108, dtype=np.float32)[None, :, None]
    )
    normals = np.stack([-unit[:, 1], unit[:, 0]], axis=1)
    distance = max(3, min(h, w) * 0.009)

    def sample(d):
        m = centers + d * normals[:, None, :]
        return cv2.remap(gray, m, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(
            np.float32
        )

    inside = sample(distance)
    outside = sample(-distance)
    diff = inside - outside
    median = np.median(diff, axis=1)
    sign = np.sign(median)[:, None]
    # Test for a persistent step rather than the narrow dark outline of a table.
    fraction = np.mean(
        (diff * sign > 9) & ((sample(distance * 1.6) - sample(-distance * 1.6)) * sign > 7), axis=1
    )
    if np.min(fraction) < 0.63 or np.mean(fraction) < 0.78 or np.median(inside) < 108:
        return None
    if abs(median).min() < 11:
        return None
    offsets = np.arange(-8, 9, dtype=np.float32)
    profiles = np.stack([sample(d) for d in offsets])
    jumps = (profiles[2:] - profiles[:-2]) * sign
    best = np.argmax(jumps, axis=0)
    strong = np.max(jumps, axis=0)
    left = np.take_along_axis(jumps, np.maximum(best - 1, 0)[None, ...], axis=0)[0]
    right = np.take_along_axis(jumps, np.minimum(best + 1, len(jumps) - 1)[None, ...], axis=0)[0]
    offset = best - 7 + 0.5 * (right - left) / np.maximum(2 * strong - right - left, 0.01)
    sharp = (strong > np.maximum(5, abs(median[:, None]) * 0.22)).mean(axis=1)
    if sharp.min() < 0.55:
        return None
    # A desktop, unlike a printed frame, is rarely surrounded by dark text
    # on white. Veto a crop where a bright exterior carries visible writing.
    if np.median(outside) > 215:
        ext = np.ones(gray.shape, np.uint8)
        cv2.fillConvexPoly(ext, p.astype(np.int32), 0)
        ext = cv2.erode(ext, np.ones((17, 17), np.uint8))
        if np.count_nonzero((gray < 140) & (ext > 0)) > gray.size * 0.0007:
            return None
    lines = []
    for i in range(4):
        valid = (strong[i] > 5) & (diff[i] * sign[i] > 8)
        xy = centers[i, valid] + offset[i, valid, None] * normals[i]
        if len(xy) < 45:
            return None
        vx, vy, x, y = cv2.fitLine(xy, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append([vy, -vx, vx * y - vy * x])
    lines = np.array(lines)
    points = np.cross(np.roll(lines, 1, axis=0), lines)
    if np.min(abs(points[:, 2])) < 0.4:
        return None
    corners = points[:, :2] / points[:, 2:]
    if np.min(corners) < 2 or np.min((w - 1, h - 1) - corners) < 2 or np.max(abs(corners - p)) > 13:
        return None
    score = cv2.contourArea(corners) / gray.size * np.mean(fraction) * np.mean(sharp)
    return score, corners


def detect_page(image: Pixels) -> Quad | None:
    """Only accept a complete, supported boundary. Units are relative to width/height minus 1."""
    if (
        not isinstance(image, np.ndarray)
        or image.dtype != np.uint8
        or image.ndim not in (2, 3)
        or (image.ndim == 3 and image.shape[2] not in (1, 3, 4))
    ):
        raise ValueError("Expected gray, BGR or BGRA uint8")
    h, w = image.shape[:2]
    if min(h, w) < 64:
        return None
    if image.ndim == 3 and image.shape[2] == 4:
        if image[..., 3].min() < 255:
            return None
    scale = min(1.0, 1200 / max(w, h))
    work = (
        cv2.resize(
            image,
            (max(1, round(w * scale)), max(1, round(h * scale))),
            interpolation=cv2.INTER_AREA,
        )
        if scale < 1
        else image
    )
    if work.ndim == 3 and work.shape[2] >= 3:
        work = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(work, (5, 5), 0.95)
    if min(gray.shape) < 64:
        return None
    hits = []
    for p in _candidates(gray):
        result = _evaluate(gray, p)
        if result is not None:
            hits.append(result)
    if not hits:
        return None
    score, best = max(hits, key=lambda pair: pair[0])
    if score < 0.20 or any(
        s > score * 0.78 and abs(q - best).max() > min(gray.shape) * 0.05 for s, q in hits
    ):
        return None
    # Map pixel centers, accounting for OpenCV's half-pixel resize convention.
    original = (best + 0.5) * (w / gray.shape[1], h / gray.shape[0]) - 0.5
    return tuple((float(x), float(y)) for x, y in original / (w - 1, h - 1))
