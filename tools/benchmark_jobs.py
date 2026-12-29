"""Synthetic local workload for the real Jobs adapter. Run python -m tools.benchmark_jobs."""

import argparse
import ctypes
import json
import os
import platform
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from zipfile import ZipFile

import cv2
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.core.settings import Settings
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.processing import process
from monkeyclean.ui.jobs import Jobs
from tools.fixtures import chart


def _memory_mib() -> dict:
    if os.name != "nt":
        return {}

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_uint32),
            ("faults", ctypes.c_uint32),
            ("peak", ctypes.c_size_t),
            ("working", ctypes.c_size_t),
            ("other", ctypes.c_size_t * 6),
        ]

    counters = Counters()
    size = ctypes.sizeof(counters)
    counters.cb = size
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(counters), size
    ):
        raise ctypes.WinError()
    return {"peak": round(counters.peak / 2**20, 1), "current": round(counters.working / 2**20, 1)}


def _case(
    app: QApplication, count: int, width: int, height: int, root: Path, *, paper: bool = False
) -> dict:
    folder = root / "原图"
    folder.mkdir()
    to_pillow(chart("shadow", width, height)[0]).save(root / "source.jpg", quality=90)
    jpeg = (root / "source.jpg").read_bytes()
    paths = [folder / f"液压 {i:03}.jpg" for i in range(count)]
    for path in paths:
        path.write_bytes(jpeg)
    jobs = Jobs()
    loaded, errors, imported, frames, exported, updates = [], [], [], [], [], []
    jobs.loaded.connect(lambda *item: loaded.append(item))
    jobs.failed.connect(errors.append)
    jobs.importDone.connect(lambda: imported.append(True))
    jobs.ready.connect(lambda *item: frames.append(item))
    jobs.previewFailed.connect(lambda _, message: errors.append(message))
    jobs.exportDone.connect(exported.append)
    jobs.progress.connect(lambda n, total: updates.append((n, total)))

    def measure(start, check):
        began = perf_counter()
        start()
        while not check():
            app.processEvents()
            if errors or perf_counter() - began > 240:
                raise RuntimeError(errors or "Task timeout")
            sleep(0.002)
        return round(1000 * (perf_counter() - began), 1)

    try:
        result = {"n": count, "width": width, "height": height}
        result["thumb_ms"] = measure(lambda: jobs.add([folder]), lambda: imported)
        assert len(loaded) == count and all(row[2:] == (width, height) for row in loaded)
        parameter_type = PaperSettings if paper else Settings
        params = parameter_type()
        result["first_ms"] = measure(lambda: jobs.preview(0, paths[0], params), lambda: frames)
        first = frames.pop()[2]
        result["preview"] = [first.width(), first.height()]
        del first
        cached = []
        for i in range(5):
            ms = measure(
                lambda i=i: jobs.preview(i + 1, paths[0], parameter_type(density=120 + i)),
                lambda: frames,
            )
            assert frames.pop()[0] == i + 1
            cached.append(ms)
        result["cached_median_ms"] = median(cached)
        batch = [(p, params) for p in paths]
        for zipped in (False, True):
            updates.clear()
            result["zip_ms" if zipped else "png_ms"] = measure(
                lambda zipped=zipped: jobs.export(batch, root / "结果", zipped), lambda: exported
            )
            summary = exported.pop()
            assert not summary.errors and summary.count == count
            assert updates == [(i + 1, count) for i in range(count)]
            if zipped:
                with ZipFile(summary.files[0]) as zip_file:
                    assert len(zip_file.namelist()) == count and zip_file.testzip() is None
            else:
                with Image.open(summary.files[0]) as image:
                    assert image.size == (width, height) and image.mode == (
                        "RGB" if paper else "RGBA"
                    )
        result["rss_mib"] = _memory_mib()
        label = "cleaned" if paper else "transparent"
        algorithm = clean_paper if paper else process
        np.testing.assert_array_equal(
            load_image(root / "结果" / f"液压 000_{label}.png"), algorithm(load_image(paths[0]))
        )
        assert all(path.read_bytes() == jpeg for path in paths)
        return result
    finally:
        jobs.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--paper", action="store_true", help="Benchmark white-paper output")
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    cv2.setNumThreads(min(4, os.cpu_count() or 1))
    app = QApplication([])
    report = {
        "system": platform.platform(),
        "python": platform.python_version(),
        "opencv": cv2.__version__,
        "threads": cv2.getNumThreads(),
        "idle_mib": _memory_mib(),
        "runs": [],
    }
    counts = [1, 10, 50, 50, 50, 1] if args.paper else [1, 10, 50, 100, 100, 100, 100, 100, 1]
    for index, n in enumerate(counts):
        w, h = (4000, 3000) if index == len(counts) - 1 else (960, 600)
        with TemporaryDirectory() as tmp:
            case = _case(app, n, w, h, Path(tmp), paper=args.paper)
            report["runs"].append(case)
            print(case, flush=True)
    output = Path("artifacts") / ("performance-paper.json" if args.paper else "performance.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
