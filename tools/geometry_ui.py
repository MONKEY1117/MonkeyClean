"""Capture the application on synthetic samples, without desktop contents."""

from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from monkeyclean.ui.corners import CornerDialog
from monkeyclean.ui.main_window import MainWindow

OUT = Path("artifacts/geometry")


def grab(w, name):
    shot = w.grab().scaledToWidth(w.width(), Qt.TransformationMode.SmoothTransformation)
    assert shot.save(str(OUT / (name + ".png")))


def main():
    app = QApplication([])
    app.setStyle("Fusion")

    def wait(condition=lambda: True):
        deadline = monotonic() + 12
        while not condition():
            app.processEvents()
            sleep(0.01)
            assert monotonic() < deadline
        for _ in range(8):
            app.processEvents()
            sleep(0.01)

    with TemporaryDirectory() as tmp:
        win = MainWindow(QSettings(tmp + "/prefs.ini", QSettings.Format.IniFormat))
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        win.resize(1320, 850)
        win.show()
        page = win.paper_adjust.page

        def ready():
            wait(lambda: not win.loading and win.current and win.current.state.text() == "已就绪")
            print("ready", page.pixels.text(), page.status.text(), page.quad)

        try:
            win.set_paper(True)
            test = Path(tmp) / "实验报告 · 斜拍.jpg"
            copyfile(OUT / "camera.jpg", test)
            win.add_paths([test, Path("artifacts/paper/photo.jpg")])
            ready()
            page.toggle.click()
            page.auto.click()
            page.a4.click()
            ready()
            assert page.quad
            grab(win, "layout")
            dialog = CornerDialog(win, page.image, page.original, page.params, page.quad)
            dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            dialog.show()
            wait()
            grab(dialog, "manual")
            dialog.reject()
            page.landscape.click()
            page.fit.setCurrentIndex(2)
            ready()
            grab(win, "crop")
            page.size_box.setCurrentIndex(page.size_box.findData("Custom"))
            win.apply_theme(True, "white")
            win.resize(848, 452)
            ready()
            grab(win, "small")
            assert not win.paper_adjust.scroll.horizontalScrollBar().maximum()
        finally:
            win.close()


if __name__ == "__main__":
    main()
