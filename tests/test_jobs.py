from dataclasses import replace
from threading import Event
from time import monotonic, sleep

import numpy as np
import pytest
from PIL import Image

from monkeyclean.core.settings import Mode, Settings
from monkeyclean.image_io.pixels import load_image
from monkeyclean.services import preview
from monkeyclean.services.processing import process
from monkeyclean.ui.jobs import Jobs


@pytest.fixture
def jobs(qapp):
    queue = Jobs()
    yield queue
    queue.shutdown()


def until(qapp, check):
    deadline = monotonic() + 10
    while not check() and monotonic() < deadline:
        qapp.processEvents()
        sleep(0.003)
    assert check()


def test_import_folder_exif_and_failures(qapp, jobs, tmp_path):
    folder = tmp_path / "图纸"
    folder.mkdir()
    path = folder / "旋转.jpg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (120, 340), "green").save(path, exif=exif)
    (folder / "坏.png").write_bytes(b"broken")
    (folder / "忽略.txt").write_text("unsupported")
    loaded, errors, done = [], [], []
    jobs.loaded.connect(lambda *row: loaded.append(row))
    jobs.failed.connect(errors.append)
    jobs.importDone.connect(lambda: done.append(True))
    jobs.add([tmp_path])
    jobs.add([folder / "忽略.txt"])
    until(qapp, lambda: done)
    assert len(loaded) == 1 and len(errors) == 2
    src, thumb, w, h = loaded[0]
    assert src == path and (w, h) == (340, 120)
    assert thumb.width() == 128 and thumb.height() < thumb.width()


def test_color_and_cached_snapshot(qapp, jobs, tmp_path, monkeypatch):
    path = tmp_path / "色.png"
    image = Image.new("RGBA", (120, 200), "white")
    image.putpixel((0, 0), (216, 6, 44, 172))
    image.save(path)
    calls = []
    prepare = preview.prepare

    def spy(*args):
        calls.append(1)
        return prepare(*args)

    monkeypatch.setattr(preview, "prepare", spy)
    events = []
    jobs.ready.connect(lambda *row: events.append(row))
    base = Settings(Mode.GLOBAL)
    for n, s in enumerate([base, replace(base, density=70), Settings()]):
        jobs.preview(n, path, s)
        until(qapp, lambda n=n: len(events) == n + 1)
    assert len(calls) == 2
    assert events[0][1].pixelColor(0, 0).getRgb() == (216, 6, 44, 172)
    expected = process(load_image(path), base)[0, 0]
    assert events[0][2].pixelColor(0, 0).getRgb() == tuple(expected[[2, 1, 0, 3]])


def test_inflight_and_debounced_results(qapp, jobs, tmp_path, monkeypatch):
    path = tmp_path / "preview.png"
    Image.new("RGB", (90, 88), "white").save(path)
    ready, errors, calls = [], [], []
    start, release = Event(), Event()
    method = preview.PreviewCache.render

    def slow(*args):
        calls.append(1)
        start.set()
        assert release.wait(4)
        return method(*args)

    monkeypatch.setattr(preview.PreviewCache, "render", slow)
    jobs.ready.connect(lambda token, *images: ready.append(token))
    jobs.previewFailed.connect(lambda token, msg: errors.append(token))
    jobs.preview(0, path, Settings())
    until(qapp, start.is_set)
    for i in range(1, 61):
        jobs.preview(i, path, Settings(mode=list(Mode)[i % 4], density=i))
    release.set()
    until(qapp, lambda: ready)
    assert ready == [60] and len(calls) == 2 and not errors
    jobs.preview(61, tmp_path / "missing.png", Settings())
    until(qapp, lambda: errors)
    assert errors == [61]


def test_clear_reimport_shutdown(qapp, jobs, tmp_path):
    path = tmp_path / "x.png"
    Image.new("RGB", (44, 21), "black").save(path)
    loaded, ready, done = [], [], []
    jobs.loaded.connect(lambda *row: loaded.append(row))
    jobs.importDone.connect(lambda: done.append(True))
    jobs.ready.connect(lambda *row: ready.append(row))
    jobs.add([path] * 100)
    jobs.preview(1, path, Settings())
    sleep(0.05)
    jobs.clear()
    jobs.add([path])
    until(qapp, lambda: done)
    assert len(loaded) == 1 and not ready
    jobs.add([path] * 100)
    sleep(0.05)
    jobs.shutdown()
    qapp.processEvents()
    assert len(loaded) == 1


def test_export_snapshot_and_preview_scale(qapp, jobs, tmp_path, monkeypatch):
    monkeypatch.setattr(preview, "MAX_PREVIEW_PIXELS", 5000)
    exif = Image.Exif()
    exif[274] = 8
    path = tmp_path / "full.png"
    raw = Image.new("RGBA", (310, 200), "white")
    raw.putpixel((50, 50), (80, 123, 19, 211))
    raw.save(path, exif=exif)
    params = Settings(Mode.GLOBAL, color=(11, 57, 105), keep_color=False)
    batch = [(path, params)]
    completed, rendered = [], []
    jobs.exportDone.connect(completed.append)
    jobs.ready.connect(lambda *row: rendered.append(row))
    jobs.export(batch, tmp_path)
    with pytest.raises(RuntimeError):
        jobs.export(batch, tmp_path)
    batch.clear()
    jobs.preview(1, path, Settings())
    until(qapp, lambda: completed and rendered)
    original = rendered[0][1]
    assert original.width() < original.height()
    assert original.width() * original.height() <= 5000
    output = load_image(completed[0].files[0])
    assert output.shape == (310, 200, 4)
    np.testing.assert_array_equal(output, process(load_image(path), params))


def test_active_shutdown_suppresses_stale_results(qapp, jobs, tmp_path, monkeypatch):
    path = tmp_path / "active.png"
    Image.new("RGB", (240, 160), "white").save(path)
    events = []
    entered = Event()
    original = preview.PreviewCache.render

    def render(*args):
        entered.set()
        sleep(0.10)
        return original(*args)

    monkeypatch.setattr(preview.PreviewCache, "render", render)
    jobs.ready.connect(lambda *args: events.append(args))
    jobs.preview(0, path, Settings())
    until(qapp, entered.is_set)
    jobs.shutdown()
    qapp.processEvents()
    assert not events


def test_explicit_zip_cancellation(qapp, jobs, tmp_path):
    path = tmp_path / "line.png"
    Image.new("RGB", (250, 250), "white").save(path)
    done = []
    jobs.exportDone.connect(done.append)
    jobs.progress.connect(lambda *_: jobs.cancel_export())
    jobs.export([(path, Settings())] * 100, tmp_path / "zip", True)
    until(qapp, lambda: done)
    assert done[0].cancelled and not done[0].files
    assert list((tmp_path / "zip").iterdir()) == []


def test_replaced_source_invalidates_preview_cache(tmp_path):
    path = tmp_path / "source.bmp"
    cache = preview.PreviewCache()
    Image.new("RGB", (330, 41), "red").save(path)
    first = cache.render(path, Settings())[0]
    Image.new("RGB", (287, 88), "blue").save(path)
    second = cache.render(path, Settings())[0]
    assert first.shape == (41, 330, 3) and second.shape == (88, 287, 3)
    assert tuple(second[0, 0]) == (255, 0, 0)
