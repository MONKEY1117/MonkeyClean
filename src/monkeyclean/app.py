"""Native Windows application entry point."""

import os
import sys

import cv2
from PySide6.QtWidgets import QApplication

from monkeyclean import APP_NAME, VERSION
from monkeyclean.ui.main_window import MainWindow


def main() -> int:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MONKEY1117.MonkeyClean")
    cv2.setNumThreads(min(4, os.cpu_count() or 1))
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(VERSION)
    app.setStyle("Fusion")
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from monkeyclean.diagnostics import run

        return run(app, sys.argv[2])
    window = MainWindow()
    app.setWindowIcon(window.windowIcon())
    window.show()
    return app.exec()
