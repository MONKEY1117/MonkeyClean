from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from monkeyclean.core.baseline import remove_background
from monkeyclean.core.postprocess import apply_ink
from monkeyclean.core.settings import BLACK, DARK_GRAY, Mode, Settings
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.processing import prepare, process
from tools.fixtures import chart


@pytest.mark.parametrize("mode", Mode)
def test_alpha_and_hidden_color(mode):
    img = np.full((51, 70, 4), 255, np.uint8)
    img[20:23, 10:60, :3] = 0
    img[:, 33:35, 3] = 0
    img[:, 35:40, 3] = 91
    other = img.copy()
    other[:, 33:35, :3] = 17
    s = Settings(mode, density=200, thickness=2, softness=20)
    result = process(img, s)
    np.testing.assert_array_equal(result, process(other, s))
    assert np.all(result[:, :, 3] <= img[:, :, 3])
    assert result[21, 38, 3] == 91
    other[:, :, 3] = 0
    assert not process(other, s)[:, :, 3].any()


@pytest.mark.parametrize("mode", Mode)
def test_snapshot_and_repeat(mode):
    source, _ = chart("shadow", 360, 240)
    original = source.copy()
    settings = Settings(mode)
    cache = prepare(source, settings)
    options = [
        settings,
        replace(settings, density=70),
        replace(settings, filter_level=90),
        settings,
    ]
    expected = [process(source, s) for s in options]
    np.testing.assert_array_equal(source, original)
    source[:] = 0
    with ThreadPoolExecutor(3) as pool:
        actual = list(pool.map(cache.render, options))
    for a, b in zip(actual, expected, strict=True):
        np.testing.assert_array_equal(a, b)
    actual[0][:] = 0
    np.testing.assert_array_equal(cache.render(settings), expected[0])
    with pytest.raises(ValueError):
        cache.render(Settings(Mode.FAINT if mode != Mode.FAINT else Mode.GLOBAL))
    if mode != Mode.GLOBAL:
        with pytest.raises(ValueError):
            cache.render(replace(settings, radius_percent=150))


def test_identity_and_ink_color():
    img = np.random.default_rng(8).integers(0, 256, (64, 64, 4), dtype=np.uint8)
    original = img.copy()
    result = apply_ink(img[:, :, :3], img[:, :, 3], Settings())
    assert not np.shares_memory(img, result)
    np.testing.assert_array_equal(result, img)
    for rgb in (BLACK, DARK_GRAY, (231, 9, 40)):
        params = Settings(keep_color=False, color=rgb)
        changed = apply_ink(img[:, :, :3], img[:, :, 3], params)
        assert np.all(changed[:, :, :3] == rgb[::-1])
        np.testing.assert_array_equal(changed[:, :, 3], img[:, :, 3])
        assert "color" in params.active_fields() and "color" not in params.reset().active_fields()
        assert params.reset() == Settings()
    np.testing.assert_array_equal(img, original)


def test_thickness_and_softening_do_not_bleed_paper():
    img = np.full((23, 23, 3), 255, np.uint8)
    img[10:13, 10:13] = (15, 45, 80)
    a = np.zeros((23, 23), np.uint8)
    a[10:13, 10:13] = 255
    for size in (-1, 0, 1, 3):
        out = apply_ink(img, a, Settings(thickness=size))
        assert np.count_nonzero(out[11, :, 3]) == 3 + 2 * size
        assert np.all(out[out[:, :, 3] > 0, :3] == (15, 45, 80))
    soft = apply_ink(img, a, Settings(softness=70))
    assert 0 < soft[9, 11, 3] < 255
    assert np.all(soft[soft[:, :, 3] > 0, :3] == (15, 45, 80))


def test_chinese_path_exif_and_channels(tmp_path):
    p = tmp_path / "液压 试验#①.png"
    rgb = Image.new("RGB", (3, 2), (227, 9, 52))
    rgb.putpixel((0, 0), (9, 10, 11))
    exif = Image.Exif()
    exif[274] = 6
    rgb.save(p, exif=exif)
    pixels = load_image(p)
    assert pixels.shape == (3, 2, 3)
    assert pixels[0, 1].tolist() == [11, 10, 9]
    assert pixels[1, 1].tolist() == [52, 9, 227]
    assert process(pixels).shape == (3, 2, 4)
    rgba = Image.new("RGBA", (5, 5), (8, 18, 28, 38))
    rgba.save(p)
    assert load_image(p)[0, 0].tolist() == [28, 18, 8, 38]
    assert to_pillow(load_image(p)).getpixel((0, 0)) == (8, 18, 28, 38)
    Image.new("L", (2, 2), 42).save(p)
    assert load_image(p)[0, 0].tolist() == [42] * 3


SAMPLES = Path(__file__).resolve().parents[1] / "samples"


@pytest.mark.parametrize("path", sorted((SAMPLES / "input").glob("*.jp*g")))
def test_local_regression(path):
    bgr = load_image(path)
    actual = process(bgr)
    np.testing.assert_array_equal(actual, remove_background(bgr))
    from tools.p1 import find_reference

    reference = find_reference(path, SAMPLES / "expected")
    if reference is not None:
        np.testing.assert_array_equal(actual, load_image(reference))
