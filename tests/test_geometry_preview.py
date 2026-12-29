from dataclasses import replace

import numpy as np
from PIL import Image, ImageDraw

from monkeyclean.core.layout import output_size
from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.core.settings import Settings
from monkeyclean.image_io.pixels import load_image
from monkeyclean.services import preview


def test_detect_once_per_revision_on_exif_oriented_full_frame(tmp_path, monkeypatch):
    path = tmp_path / "test.jpg"
    im = Image.new("RGB", (680, 500), "#324356")
    pen = ImageDraw.Draw(im)
    pen.rectangle((100, 60, 580, 447), fill="#ece9e1")
    pen.line((140, 100, 140, 406), fill="black", width=4)
    exif = Image.Exif()
    exif[274] = 6
    im.save(path, exif=exif)
    calls = []
    detect = preview.detect_page

    def spy(frame):
        calls.append(frame.shape)
        return detect(frame)

    monkeypatch.setattr(preview, "detect_page", spy)
    monkeypatch.setattr(preview, "MAX_PREVIEW_PIXELS", 130000)
    cache = preview.PreviewCache()
    auto = PaperSettings(auto=True)
    original, first = cache.render(path, auto)
    points = cache.quad
    assert points and calls == [(680, 500, 3)]
    assert not original.flags.writeable and original.shape[0] > original.shape[1]
    expected = clean_paper(load_image(path), auto)
    assert output_size((500, 680), auto, points) == expected.shape[1::-1]
    assert abs(first.shape[0] / first.shape[1] - expected.shape[0] / expected.shape[1]) < 0.02
    for option in ("stretch", "contain", "cover"):
        _, result = cache.render(path, replace(auto, size="A4", fit=option, dpi=600))
        assert result.size <= 130000 * 3 and result.shape[0] > result.shape[1]
    cache.render(path, Settings())
    assert cache.quad is None
    np.testing.assert_array_equal(cache.render(path, auto)[1], first)
    assert len(calls) == 1
    Image.new("RGB", (602, 432), "white").save(path)
    cache.render(path, auto)
    assert len(calls) == 2 and cache.quad is None


def test_manual_params_frozen_and_live_drag_size():
    points = [[0, 0], [1, 0], [1, 1], [0, 1]]
    settings = PaperSettings(corners=points)
    points[0][0] = 0.5
    assert settings.corners[0] == (0, 0)
    assert output_size((501, 801), settings) == (501, 801)
    moved = ((0, 0), (0.5, 0), (0.5, 1), (0, 1))
    assert output_size((501, 801), settings, moved) == (251, 801)
