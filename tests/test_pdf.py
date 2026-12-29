"""Lossless image PDF geometry, order and all-or-nothing publication."""

import re
import zlib
from threading import Event

import pytest
from PIL import Image

from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Settings
from monkeyclean.image_io.pdf import page_points
from monkeyclean.services.export import export_batch


@pytest.mark.parametrize(
    ("s", "expected"),
    [
        (Settings(), (72, 144)),
        (PaperSettings(dpi=150), (144, 288)),
        (PaperSettings(size="A4"), (210 * 72 / 25.4, 297 * 72 / 25.4)),
        (PaperSettings(size="Letter", landscape=True), (792, 612)),
        (PaperSettings(size="Custom", width_mm=254, height_mm=127), (360, 720)),
    ],
)
def test_page_size(s, expected):
    assert page_points(300, 600, s) == pytest.approx(expected)


@pytest.fixture()
def inputs(tmp_path):
    items = []
    for i in range(2):
        path = tmp_path / f"中文 {i}.png"
        image = Image.new("RGB", (100 + i, 150), "white")
        image.paste("black", (10, 10, 12, 80))
        image.save(path)
        items.append((path, PaperSettings(enhance=True)))
    return items


def test_pages(inputs, tmp_path):
    seen = []
    result = export_batch(inputs, tmp_path, pdf=True, progress=lambda i, n: seen.append((i, n)))
    assert result.count == 2 and not result.errors and seen == [(1, 2), (2, 2)]
    data = result.files[0].read_bytes()
    assert data.count(b"/Type /Page ") == 2 and data.endswith(b"%%EOF\n")
    assert data.index(b"/Width 100 ") < data.index(b"/Width 101 ")
    assert b"/SMask" not in data
    offset = int(data.split(b"startxref\n")[-1].splitlines()[0])
    lines = data[offset:].splitlines()
    assert lines[0] == b"xref"
    for i in range(1, int(lines[1].split()[1])):
        assert data[int(lines[i + 2][:10]) :].startswith(f"{i} 0 obj\n".encode())
    second = export_batch(inputs, tmp_path, pdf=True)
    assert second.files[0] != result.files[0] and result.files[0].read_bytes() == data


def test_alpha(inputs, tmp_path):
    out = export_batch([(inputs[0][0], Settings())], tmp_path, pdf=True)
    data = out.files[0].read_bytes()
    assert b"/SMask" in data
    mask, rgb = [
        zlib.decompress(s)
        for s in re.findall(rb"/FlateDecode [^\n]+\nstream\n(.*?)\nendstream", data, re.S)
    ]
    assert len(mask) == 15000 and mask[0] == 0 and mask[2010] > 200
    assert rgb[:3] == bytes(3)


@pytest.mark.parametrize("cancel", [True, False])
def test_no_incomplete_pdf(inputs, tmp_path, cancel):
    stop = Event()
    if not cancel:
        inputs[1][0].unlink()
    out = export_batch(
        inputs, tmp_path, pdf=True, cancel=stop, progress=lambda *_: stop.set() if cancel else None
    )
    assert out.cancelled == cancel and bool(out.errors) != cancel
    assert not out.files and not out.count and not list(tmp_path.glob("*.pdf"))
    assert not list(tmp_path.glob("*.part"))
