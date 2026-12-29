"""Exercise the boundary between cached UI previews and original-resolution exports."""

from io import BytesIO
from threading import Event
from zipfile import ZipFile

import numpy as np
import pytest
from PIL import Image, ImageDraw, JpegImagePlugin

from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.core.settings import Settings
from monkeyclean.image_io.pixels import load_image
from monkeyclean.services import preview
from monkeyclean.services.export import export_batch
from monkeyclean.services.processing import process
from monkeyclean.ui.jobs import Jobs
from tests.test_jobs import until


def sheet(tmp_path):
    source = tmp_path / "底版 #1.png"
    photo = Image.new("RGB", (520, 360), (174, 175, 168))
    draw = ImageDraw.Draw(photo)
    draw.line((20, 84, 465, 84), fill=(29, 39, 84), width=3)
    draw.ellipse((25, 30, 46, 51), fill=(145, 20, 40))
    exif = Image.Exif()
    exif[274] = 6
    photo.save(source, exif=exif)
    return source


@pytest.mark.parametrize("zipped", [False, True])
@pytest.mark.parametrize("jpeg", [False, True])
def test_oriented_batch_and_partial_failure(tmp_path, zipped, jpeg, monkeypatch):
    source = sheet(tmp_path)
    suffix = ".jpg" if jpeg else ".png"
    stem = source.stem + "_cleaned"
    collision = tmp_path / (stem + suffix)
    collision.write_bytes(b"keep")
    raw = source.read_bytes()
    params = PaperSettings()
    items = [(source, params), (source.with_suffix(".bmp"), params), (source, params)]
    monkeypatch.setattr(preview, "MAX_PREVIEW_PIXELS", 2500)
    thumb = preview.PreviewCache().render(source, params)[1]
    assert thumb.shape[0] > thumb.shape[1] and thumb.size <= 7500
    progress = []
    report = export_batch(
        items, tmp_path, zipped, jpeg=jpeg, progress=lambda n, total: progress.append((n, total))
    )
    assert report.count == 2 and len(report.errors) == 1 and ".bmp" in report.errors[0]
    assert progress == [(1, 3), (2, 3), (3, 3)]
    assert source.read_bytes() == raw and collision.read_bytes() == b"keep"
    if zipped:
        with ZipFile(report.files[0]) as archive:
            assert archive.namelist() == [stem + suffix, stem + "_2" + suffix]
            payloads = [archive.read(n) for n in archive.namelist()]
    else:
        assert [p.name for p in report.files] == [stem + "_2" + suffix, stem + "_3" + suffix]
        payloads = [p.read_bytes() for p in report.files]
    assert payloads[0] == payloads[1]
    expected = clean_paper(load_image(source))
    with Image.open(BytesIO(payloads[0])) as result:
        assert result.size == (360, 520) and result.mode == "RGB"
        assert result.getpixel((110, 210)) == (255, 255, 255)
        if jpeg:
            assert result.format == "JPEG" and JpegImagePlugin.get_sampling(result) == 0
            assert np.abs(np.asarray(result, dtype=float) - expected[:, :, ::-1]).mean() < 1
        else:
            assert result.format == "PNG"
            np.testing.assert_array_equal(result, expected[:, :, ::-1])


@pytest.mark.parametrize("zipped", [True, False])
def test_paper_cancel(tmp_path, zipped):
    source = sheet(tmp_path)
    stop = Event()
    report = export_batch(
        [(source, PaperSettings())] * 10,
        tmp_path / "out",
        zipped,
        jpeg=True,
        cancel=stop,
        progress=lambda *_: stop.set(),
    )
    assert report.cancelled and report.count == (0 if zipped else 1)
    assert list((tmp_path / "out").iterdir()) == report.files


def test_no_implicit_loss_of_alpha(tmp_path):
    source = sheet(tmp_path)
    with pytest.raises(ValueError, match="PNG"):
        export_batch([(source, Settings())], tmp_path, jpeg=True)
    with pytest.raises(ValueError, match="工作模式"):
        export_batch([(source, Settings()), (source, PaperSettings())], tmp_path)


def test_one_snapshot_at_a_time(tmp_path, monkeypatch):
    path = sheet(tmp_path)
    cache = preview.PreviewCache()
    calls = []
    original = preview.prepare_paper

    def spy(img):
        calls.append(img.shape)
        return original(img)

    monkeypatch.setattr(preview, "prepare_paper", spy)
    source, normal = cache.render(path, PaperSettings())
    same, mono = cache.render(path, PaperSettings(keep_color=False))
    assert same is source and not source.flags.writeable and len(calls) == 1
    assert not np.array_equal(normal, mono)
    np.testing.assert_array_equal(mono[:, :, 0], mono[:, :, 2])
    np.testing.assert_array_equal(cache.render(path, Settings())[1], process(source))
    np.testing.assert_array_equal(cache.render(path, PaperSettings())[1], normal)
    assert len(calls) == 2


def test_inflight_mode_change_keeps_only_latest(tmp_path, qapp, monkeypatch):
    path = sheet(tmp_path)
    jobs = Jobs()
    started = Event()
    release = Event()
    seen = []
    jobs.ready.connect(lambda token, _, output: seen.append((token, output.hasAlphaChannel())))
    render = preview.PreviewCache.render

    def blocked(*args):
        started.set()
        assert release.wait(4)
        return render(*args)

    monkeypatch.setattr(preview.PreviewCache, "render", blocked)
    try:
        jobs.preview(0, path, Settings())
        until(qapp, started.is_set)
        for i in range(1, 102):
            jobs.preview(i, path, PaperSettings(strength=i % 101) if i % 2 else Settings())
        release.set()
        until(qapp, lambda: seen)
        assert seen == [(101, False)]
    finally:
        release.set()
        jobs.shutdown()
