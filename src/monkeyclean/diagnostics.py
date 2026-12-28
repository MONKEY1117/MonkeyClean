"""Explicit --self-test smoke check for the frozen build. Uses only generated pixels."""

import json
import sys
import traceback
from pathlib import Path
from time import monotonic
from zipfile import ZipFile

from PIL import Image, ImageDraw
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from monkeyclean.core.settings import Mode
from monkeyclean.ui.main_window import MainWindow
from monkeyclean.ui.style import ASSETS


def run(app: QApplication, location: str) -> int:
    """Require a new output directory. Keep the normal preferences untouched."""
    root = Path(location).absolute()
    root.mkdir(exist_ok=False)
    prefs = QSettings(str(root / "test.ini"), QSettings.Format.IniFormat)
    win = MainWindow(prefs)
    app.setWindowIcon(win.windowIcon())
    start = monotonic()
    report = {"platform": app.platformName(), "frozen": bool(getattr(sys, "frozen", False))}
    errors = []
    win.warn = lambda title, details: errors.extend(details)

    def check(condition: bool, message: str) -> None:
        if not condition:
            raise RuntimeError(message)

    def scenario():
        win.show()
        yield
        check(win.isVisible() and not win.windowIcon().isNull(), "window or ICO")
        check(not QPixmap(str(ASSETS / "monkey-512.png")).isNull(), "PNG resource")
        report["window_ms"] = round((monotonic() - start) * 1000)
        samples = []
        for i in range(2):
            path = root / f"合成图-{i}.png"
            image = Image.new("RGB", (920, 540), "white")
            ImageDraw.Draw(image).line((90, 270, 800, 270), (40, 12, 20), width=3)
            image.save(path)
            samples.append(path)
        win.add_paths(samples)
        while win.loading or win.stack.currentWidget() != win.canvas:
            yield
        check(len(win.library.entries) == 2, "import")
        for i, mode in enumerate(Mode):
            win.adjust.modes.button(i).click()
            while win.current.state.text() == "处理中":
                yield
            check(
                win.current.settings.mode == mode and win.current.state.text() == "已就绪",
                str(mode),
            )
        report["modes"] = [str(mode) for mode in Mode]
        win.adjust.modes.button(1).click()
        win.adjust.controls["density"].spin.setValue(50)
        win.tabs.button(2).click()
        while win.current.state.text() == "处理中":
            yield
        check(win.current.mode == "split" and win.current.settings.density == 50, "controls")
        win.start_export(root, False)
        while win.exporting:
            yield
        with Image.open(win.last_export.files[0]) as image:
            check(image.mode == "RGBA" and image.size == (920, 540), "PNG size or mode")
            check(image.getpixel((400, 270)) == (40, 12, 20, 128), "color or alpha")
            check(image.getpixel((0, 0))[3] == 0, "background")
        report["png"] = "ok"
        for zipped in (False, True):
            win.start_export(root, True, zipped)
            while win.exporting:
                yield
            check(win.last_export.count == 2, "batch")
        with ZipFile(win.last_export.files[0]) as archive:
            check(len(archive.namelist()) == 2 and archive.testzip() is None, "ZIP")
        report["batch"] = "ok"
        win.apply_theme(True, "white")
        win.close()
        second = MainWindow(prefs)
        second.show()
        yield
        check(second.dark and second.background == "white", "preferences")
        second.close()
        report["restart"] = "ok"

    app.setQuitOnLastWindowClosed(False)
    task = scenario()

    def tick():
        try:
            check(not errors, str(errors))
            check(monotonic() - start < 60, "timeout")
            next(task)
        except StopIteration:
            report["passed"] = True
        except Exception:
            report["passed"] = False
            report["error"] = traceback.format_exc()
        else:
            QTimer.singleShot(20, tick)
            return
        win.jobs.shutdown()
        (root / "result.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        app.exit(0 if report["passed"] else 1)

    QTimer.singleShot(0, tick)
    return app.exec()
