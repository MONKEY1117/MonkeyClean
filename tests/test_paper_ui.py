"""Exercise the two workflows in one real event loop, using only generated inputs."""

from threading import Event
from zipfile import ZipFile

import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton

from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Settings
from monkeyclean.services import export, preview
from monkeyclean.ui.main_window import MainWindow
from tests.test_workspace import load, wait


@pytest.fixture
def window(tmp_path, monkeypatch, qapp):
    w = MainWindow(QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat))
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path))
    warnings = []
    w.warn = lambda title, messages: warnings.extend(messages)
    w.show()
    w.activateWindow()
    qapp.processEvents()
    yield w
    w.close()
    qapp.processEvents()
    assert not warnings


def pages(tmp_path, count):
    paths = []
    for idx in range(count):
        image = Image.new("RGB", (260 + idx, 180), "#dad6c6")
        ImageDraw.Draw(image).line((5, 90, 250, 90), "#154485", 3)
        path = tmp_path / f"纸张-{idx}.png"
        image.save(path)
        paths.append(path)
    return paths


@pytest.mark.parametrize("dark, size", [(False, (1320, 818)), (True, (848, 452))])
def test_mode_switch_preserves_view_and_state(window, tmp_path, dark, size):
    w = window
    w.resize(*size)
    w.apply_theme(dark, "black")
    load(w, pages(tmp_path, 1))
    item = w.current
    w.tabs.button(2).click()
    w.canvas.actual()
    w.adjust.controls["density"].slider.setValue(42)
    wait(lambda: item.state.text() == "已就绪")
    before = w.canvas._result.copy()
    viewport = w.canvas.view_state()
    layout = w.size(), w.canvas.size()
    w.work_modes.button(1).click()
    assert w.paper_mode and w.current is item and w.paper_adjust.isVisible()
    assert w.canvas._result.isNull() and w.stack.currentWidget() == w.wait
    assert w.white_note.isVisible() and not any(b.isVisible() for b in w.swatches.buttons())
    assert w.canvas._background == "white" and w.background == "black"
    assert item.paper_settings == PaperSettings() and not w.jpeg
    w.paper_adjust.controls["density"].spin.setValue(147)
    w.paper_adjust.controls["protect"].slider.setValue(90)
    w.paper_adjust.controls["protect"].findChild(QPushButton).click()
    w.paper_adjust.colors.button(1).click()
    wait(lambda: item.state.text() == "已就绪")
    assert item.paper_settings == PaperSettings(density=147, keep_color=False)
    assert w.canvas._result.pixelColor(15, 20).getRgb() == (255, 255, 255, 255)
    assert len(set(w.canvas._result.pixelColor(20, 90).getRgb()[:3])) == 1
    assert w.canvas.view_state() == viewport
    assert (w.size(), w.canvas.size()) == layout
    assert w.paper_adjust.scroll.horizontalScrollBar().maximum() == 0
    w.work_modes.button(0).click()
    wait(lambda: item.state.text() == "已就绪")
    assert w.canvas._background == "black" and not w.white_note.isVisible()
    assert item.mode == "split" and w.canvas._result == before
    assert w.adjust.controls["density"].slider.value() == 42
    w.set_paper(True)
    assert w.paper_adjust.controls["density"].slider.value() == 147
    w.paper_adjust.reset.click()
    assert item.paper_settings == PaperSettings() and item.settings.density == 42


def test_rapid_switch_keeps_last_request_and_independent_batch_settings(window, tmp_path):
    w = window
    w.set_paper(True)
    paths = pages(tmp_path, 50)
    load(w, paths)
    for index in range(50):
        w.library.items.setCurrentRow(index)
        w.set_paper(index % 2 == 1)
        if w.paper_mode:
            w.paper_adjust.controls["strength"].slider.setValue(index)
        else:
            w.adjust.controls["density"].slider.setValue(index)
    wait(lambda: w.current.state.text() == "已就绪")
    assert w.current.path == paths[49] and len(w.library.entries) == 50
    assert w.canvas._result.width() == 309
    assert w.canvas._result.pixelColor(0, 0).alpha() == 255
    w.paper_adjust.apply.click()
    for index, item in enumerate(w.library.entries.values()):
        assert item.paper_settings == PaperSettings(strength=49)
        assert item.settings == (Settings() if index % 2 else Settings(density=index))
    w.start_export(tmp_path, True)
    wait(lambda: not w.exporting)
    assert w.last_export.count == 50 and w.progress.value() == 50
    assert all(path.name.endswith("_cleaned.png") for path in w.last_export.files)


