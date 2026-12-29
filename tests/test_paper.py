"""Pixel invariants for the opaque document workflow."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace

import cv2
import numpy as np
import pytest

from monkeyclean.core.paper import PaperSettings, clean_paper, prepare_paper


@pytest.mark.parametrize("shape", [(1, 1), (1, 4, 3), (4, 2, 1), (300, 400, 4)])
def test_uniform_gray(shape):
    image = np.full(shape, 162, np.uint8)
    image.flags.writeable = False
    output = clean_paper(image)
    assert output.shape == (*shape[:2], 3) and output.dtype == np.uint8
    assert (output == 255).all()
    assert not np.shares_memory(image, output)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        np.zeros((4, 8), np.float32),
        np.empty((0, 3), np.uint8),
        np.ones((2, 3, 2), np.uint8),
        np.empty((2, 1, 1, 1), np.uint8),
    ],
)
def test_bad_input(bad):
    with pytest.raises(ValueError):
        clean_paper(bad)


@pytest.mark.parametrize(
    "name,value",
    [
        ("density", 49),
        ("density", 151),
        ("strength", -1),
        ("strength", 101),
        ("protect", True),
        ("protect", 101),
        ("keep_color", 1),
    ],
)
def test_invalid_parameters(name, value):
    with pytest.raises(ValueError):
        PaperSettings(**{name: value})


def test_unpremultiplied_alpha_over_white():
    source = np.zeros((240, 240, 4), np.uint8)
    source[119, 30:210, 3] = 128
    source[124, 30:210, 3] = 255
    source[180, 30:210, 2] = 255
    result = clean_paper(source)
    assert result[119, 100].tolist() == [127] * 3
    assert result[124, 100].tolist() == [0] * 3
    assert result[180, 100].tolist() == [255] * 3


def test_soft_cast_noise_shadow_and_rules():
    x, y = np.meshgrid(np.linspace(0, 1, 800), np.linspace(0, 1, 600))
    light = 0.88 - 0.12 * x - 0.46 * np.exp(-((x - 0.4) ** 2 / 0.04 + (y - 0.48) ** 2 / 0.10))
    ref = np.full((600, 800, 3), 255, np.uint8)
    ref[134, 72:730] = 224
    ref[256:420, 451] = (180, 65, 30)
    ref[400, 10:340] = 17
    rng = np.random.default_rng(17)
    source = (ref * light[..., None] * (0.85, 0.95, 1) + rng.normal(0, 1, ref.shape)).astype(
        np.uint8
    )
    ok, data = cv2.imencode(".jpg", source, [cv2.IMWRITE_JPEG_QUALITY, 89])
    assert ok
    out = clean_paper(cv2.imdecode(data, cv2.IMREAD_COLOR))
    assert np.all(out[(ref == 255).all(axis=2)] == 255, axis=1).mean() > 0.98
    assert (out[134, 80:720].mean(axis=1) < 248).mean() > 0.98
    assert out[400, 20:330].max() < 70
    assert out[260:415, 451].mean() < 182


@pytest.mark.parametrize("color", [(28, 28, 28), (91, 91, 91), (172, 51, 23), (37, 41, 197)])
@pytest.mark.parametrize("side", [90, 240])
def test_printed_solids_do_not_develop_white_holes(color, side):
    source = np.full((600, 660, 3), 220, np.uint8)
    region = np.s_[118 : 118 + side, 150 : 150 + side]
    source[region] = color
    result = clean_paper(source)
    assert np.max(np.abs(result[region].astype(int) - np.array(color) * 255 / 220)) < 7


def test_render_parameters_are_independent_and_reproducible():
    a = np.full((360, 400, 3), 255, np.uint8)
    a[120, 20:380] = 242
    a[250, 20:380] = (145, 36, 28)
    a[55, 70] = 239
    default = PaperSettings()
    assert default == PaperSettings(60, 100, 65, True)
    with pytest.raises(FrozenInstanceError):
        default.protect = 35
    snapshot = prepare_paper(a)
    a[:] = 0
    base = snapshot.render()
    assert base[120, 150, 0] < 250 and base[250, 160, 0] > base[250, 160, 1]
    gray = snapshot.render(replace(default, keep_color=False))
    assert (gray[:, :, 0] == gray[:, :, 1]).all() and (gray[:, :, 0] == gray[:, :, 2]).all()
    assert snapshot.render(replace(default, protect=0))[120, 150, 0] > base[120, 150, 0]
    assert snapshot.render(replace(default, strength=100))[55, 70, 0] > base[55, 70, 0]
    assert snapshot.render(replace(default, density=70))[250, 160, 0] > base[250, 160, 0]
    with ThreadPoolExecutor(3) as pool:
        results = list(
            pool.map(snapshot.render, [default, replace(default, density=125).reset(), default])
        )
    results[0][:] = 7
    for result in results[1:]:
        np.testing.assert_array_equal(result, base)
