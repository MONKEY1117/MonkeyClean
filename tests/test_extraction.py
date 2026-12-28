from dataclasses import replace

import cv2
import numpy as np
import pytest

from monkeyclean.core.baseline import remove_background
from monkeyclean.core.settings import SLIDERS, Mode, Settings
from monkeyclean.services.processing import process
from tools.fixtures import chart, metrics


@pytest.mark.parametrize("size", [1, 7, 888, 889, 1080])
def test_exact_reference(size):
    rng = np.random.default_rng(42)
    img = rng.integers(0, 256, (size, size + 1, 3), dtype=np.uint8)
    original = img.copy()
    reference = remove_background(img)
    np.testing.assert_array_equal(process(img), reference)
    np.testing.assert_array_equal(reference[:, :, :3], original)
    np.testing.assert_array_equal(img, original)


@pytest.mark.parametrize("mode", Mode)
@pytest.mark.parametrize("size", [(1, 1), (1, 4), (4, 1), (3, 2)])
def test_tiny(mode, size):
    for value in [0, 128, 255]:
        img = np.full(size, value, np.uint8)
        result = process(img, Settings(mode))
        assert result.dtype == np.uint8 and result.shape == (*size, 4)
        assert result[0, 0, 3] == (255 if mode == Mode.GLOBAL and value == 0 else 0) or (
            mode == Mode.GLOBAL and value == 128 and 0 < result[0, 0, 3] < 255
        )


@pytest.mark.parametrize("mode", Mode)
def test_white_black_color_and_thin_dashes(mode):
    img = np.full((70, 160, 3), 255, np.uint8)
    cv2.arrowedLine(img, (5, 10), (130, 10), (0, 0, 0), 1, tipLength=0.08)
    for x in range(6, 140, 12):
        img[30, x : x + 6] = (180, 30, 15)
    out = process(img, Settings(mode))
    np.testing.assert_array_equal(out[:, :, :3], img)
    assert np.all(out[10, 6:129, 3] > 200)
    assert np.all(out[30, 6:140:12, 3] > 150)
    assert not out[30, 12:140:12, 3].any()
    assert not out[50:, :, 3].any()


def test_global_ramp():
    img = np.arange(256, dtype=np.uint8)[None, :]
    a = process(img, Settings(Mode.GLOBAL))[:, :, 3]
    assert np.unique(a).size > 150
    assert np.all(np.diff(a.astype(int)) <= 0)
    assert a[0, 0] == 255 and not a[0, 241:].any()


def test_shadow_reduces_halo_and_retains_strokes():
    img, mask = chart("shadow")
    base = process(img)[:, :, 3]
    corrected = process(img, Settings(Mode.SHADOW))[:, :, 3]
    assert base[mask == 0].max() > 50
    assert not corrected[mask == 0].any()
    assert corrected[mask >= 200].min() > 150
    assert metrics(corrected, mask)["coverage_mae"] < metrics(base, mask)["coverage_mae"]
    np.testing.assert_array_equal(
        process(img, Settings(Mode.SHADOW, shadow_percent=0))[:, :, 3], base
    )


def test_shadow_filled_arrow():
    img = np.full((600, 600), 220, np.uint8)
    cv2.fillConvexPoly(img, np.array([[290, 310], [310, 310], [300, 290]]), 20)
    assert process(img, Settings(Mode.SHADOW))[304, 300, 3] > 200


def test_faint_recovers_low_contrast_with_noise():
    img, mask = chart("faint")
    base = metrics(process(img)[:, :, 3], mask)
    faint = metrics(process(img, Settings(Mode.FAINT))[:, :, 3], mask)
    assert faint["stroke_mean"] > 10 * base["stroke_mean"]
    assert faint["paper_mean"] < 0.01
    assert faint["stroke_nonzero_pct"] > 99
    assert faint["coverage_mae"] < base["coverage_mae"]


@pytest.mark.parametrize("name", SLIDERS)
def test_slider_bounds_and_effect(name):
    spec = SLIDERS[name]
    for invalid in (spec.low - 1, spec.high + 1, False, 1.2, float("nan"), "50"):
        with pytest.raises(ValueError):
            Settings(**{name: invalid})
    image, _ = chart("shadow", 360, 240)
    for mode in Mode:
        settings = Settings(mode)
        assert (name in settings.active_fields()) == (mode in spec.modes)
        low = process(image, replace(settings, **{name: spec.low}))
        high = process(image, replace(settings, **{name: spec.high}))
        assert np.array_equal(low, high) == (mode not in spec.modes)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "global"},
        {"mode": 1},
        {"color": (-1, 0, 0)},
        {"color": (256, 0, 0)},
        {"color": (0, 0)},
        {"color": [1, 2, 3]},
        {"color": (0, True, 3)},
        {"keep_color": 1},
    ],
)
def test_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        np.zeros(4, np.uint8),
        np.ones((4, 4)),
        np.zeros((2, 0), np.uint8),
        np.zeros((5, 5, 2), np.uint8),
    ],
)
def test_invalid_images(bad):
    with pytest.raises(ValueError):
        process(bad)


def test_phone_resolution_exact_and_immutable():
    image = np.full((3000, 4000, 3), 194, np.uint8)
    image[:, 2000] = (32, 14, 40)
    image.setflags(write=False)
    output = process(image)
    assert output.shape == (3000, 4000, 4)
    assert np.all(output[:, 2000, 3] > 200)
    np.testing.assert_array_equal(output, remove_background(image))
