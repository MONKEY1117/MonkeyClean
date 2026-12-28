from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel

from monkeyclean import APP_NAME, TAGLINE, TAGLINE_EN, app


def test_desktop_startup(monkeypatch, qapp) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    observed = {}

    class TestWindow(app.MainWindow):
        def show(self) -> None:
            super().show()
            observed["visible"] = self.isVisible()
            observed["title"] = self.windowTitle()
            observed["labels"] = {label.text() for label in self.findChildren(QLabel)}
            QTimer.singleShot(0, self.close)

    monkeypatch.setattr(app, "MainWindow", TestWindow)
    assert app.main() == 0
    assert observed["visible"]
    assert observed["title"] == APP_NAME
    assert {APP_NAME, TAGLINE_EN} <= observed["labels"]
    assert TAGLINE not in observed["labels"]
