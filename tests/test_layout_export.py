"""Verify document geometry and physical page metadata without GUI dependencies."""

from io import BytesIO
from zipfile import ZipFile

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from monkeyclean.core.layout import fit_page, output_size
from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.services.export import export_batch
from tools.size_check import DPIS, PAGES, expected_size


@pytest.mark.parametrize("name", PAGES)
def test_dimensions_both_orientations(name):
    w, h = PAGES["Custom"]
    for dpi in DPIS:
        for landscape in (False, True):
            s = PaperSettings(size=name, landscape=landscape, dpi=dpi, width_mm=w, height_mm=h)
            mm = PAGES[name][::-1] if landscape else PAGES[name]
            assert output_size((303, 412), s) == expected_size(mm, dpi)
    assert output_size((403, 600), PaperSettings(size="A4")) == (2480, 3508)


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_rotation_does_not_resample_or_mirror(angle):
    src = np.full((210, 370, 3), 212, np.uint8)
    src[15:25, 108:116] = (159, 48, 20)
    src[130, 40:320] = (28, 28, 28)
    src.flags.writeable = False
    settings = PaperSettings(rotation=angle)
    result = clean_paper(src, settings)
    assert output_size((370, 210), settings) == result.shape[1::-1]
    np.testing.assert_array_equal(result, np.rot90(clean_paper(src), -angle // 90))


@pytest.mark.parametrize("wide", [True, False])
def test_fit_with_tracers(wide):
    page = np.full((200, 400, 3), 219, np.uint8)
    page[:, :5] = (197, 26, 11)
    page[:, -5:] = (24, 21, 182)
    cv2.circle(page, (200, 100), 18, (0, 0, 0), -1)
    if not wide:
        page = np.ascontiguousarray(page.transpose(1, 0, 2))

    def fitted(fit):
        p = PaperSettings(size="Custom", width_mm=50.8, height_mm=50.8, dpi=100, fit=fit)
        out = fit_page(page, p)
        assert out.shape == (200, 200, 3)
        return out if wide else out.transpose(1, 0, 2)

    contain = fitted("contain")
    assert np.all(contain[:50] == 255) and np.all(contain[150:] == 255)
    np.testing.assert_array_equal(
        contain[50:150],
        cv2.resize(
            page if wide else page.transpose(1, 0, 2), (200, 100), interpolation=cv2.INTER_AREA
        ),
    )
    stretch = fitted("stretch")
    assert tuple(stretch[100, 0]) == (197, 26, 11)
    assert tuple(stretch[100, -1]) == (24, 21, 182)
    assert np.count_nonzero(stretch[:, 100, 0] < 110) > 1.8 * np.count_nonzero(
        stretch[100, 20:180, 0] < 110
    )
    cover = fitted("cover")
    np.testing.assert_array_equal(cover, (page if wide else page.transpose(1, 0, 2))[:, 100:300])


@pytest.mark.parametrize("jpeg", [False, True])
@pytest.mark.parametrize("zipped", [False, True])
def test_batch_density_and_dimensions(tmp_path, jpeg, zipped):
    source = tmp_path / "实验 报告.png"
    im = Image.new("RGB", (320, 190), "white")
    ImageDraw.Draw(im).rectangle((20, 70, 110, 75), fill=(15, 35, 172))
    im.save(source, dpi=(72, 72))
    old = source.read_bytes()
    settings = [
        PaperSettings(size="A4", dpi=150, fit="contain"),
        PaperSettings(size="Letter", dpi=237, landscape=True, fit="cover"),
        PaperSettings(size="Custom", dpi=200, width_mm=25.4, height_mm=76.2),
        PaperSettings(rotation=270, dpi=600),
    ]
    sizes = [(1240, 1754), (2607, 2015), (200, 600), (190, 320)]
    report = export_batch([(source, s) for s in settings], tmp_path, zipped, jpeg=jpeg)
    assert not report.errors and report.count == len(sizes)
    assert source.read_bytes() == old
    if zipped:
        with ZipFile(report.files[0]) as z:
            exports = [z.read(n) for n in z.namelist()]
    else:
        exports = [f.read_bytes() for f in report.files]
    for data, size, s in zip(exports, sizes, settings, strict=True):
        with Image.open(BytesIO(data)) as out:
            assert out.mode == "RGB" and out.size == size
            assert out.format == ("JPEG" if jpeg else "PNG")
            assert out.info["dpi"] == pytest.approx((s.dpi, s.dpi), abs=0.013)
            if s.fit == "contain":
                assert np.all(np.asarray(out)[:100] == 255)


@pytest.mark.parametrize(
    "params",
    [
        {"dpi": 35},
        {"dpi": 1201},
        {"dpi": True},
        {"rotation": 45},
        {"width_mm": float("nan")},
        {"height_mm": 0},
        {"size": "B5"},
        {"fit": "crop"},
        {"landscape": 0},
        {"corners": ((0, 0), (1, 1), (0, 1), (1, 0))},
    ],
)
def test_invalid_request(params):
    with pytest.raises(ValueError):
        PaperSettings(**params)


def test_oversized_export_never_writes_partial_page(tmp_path):
    path = tmp_path / "source.png"
    Image.new("RGB", (110, 130), "white").save(path)
    large = PaperSettings(size="A3", dpi=1200)
    batch = export_batch([(path, large), (path, PaperSettings())], tmp_path)
    assert len(batch.errors) == 1 and batch.count == 1
    assert len(list(tmp_path.iterdir())) == 2
