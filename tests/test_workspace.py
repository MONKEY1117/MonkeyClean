from pathlib import Path
from time import monotonic, sleep
from zipfile import ZipFile

import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import QMimeData, QPointF, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QMessageBox,
    QPushButton,
)

from monkeyclean.core.settings import Mode, Settings
from monkeyclean.ui.main_window import MainWindow
from tools.p1 import find_reference


def wait(check):
    deadline = monotonic() + 8
    while not check() and monotonic() < deadline:
        QApplication.processEvents()
        sleep(0.004)
    assert check()


@pytest.fixture
def paths(tmp_path):
    files = []
    for i in range(3):
        path = tmp_path / f"试验图{i}.png"
        image = Image.new("RGB", (400 + i, 300), "white")
        ImageDraw.Draw(image).line((10, 150, 380, 150), (10, 42, 80), width=3)
        image.save(path)
        files.append(path)
    return files


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    config = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    win = MainWindow(config)
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    win.warnings = []
    win.warn = lambda title, items: win.warnings.extend(items)
    win.show()
    win.activateWindow()
    qapp.processEvents()
    yield win
    win.close()
    qapp.processEvents()


def load(win, paths):
    win.add_paths(paths)
    wait(lambda: not win.loading and win.current and win.current.state.text() == "已就绪")


def drop(win, paths):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    args = (
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    enter = QDragEnterEvent(QPointF(180, 120), *args)
    QApplication.sendEvent(win, enter)
    assert enter.isAccepted()
    event = QDropEvent(QPointF(180, 120), *args)
    QApplication.sendEvent(win, event)
    assert event.isAccepted()
    wait(lambda: not win.loading)


def test_drag_duplicates_invalid_and_clear(window, paths, tmp_path):
    w = window
    drop(w, paths[:1])
    assert w.current.path == paths[0]
    corrupt = tmp_path / "损坏.png"
    corrupt.write_bytes(b"broken")
    drop(w, paths + [tmp_path / "a.txt", corrupt])
    assert len(w.library.entries) == 3 and len(w.warnings) == 2
    w.clear.click()
    assert not w.current and not w.export.isEnabled() and not w.library.entries
    load(w, paths)
    assert w.current.path == paths[0]


def test_rapid_updates_isolation_removal(window, paths):
    w = window
    load(w, paths)
    w.tabs.button(2).click()
    w.canvas.actual()
    for i in range(24):
        w.adjust.modes.button(i % 4).click()
        w.adjust.controls["density"].slider.setValue(i)
    a = w.current
    assert a.settings.mode == Mode.FAINT
    for i in range(21):
        w.library.items.setCurrentRow(i % 3)
    assert w.current.settings == Settings()
    wait(lambda: w.current.state.text() == "已就绪")
    assert w.canvas._original.width() == 402
    w.library.items.setCurrentRow(0)
    wait(lambda: w.current.state.text() == "已就绪")
    assert w.current is a and a.settings.density == 23 and a.mode == "split"
    assert w.canvas.zoom == pytest.approx(1)
    w.adjust.apply.click()
    assert all(e.settings == a.settings for e in w.library.entries.values())
    w.adjust.reset.click()
    assert a.settings == Settings()
    a.remove.click()
    assert w.current.path == paths[1]
    wait(lambda: w.current.state.text() == "已就绪")
    assert w.current.settings.density == 23 and w.canvas._original.width() == 401
    w.library.entries[paths[2]].remove.click()
    assert not w.adjust.apply.isEnabled()
    w.current.remove.click()
    assert w.current is None


def test_snapshot_export_and_batch(window, paths, tmp_path, monkeypatch):
    w = window
    source = [p.read_bytes() for p in paths]
    load(w, paths)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path))
    w.adjust.modes.button(1).click()
    w.adjust.controls["density"].spin.setValue(50)
    w.export.click()
    w.adjust.controls["density"].spin.setValue(0)
    wait(lambda: not w.exporting)
    with Image.open(w.last_export.files[0]) as result:
        assert result.getpixel((40, 150)) == (10, 42, 80, 128)

    def zip_button():
        dialog = QApplication.activeModalWidget()
        next(b for b in dialog.buttons() if "ZIP" in b.text()).click()

    QTimer.singleShot(25, zip_button)
    w.batch.click()
    wait(lambda: not w.exporting)
    with ZipFile(w.last_export.files[0]) as z:
        assert z.testzip() is None and len(z.namelist()) == 3
        for i, name in enumerate(z.namelist()):
            with z.open(name) as f, Image.open(f) as im:
                assert im.mode == "RGBA" and im.size == (400 + i, 300)
                assert (im.getpixel((40, 150))[3] == 0) == (i == 0)
    assert [p.read_bytes() for p in paths] == source


