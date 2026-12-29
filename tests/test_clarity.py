"""Regression checks for opt-in paper text clarity."""

import cv2
import numpy as np
import pytest
from PIL import Image

from monkeyclean.core.clarity import enhance_text
from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.image_io.pixels import load_image
from monkeyclean.services.export import export_batch


@pytest.mark.parametrize(
    "bad",
    [
        dict(blackness=-1),
        dict(denoise=101),
        dict(sharpness=True),
        dict(enhance=1),
        dict(fine_lines=0),
        dict(monochrome=None),
    ],
)
def test_invalid(bad):
    with pytest.raises(ValueError):
        PaperSettings(**bad)


def test_strokes():
    page = np.full((500, 320, 3), 255, np.uint8)
    cv2.putText(page, "AB 012", (12, 73), 0, 1.2, (96, 96, 96), 2)
    page = cv2.GaussianBlur(page, (5, 5), 1)
    page[230, 10:300] = 211
    page[100:120, 88:110] = (16, 40, 220)
    original = page.copy()
    assert enhance_text(page, PaperSettings()) is page
    enhanced = enhance_text(page, PaperSettings(enhance=True))
    assert np.array_equal(page, original)
    assert np.array_equal(enhanced[100:120, 88:110], page[100:120, 88:110])
    assert np.all(enhanced[230, 10:300] <= 211)
    assert np.all(enhanced[page.min(axis=2) == 255] == 255)
    assert enhanced[:90].mean() < page[:90].mean()
    assert (
        cv2.Laplacian(enhanced[:90], cv2.CV_32F).var() > cv2.Laplacian(page[:90], cv2.CV_32F).var()
    )
    bw = enhance_text(page, PaperSettings(enhance=True, monochrome=True))
    assert not np.ptp(bw, axis=2).any()


def test_no_strip_seam():
    row = np.random.default_rng(3).integers(120, 256, (96, 152, 3), dtype=np.uint8)
    enhanced = enhance_text(np.tile(row, (9, 1, 1)), PaperSettings(enhance=True))
    assert np.array_equal(enhanced[160:240], enhanced[352:432])


def test_batch(tmp_path):
    items = []
    for i in range(2):
        path = tmp_path / f"{i}.png"
        image = np.full((220, 300, 3), 255, np.uint8)
        cv2.putText(image, "Report", (8, 86), 0, 1.3, (135, 135, 135), 2)
        Image.fromarray(image).save(path)
        items.append((path, PaperSettings(enhance=bool(i))))
    result = export_batch(items, tmp_path)
    assert not result.errors and result.count == 2
    assert load_image(result.files[1]).mean() < load_image(result.files[0]).mean()
    for (path, settings), out in zip(items, result.files, strict=True):
        assert np.array_equal(load_image(out), clean_paper(load_image(path), settings))
