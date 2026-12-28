import os
from io import BytesIO
from threading import Event
from zipfile import ZipFile

import numpy as np
import pytest
from PIL import Image

from monkeyclean.core.settings import Mode, Settings
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services import export as writer
from monkeyclean.services.paths import native_path
from monkeyclean.services.processing import process


def pair(tmp_path):
    files = []
    for n in range(2):
        path = tmp_path / str(n) / "液压图 #1.png"
        path.parent.mkdir()
        source = Image.new("RGBA", (43, 27), "white")
        source.putpixel((10, 5), (13, 19, 121, 167))
        source.putpixel((11, 5), (0, 20, 100, 0))
        source.save(path)
        files.append((path, Settings(mode=Mode.GLOBAL, keep_color=not bool(n), color=(29, 33, 83))))
    return files


@pytest.mark.parametrize("zipped", [False, True])
def test_batch_collision_partial_failure_pixels(tmp_path, zipped):
    items = pair(tmp_path)
    target = tmp_path / "导出"
    target.mkdir()
    existing = target / ("MonkeyClean_transparent.zip" if zipped else "液压图 #1_transparent.png")
    existing.write_bytes(b"existing")
    originals = [p.read_bytes() for p, _ in items]
    updates = []
    batch = [items[0], (tmp_path / "已移动.jpg", Settings()), items[1]]
    report = writer.export_batch(
        batch, target, zipped, progress=lambda i, n: updates.append((i, n))
    )
    assert updates == [(1, 3), (2, 3), (3, 3)]
    assert report.count == 2 and not report.cancelled and len(report.errors) == 1
    assert "已移动" in report.errors[0]
    assert existing.read_bytes() == b"existing"
    assert [p.read_bytes() for p, _ in items] == originals
    assert not list(target.glob("*.part"))
    if zipped:
        assert report.files == [target / "MonkeyClean_transparent_2.zip"]
        with ZipFile(report.files[0]) as bundle:
            assert bundle.testzip() is None
            assert bundle.namelist() == ["液压图 #1_transparent.png", "液压图 #1_transparent_2.png"]
            results = [
                np.array(Image.open(BytesIO(bundle.read(name)))) for name in bundle.namelist()
            ]
    else:
        assert report.files == [target / f"液压图 #1_transparent_{n}.png" for n in (2, 3)]
        results = [np.array(Image.open(p)) for p in report.files]
    for output, (path, params) in zip(results, items, strict=True):
        np.testing.assert_array_equal(
            output, np.asarray(to_pillow(process(load_image(path), params)))
        )
        assert output[5, 10, 3] == 167 and output[5, 11, 3] == 0


def test_destination_is_source_directory(tmp_path):
    path = tmp_path / "图.png"
    destination = tmp_path / "图_transparent.png"
    for p in [path, destination]:
        Image.new("RGB", (8, 8), "red").save(p)
    originals = [p.read_bytes() for p in [path, destination]]
    report = writer.export_batch([(path, Settings()), (destination, Settings())], tmp_path)
    assert report.count == 2 and not report.errors
    assert [p.read_bytes() for p in [path, destination]] == originals
    assert report.files[0].name == "图_transparent_2.png"


@pytest.mark.parametrize("zipped", [False, True])
def test_abort_cleanup(tmp_path, zipped):
    items = pair(tmp_path)
    target = tmp_path / "export"
    stop = Event()
    report = writer.export_batch(items, target, zipped, cancel=stop, progress=lambda *_: stop.set())
    assert report.cancelled and not report.errors
    assert report.count == (0 if zipped else 1)
    assert list(target.iterdir()) == report.files


def test_archive_failure_never_publishes_partial_zip(tmp_path, monkeypatch):
    items = pair(tmp_path)

    def simulate_full_disk(*_):
        raise OSError("disk full")

    monkeypatch.setattr(ZipFile, "write", simulate_full_disk)
    target = tmp_path / "output"
    report = writer.export_batch(items, target, True)
    assert report.errors and report.count == 0 and not list(target.iterdir())


def test_permission_denied_is_reported(tmp_path, monkeypatch):
    items = pair(tmp_path)

    def deny(*args, **kwargs):
        raise PermissionError("no access")

    monkeypatch.setattr(writer, "mkstemp", deny)
    report = writer.export_batch(items, tmp_path)
    assert report.count == 0 and "no access" in report.errors[0]


def test_invalid_destination_and_long_name(tmp_path):
    src = tmp_path / ("长" * (225 if os.name == "nt" else 80) + ".png")
    Image.new("RGB", (27, 17), "white").save(native_path(src))
    report = writer.export_batch([(src, Settings())], src)
    assert report.errors and not report.files
    report = writer.export_batch([(src, Settings())], tmp_path)
    assert report.count == 1 and not report.errors
    assert report.files[0].name.endswith("_transparent.png")
