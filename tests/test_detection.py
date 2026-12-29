"""Detection must preserve a full frame whenever the page is ambiguous."""

from itertools import permutations

import cv2
import numpy as np
import pytest

from monkeyclean.core.detection import detect_page, order_corners
from monkeyclean.core.layout import valid_quad
from monkeyclean.core.paper import PaperSettings, clean_paper
from tools.perspective_sample import SCENES

CORNERS = ((21, 38), (429, 15), (483, 641), (106, 577))


def test_order_independent_of_start_point_or_winding():
    for permutation in permutations(CORNERS):
        assert order_corners(permutation) == CORNERS


@pytest.mark.parametrize(
    "bad",
    [
        (),
        ((0, 0),) * 4,
        ((1, 0), (0, 1), (0, 0), (0.2, 0.2)),
        ((0, 0), (2, 0), (1, 1), (0, np.nan)),
    ],
)
def test_degenerate_quad_rejected(bad):
    with pytest.raises(ValueError):
        order_corners(bad)


def synthetic(case):
    expected = np.rint(np.array(SCENES[case]) * 0.3).astype(np.int32)
    canvas = np.full((600, 510), 250 if case == "white" else 49, dtype=np.uint8)
    cv2.fillConvexPoly(canvas, expected, 205)
    if case == "shadow":
        y, x = np.mgrid[:600, :510]
        factor = 1 - 0.51 * np.exp(-((x - 270) ** 2 + (y - 280) ** 2) / 16000)
        canvas = (canvas * factor).astype(np.uint8)
    if case == "complex":
        for k in range(8):
            cv2.line(canvas, (0, 30 + k * 49), (37, 47 + k * 49), 152, 3)
            cv2.line(canvas, (493, 30 + k * 49), (509, 47 + k * 49), 119, 2)
    cv2.rectangle(canvas, (160, 270), (321, 465), 31, 1)
    for y in range(280, 450, 20):
        cv2.line(canvas, (160, y), (321, y), 41, 1)
    return canvas, expected


@pytest.mark.parametrize("case", [x for x in SCENES if x not in ("partial", "ambiguous")])
def test_oriented_corners_without_font_dependency(case):
    image, expected = synthetic(case)
    image.setflags(write=False)
    quad = detect_page(image)
    assert valid_quad(quad)
    assert np.linalg.norm(np.asarray(quad) * (509, 599) - expected, axis=1).max() < 3.5


def test_opaque_channels_and_large_source():
    image, expected = synthetic("irregular")
    bigger = cv2.resize(image, None, fx=3, fy=3)
    a = detect_page(bigger[:, :, None])
    assert valid_quad(a)
    np.testing.assert_allclose(np.array(a) * (1529, 1799), expected * 3 + 1, atol=4)
    assert detect_page(cv2.cvtColor(bigger, cv2.COLOR_GRAY2BGRA)) == a


@pytest.mark.parametrize(
    "case", ["partial", "blank", "border", "table", "translucent", "small", "inset"]
)
def test_low_confidence_does_not_crop(case):
    image = np.full((400, 460), 239, np.uint8)
    if case == "partial":
        image = synthetic("partial")[0]
    if case == "table":
        cv2.rectangle(image, (57, 53), (421, 356), 23, 2)
        for x in range(94, 405, 38):
            cv2.line(image, (x, 53), (x, 356), 23, 1)
    if case == "inset":
        cv2.rectangle(image, (57, 53), (421, 356), 193, -1)
        cv2.putText(image, "PAGE", (55, 25), 0, 0.8, 7, 2)
    if case == "border":
        cv2.rectangle(image, (0, 0), (417, 370), 175, -1)
    if case == "translucent":
        image = cv2.cvtColor(synthetic("front")[0], cv2.COLOR_GRAY2BGRA)
        image[:30, :, 3] = 0
    if case == "small":
        image = image[:40, :40]
    assert detect_page(image) is None
    np.testing.assert_array_equal(clean_paper(image, PaperSettings(auto=True)), clean_paper(image))
