"""Synthetic camera captures with known four-point geometry."""

from pathlib import Path

import cv2
import numpy as np

from tools.paper_sample import photo, reference

OUT = Path("artifacts/geometry")
SIZE = (1700, 2000)
BASE = ((286, 260), (1434, 92), (1585, 1876), (109, 1746))
SCENES = {
    "front": ((250, 200), (1449, 200), (1449, 1799), (250, 1799)),
    "left": ((94, 93), (1410, 305), (1489, 1601), (124, 1925)),
    "right": ((290, 295), (1480, 99), (1531, 1912), (316, 1635)),
    "up": ((376, 90), (1377, 90), (1534, 1810), (152, 1810)),
    "down": ((115, 77), (1505, 77), (1300, 1930), (420, 1930)),
    "trapezoid": ((426, 191), (1163, 161), (1580, 1856), (123, 1931)),
    "irregular": BASE,
    "complex": BASE,
    "white": BASE,
    "shadow": BASE,
    "partial": ((-178, 130), (1400, 85), (1584, 1803), (157, 1713)),
    "ambiguous": BASE,
}


def capture(ref, case):
    clean = np.asarray(ref)[:, :, ::-1]
    if case == "ambiguous":
        page = clean
        bg = np.full((2000, 1700, 3), 255, np.uint8)
    else:
        page = np.asarray(photo(ref, "deep" if case == "shadow" else "mixed")[0])[:, :, ::-1]
        bg = np.full(
            (2000, 1700, 3), (90, 77, 62) if case != "white" else (250, 251, 253), np.uint8
        )
    if case == "complex":
        rng = np.random.default_rng(38)
        for _ in range(85):
            x, y = rng.integers(0, SIZE)
            cv2.line(
                bg,
                (x, y),
                (x + 510, y - 70),
                tuple(int(k) for k in rng.integers(45, 165, size=3)),
                int(rng.integers(5, 17)),
            )
        cv2.circle(bg, (3, 190), 192, (40, 140, 175), -1)
        cv2.rectangle(bg, (1340, 1232), (1699, 1612), (177, 118, 60), -1)
    src = np.float32([[0, 0], [1199, 0], [1199, 1599], [0, 1599]])
    dest = np.float32(SCENES[case])
    mat = cv2.getPerspectiveTransform(src, dest)
    im = cv2.warpPerspective(page, mat, SIZE, dst=bg, borderMode=cv2.BORDER_TRANSPARENT)
    ok, jpeg = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    assert ok
    return cv2.imdecode(jpeg, cv2.IMREAD_COLOR), dest, jpeg


if __name__ == "__main__":
    from monkeyclean.core.detection import detect_page

    OUT.mkdir(parents=True, exist_ok=True)
    ref = reference()
    for case in SCENES:
        image, dest, jpeg = capture(ref, case)
        if case == "irregular":
            (OUT / "camera.jpg").write_bytes(jpeg)
        q = detect_page(image)
        print(case, np.linalg.norm(q * np.subtract(SIZE, 1) - dest, axis=1).round(2) if q else None)