def test_paper_png_and_zip_shortcuts_keep_export_snapshot(window, tmp_path, monkeypatch):
    w = window
    paths = pages(tmp_path, 10)
    load(w, paths)
    w.set_paper(True)
    QTest.keyClick(w.library.items, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    wait(lambda: not w.exporting)
    assert w.last_export.files[0].name == "纸张-0_cleaned.png"
    with Image.open(w.last_export.files[0]) as im:
        assert im.mode == "RGB" and im.getpixel((0, 0)) == (255, 255, 255)
    w.paper_adjust.formats.button(1).click()
    assert "JPG" in w.export.text() and w.jpeg

    def choose_zip():
        dialog = QApplication.activeModalWidget()
        next(button for button in dialog.buttons() if "ZIP" in button.text()).click()

    started, release = Event(), Event()
    original = export.clean_paper

    def paused(*args, **kwargs):
        started.set()
        assert release.wait(timeout=8)
        return original(*args, **kwargs)

    monkeypatch.setattr(export, "clean_paper", paused)
    QTimer.singleShot(20, choose_zip)
    modifiers = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    QTest.keyClick(w.library.items, Qt.Key.Key_S, modifiers)
    try:
        wait(started.is_set)
        assert w.exporting
        w.library.items.setCurrentRow(9)
        w.paper_adjust.colors.button(1).click()
        w.set_paper(False)
        assert not w.jpeg and w.current.path == paths[9]
    finally:
        release.set()
    wait(lambda: not w.exporting)
    with ZipFile(w.last_export.files[0]) as archive:
        assert len(archive.namelist()) == 10
        for i, name in enumerate(archive.namelist()):
            assert name == f"纸张-{i}_cleaned.jpg"
            with archive.open(name) as stream, Image.open(stream) as im:
                assert im.size == (260 + i, 180) and im.mode == "RGB" and im.format == "JPEG"
                assert im.getpixel((20, 90))[2] > im.getpixel((20, 90))[0]
    w.set_paper(True)
    assert w.jpeg


def test_active_paper_preview_can_be_discarded_and_closed(window, tmp_path, monkeypatch):
    w = window
    load(w, pages(tmp_path, 1))
    started, release = Event(), Event()
    prepare = preview.prepare_paper

    def paused(image):
        started.set()
        assert release.wait(timeout=8)
        return prepare(image)

    monkeypatch.setattr(preview, "prepare_paper", paused)
    w.set_paper(True)
    try:
        wait(started.is_set)
        w.set_paper(False)
    finally:
        release.set()
    wait(lambda: w.current.state.text() == "已就绪")
    assert w.canvas._result.pixelColor(0, 0).alpha() == 0
    started.clear()
    release.clear()
    w.set_paper(True)
    try:
        wait(started.is_set)
    finally:
        release.set()
    w.close()
    assert not w.isVisible()


def test_cancel_paper_zip_during_second_page(window, tmp_path, monkeypatch):
    w = window
    load(w, pages(tmp_path, 3))
    w.set_paper(True)
    started, release = Event(), Event()
    original = export.clean_paper

    def stop_second(image, settings):
        if image.shape[1] == 261:
            started.set()
            assert release.wait(timeout=8)
        return original(image, settings)

    monkeypatch.setattr(export, "clean_paper", stop_second)
    w.start_export(tmp_path, batch=True, zipped=True, jpeg=True)
    try:
        wait(lambda: started.is_set() and w.progress.value() == 1)
        assert w.cancel.isVisible() and not w.export.isEnabled()
        w.cancel.click()
    finally:
        release.set()
    wait(lambda: not w.exporting)
    assert w.last_export.cancelled and not w.last_export.files
    assert not list(tmp_path.glob("*.zip")) and not list(tmp_path.glob("*.part"))
    assert w.export.isEnabled() and not w.cancel.isVisible()


def test_split_badges_leave_portrait_headers_visible(qapp):
    from PySide6.QtGui import QImage

    from monkeyclean.ui.canvas import Canvas

    canvas = Canvas()
    page = QImage(300, 400, QImage.Format.Format_RGB32)
    page.fill(Qt.GlobalColor.white)
    canvas.resize(640, 444)
    canvas.set_images(page, page)
    canvas.set_mode("split")
    canvas.show()
    try:
        for width, outside in [(640, True), (400, False)]:
            canvas.resize(width, 444)
            qapp.processEvents()
            snapshot = canvas.grab().toImage()
            ratio = snapshot.devicePixelRatio()
            rect = canvas._visible()
            for edge, sign in ((rect.left(), 1), (rect.right(), -1)):
                # Sample the dark badge fill just before its text.
                x = edge + sign * (20 if not outside else -20)
                y = rect.top() + 25
                assert snapshot.pixelColor(round(x * ratio), round(y * ratio)).lightness() < 180
                if outside:
                    x = edge + sign * 20
                    assert (
                        snapshot.pixelColor(round(x * ratio), round(y * ratio)).lightness() == 255
                    )
    finally:
        canvas.close()


def test_pdf_modes_and_batch(window, tmp_path):
    w = window
    load(w, pages(tmp_path, 2))
    w.set_paper(True)
    w.paper_adjust.formats.button(2).click()
    assert w.pdf and "PDF" in w.export.text() and "合并" in w.batch.text()
    w.export.click()
    wait(lambda: not w.exporting)
    assert w.last_export.count == 1 and w.last_export.files[0].suffix == ".pdf"
    w.batch.click()
    wait(lambda: not w.exporting)
    assert w.last_export.count == 2 and len(w.last_export.files) == 1
    w.set_paper(False)
    assert not w.pdf
    w.adjust.formats.button(1).click()
    w.export.click()
    wait(lambda: not w.exporting)
    assert b"/SMask" in w.last_export.files[0].read_bytes()
    w.adjust.formats.button(0).click()
    assert not w.pdf
    w.set_paper(True)
    assert w.pdf