def test_settings_restart_and_colors(window, paths, monkeypatch):
    w = window

    def save():
        dialog = QApplication.activeModalWidget()
        theme, bg = dialog.findChildren(QComboBox)
        theme.setCurrentIndex(1)
        bg.setCurrentIndex(2)
        next(b for b in dialog.findChildren(QPushButton) if "保存" in b.text()).click()

    QTimer.singleShot(10, save)
    w.settings_button.click()
    assert w.dark and w.background == "black"
    load(w, paths)
    monkeypatch.setattr(QColorDialog, "getColor", lambda *_: QColor(212, 3, 4))
    w.adjust.colors.button(3).click()
    assert not w.current.settings.keep_color and w.current.settings.color == (212, 3, 4)
    wait(lambda: w.current.state.text() == "已就绪")
    assert w.canvas._result.pixelColor(40, 150).red() > 200
    w.close()
    other = MainWindow(w.config)
    assert other.dark and other.background == "black" and not other.library.entries
    other.close()


def test_keyboard_and_edit_focus(window, paths):
    w = window
    load(w, paths)
    spin = w.adjust.controls["density"].spin
    spin.setFocus()
    QTest.keyClick(spin, Qt.Key.Key_Delete)
    assert len(w.library.entries) == 3
    w.library.items.setFocus()
    QTest.keyClick(w.library.items, Qt.Key.Key_Right)
    assert w.current.path == paths[1]
    QTest.keyPress(w.library.items, Qt.Key.Key_Space)
    assert w.canvas._mode == "original"
    QTest.keyRelease(w.library.items, Qt.Key.Key_Space)
    assert w.canvas._mode == "result"
    QTest.keyClick(w.library.items, Qt.Key.Key_Delete)
    assert paths[1] not in w.library.entries


def test_close_mid_preview(window, paths):
    load(window, paths)
    window.adjust.controls["thickness"].slider.setValue(3)
    window.close()
    assert not window.isVisible()


@pytest.mark.parametrize("suffix", [".png", "_transparent.png"])
def test_reference_matching(tmp_path, suffix):
    source = Path("a.b.jpeg")
    assert find_reference(source, tmp_path) is None
    png = tmp_path / f"a.b{suffix}"
    png.touch()
    assert find_reference(source, tmp_path) == png


def test_paste_and_local_processing(window, monkeypatch, tmp_path):
    import socket

    from PySide6.QtGui import QImage

    def deny(*_args, **_kwargs):
        raise AssertionError("Unexpected network use")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)

    # Use an isolated clipboard substitute without touching the user's clipboard.
    class Clipboard:
        def mimeData(self):
            return None

        def image(self):
            image = QImage(180, 120, QImage.Format.Format_RGBA8888)
            image.fill(Qt.GlobalColor.white)
            image.setPixelColor(90, 60, QColor(5, 25, 90))
            return image

    monkeypatch.setattr(QApplication, "clipboard", Clipboard)
    window.paste()
    wait(lambda: window.current and window.current.state.text() == "已就绪")
    pasted = window.current.path
    assert pasted.exists()
    window.start_export(tmp_path, False)
    wait(lambda: not window.exporting)
    assert window.last_export.count == 1
    window.close()
    assert not pasted.exists()


def test_all_controls_and_reset(window, paths, monkeypatch, tmp_path):
    from PySide6.QtGui import QDesktopServices

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *_: ([str(paths[0])], ""))
    window.open.click()
    wait(lambda: window.current and window.current.state.text() == "已就绪")
    window.adjust.controls["density"].slider.setValue(125)
    window.adjust.controls["density"].findChild(QPushButton).click()
    assert window.current.settings.density == 100
    for i, bg in enumerate(window.backgrounds):
        window.swatches.button(i).click()
        assert window.canvas._background == bg
    for i, mode in enumerate(window.modes):
        window.tabs.button(i).click()
        assert window.canvas._mode == mode
    for i in range(4):
        window.adjust.modes.button(i).click()
        for key, ctrl in window.adjust.controls.items():
            assert ctrl.isHidden() == (key not in window.current.settings.active_fields())
    window.start_export(tmp_path, False)
    wait(lambda: not window.exporting)
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()))
    window.show_folder.click()
    assert Path(opened[0]) == tmp_path
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path))
    window.folder()
    wait(lambda: not window.loading)
    assert len(window.library.entries) == 4


def test_reference_report_separation(paths, tmp_path):
    from monkeyclean.image_io.pixels import load_image
    from tools.p1 import evaluate

    data = load_image(paths[0])
    no_reference = evaluate(data, tmp_path / "run")
    assert no_reference["adaptive"]["historical_png"] == "not_run"
    assert no_reference["adaptive"]["baseline"]["equal"]
    # A mismatched historical file must fail independently of a correct algorithm.
    mismatch = evaluate(data, tmp_path / "rerun", reference=paths[1])
    assert mismatch["adaptive"]["historical_png"] == "failed"
    assert not mismatch["adaptive"]["expected_png"]["equal"]
