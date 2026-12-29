"""Render only synthetic artwork in the native Qt backend, including DPI checks."""

import argparse
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtWidgets import QApplication

from monkeyclean.ui.main_window import MainWindow


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs-only", action="store_true")
    args = parser.parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    target = Path("artifacts/layout")
    target.mkdir(exist_ok=True, parents=True)
    docs = Path("docs/screenshots")
    docs.mkdir(exist_ok=True, parents=True)
    demo = Path("artifacts/demo")
    files = [demo / f for f in ("01 月相观测.png", "02 电路笔记.png", "03 函数图像.png")]
    assert all(p.is_file() for p in files), "Run python -m tools.demo first"
    with TemporaryDirectory() as temp:
        win = MainWindow(QSettings(temp + "/layout.ini", QSettings.Format.IniFormat))
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        win.show()

        def settle():
            for _ in range(6):
                app.processEvents()
                sleep(0.01)

        def ready():
            start = monotonic()
            while win.loading or win.current is None or win.current.state.text() != "已就绪":
                settle()
                assert monotonic() - start < 10
            settle()

        settle()
        scale = win.devicePixelRatioF()
        print(app.platformName(), scale, win.screen().geometry())

        def grab(name, public=False):
            settle()
            shot = win.grab()
            assert not shot.isNull()
            if public:
                shot = shot.scaledToWidth(win.width(), Qt.TransformationMode.SmoothTransformation)
            output = docs / f"{name}.png" if public else target / f"{scale}-{name}.png"
            assert shot.save(str(output))
            panel = win.inspector.currentWidget()
            for widget in (win.batch, win.export, panel.apply, win.open, *win.work_modes.buttons()):
                assert win.rect().contains(widget.mapTo(win, widget.rect().bottomRight()))
                assert widget.width() >= widget.fontMetrics().horizontalAdvance(widget.text())
            assert panel.scroll.horizontalScrollBar().maximum() == 0
            assert (
                win.library.mapTo(win, QPoint()).x() + win.library.width()
                <= win.canvas.mapTo(win, QPoint()).x()
            )
            assert (
                win.canvas.mapTo(win, QPoint()).x() + win.canvas.width()
                <= panel.mapTo(win, QPoint()).x()
            )
            print(name, win.width(), win.height(), win.canvas.width(), win.canvas.height())

        try:
            win.resize(1320, 818)
            grab("empty", True)
            win.add_paths(files[:1])
            ready()
            grab("single", True)
            win.add_paths(files[1:])
            ready()
            win.tabs.button(2).click()
            grab("workspace", True)
            win.adjust.modes.button(2).click()
            win.adjust.controls["density"].slider.setValue(124)
            win.adjust.controls["shadow_percent"].slider.setValue(85)
            win.apply_theme(True, "white")
            ready()
            grab("dark", True)
            win.apply_theme(False, "checker")
            win.adjust.reset.click()
            ready()
            win.library.items.setCurrentRow(1)
            win.adjust.controls["density"].slider.setValue(136)
            win.adjust.controls["thickness"].slider.setValue(1)
            win.adjust.controls["softness"].slider.setValue(18)
            win.set_background(1)
            ready()
            grab("adjust", True)
            win.library.items.setCurrentRow(2)
            ready()
            win.start_export(Path(temp) / "export", True, True)
            start = monotonic()
            while not win.progress.value() and win.exporting:
                app.processEvents()
                sleep(0.006)
                assert monotonic() - start < 10
            grab("batch", True)
            while win.exporting:
                settle()
                assert monotonic() - start < 20
            assert win.last_export.count == 3
            page = Path(temp) / "04 实验报告.jpg"
            copyfile("artifacts/paper/photo.jpg", page)
            win.add_paths([page])
            ready()
            win.library.items.setCurrentRow(3)
            win.work_modes.button(1).click()
            win.tabs.button(2).click()
            ready()
            assert win.paper_mode and win.current.path == page
            grab("paper", True)
            win.paper_adjust.formats.button(2).click()
            assert win.pdf and "PDF" in win.batch.text()
            grab("pdf", True)
            win.paper_adjust.formats.button(0).click()
            win.paper_adjust.enhance.click()
            ready()
            win.paper_adjust.scroll.ensureWidgetVisible(win.paper_adjust.fine)
            grab("text", True)
            win.paper_adjust.enhance.click()
            ready()
            win.paper_adjust.scroll.verticalScrollBar().setValue(0)
            win.tabs.button(1).click()
            win.apply_theme(True, "checker")
            grab("paper-dark", True)
            if args.docs_only:
                return
            win.apply_theme(False, "checker")
            win.set_paper(False)
            ready()
            for width, height in ((1366, 768), (1920, 1080), (2560, 1440)):
                win.resize(round(width / scale), round(height / scale))
                grab(f"{width}x{height}")
            win.resize(848, 452)
            grab("minimum")
            win.hide()
            win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, False)
            win.showMaximized()
            settle()
            assert win.isMaximized() and win.width() > 848
            grab("maximized")
            win.showNormal()
            settle()
            assert not win.isMaximized()
            win.library.items.setCurrentRow(2)
            ready()
            grab("restored")
        finally:
            win.close()


if __name__ == "__main__":
    main()
