"""Exercise the actual per-image controls, four-handle editor and crop prompts."""

from dataclasses import replace
from zipfile import ZipFile

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from monkeyclean.core.layout import SIZES
from monkeyclean.core.paper import PaperSettings
from monkeyclean.ui.corners import FULL
from monkeyclean.ui.main_window import MainWindow
from tests.test_paper_ui import pages
from tests.test_workspace import load, wait


@pytest.fixture
def scene(qapp, tmp_path):
    w = MainWindow(QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat))
    w.show()
    w.set_paper(True)
    w.activateWindow()
    load(w, pages(tmp_path, 2))
    page = w.paper_adjust.page
    page.toggle.click()
    qapp.processEvents()
    yield w, page
    w.close()
    qapp.processEvents()


def ready(w):
    wait(lambda: w.current.state.text() == "已就绪")


def test_paper_workflow_and_original_aspect(scene, tmp_path):
    w, page = scene
    assert page.size_box.currentData() == "Original" and not page.auto.isChecked()
    page.auto.click()
    ready(w)
    assert page.quad is None and "保留整图" in page.status.text()
    assert w.canvas._result.size().toTuple() == (260, 180)
    page.a4.click()
    ready(w)
    assert "2480 × 3508" in page.pixels.text()
    assert w.canvas._full.toTuple() == (2480, 3508)
    assert not w.tabs.button(2).isEnabled()
    w.tabs.button(0).click()
    assert w.canvas._full.toTuple() == (260, 180)
    w.tabs.button(1).click()
    assert w.canvas._full.toTuple() == (2480, 3508)
    page.landscape.click()
    page.fit.setCurrentIndex(page.fit.findData("contain"))
    page.presets.activated.emit(0)
    ready(w)
    assert w.canvas._full.toTuple() == (1754, 1240)
    w.start_export(tmp_path, False)
    wait(lambda: not w.exporting)
    with Image.open(w.last_export.files[0]) as result:
        assert result.size == (1754, 1240)
        assert result.info["dpi"][0] == pytest.approx(150, abs=0.02)
    w.paper_adjust.reset.click()
    ready(w)
    assert w.current.paper_settings == PaperSettings() and w.tabs.button(2).isEnabled()
    page.rotate.click()
    ready(w)
    assert w.canvas._result.size().toTuple() == (180, 260)


def test_custom_dimensions_and_excessive_pixels(scene, qapp):
    w, page = scene
    w.resize(848, 452)
    w.apply_theme(True, "black")
    for name in SIZES:
        page.size_box.setCurrentIndex(page.size_box.findData(name))
        assert w.current.paper_settings.size == name
    page.size_box.setCurrentIndex(page.size_box.findData("Custom"))
    page.width_mm.setValue(50.8)
    page.height_mm.setValue(101.6)
    page.presets.activated.emit(page.presets.count() - 1)
    assert page.dpi.isVisible()
    page.dpi.setValue(177)
    ready(w)
    assert w.canvas._full.toTuple() == (354, 708)
    assert not w.paper_adjust.scroll.horizontalScrollBar().maximum()
    page.dpi.setValue(1200)
    page.width_mm.setValue(1200)
    assert not page.manual.isEnabled()
    wait(lambda: w.current.state.text() == "预览失败")
    assert "过大" in page.pixels.text()
    page.a4.click()
    ready(w)
    assert page.manual.isEnabled()


def test_four_handles_drag_preview_cancel_apply_and_restore(scene, monkeypatch, qapp):
    w, page = scene
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    captures = []

    def drag():
        dialog = QApplication.activeModalWidget()
        try:
            editor = dialog.editor
            initial = dialog.projected.grab().toImage()
            for i, move in enumerate(((30, 40), (-18, 28), (-26, -24), (20, -20))):
                p = editor.points()[i].toPoint()
                QTest.mousePress(editor, Qt.MouseButton.LeftButton, pos=p)
                QTest.mouseMove(editor, p + QPoint(*move))
                QTest.mouseRelease(editor, Qt.MouseButton.LeftButton, pos=p + QPoint(*move))
            captures.append((editor.corners, dialog.projected.grab().toImage() != initial))
            if len(captures) == 1:
                dialog.reject()
            else:
                dialog.confirm.click()
        finally:
            if dialog.isVisible():
                dialog.reject()

    for _ in range(2):
        QTimer.singleShot(40, drag)
        page.manual.click()
        ready(w)
        if len(captures) == 1:
            assert w.current.paper_settings.corners is None
    assert len(captures) == 2
    assert all(changed for _, changed in captures)
    corners = w.current.paper_settings.corners
    assert all(a != b for a, b in zip(corners, FULL, strict=True))
    assert w.canvas._full.width() < 260
    w.paper_adjust.apply.click()
    entries = list(w.library.entries.values())
    assert entries[1].paper_settings.corners is None
    QTimer.singleShot(40, lambda: QApplication.activeModalWidget().restore.click())
    page.manual.click()
    ready(w)
    assert w.current.paper_settings.auto and w.current.paper_settings.corners is None
    page.cancel.click()
    ready(w)
    assert w.current.paper_settings == PaperSettings()


def test_cover_visible_and_confirmation_required(scene, monkeypatch, tmp_path):
    w, page = scene
    w.change(replace(PaperSettings(), size="A5", fit="cover", dpi=150))
    ready(w)
    assert page.warning.isVisible() and page.guide.isVisible()
    assert page.guide.crop == (874, 1240)
    prompts = []

    def decline(*args):
        prompts.append(args[2])
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", decline)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path))
    w.choose_export(False)
    w.choose_export(True, True)
    assert len(prompts) == 2 and not w.exporting and w.last_export is None
    assert all("裁剪" in s for s in prompts)
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    w.paper_adjust.apply.click()
    w.choose_export(True, True)
    wait(lambda: not w.exporting)
    with ZipFile(w.last_export.files[0]) as archive:
        assert len(archive.namelist()) == 2
        for name in archive.namelist():
            with archive.open(name) as stream, Image.open(stream) as image:
                assert image.size == (874, 1240) and image.mode == "RGB"


def test_text_presets(scene):
    w, _ = scene
    a = w.paper_adjust
    assert a.details.isHidden()
    a.enhance.click()
    ready(w)
    assert a.details.isVisible() and a.presets.currentText() == "印刷增强"
    for index in (0, 1, 2):
        a.presets.activated.emit(index)
        ready(w)
        assert a.presets.currentIndex() == index
    assert not a.colors.button(0).isEnabled()
    a.controls["sharpness"].slider.setValue(45)
    a.fine.click()
    ready(w)
    assert a.presets.currentText() == "自定义"
    w.library.items.setCurrentRow(1)
    ready(w)
    assert not a.enhance.isChecked()
    w.library.items.setCurrentRow(0)
    ready(w)
    assert w.current.paper_settings.sharpness == 45 and not a.fine.isChecked()
    a.enhance.click()
    ready(w)
    assert a.colors.button(0).isChecked() and a.colors.button(0).isEnabled()
    a.reset.click()
    ready(w)
    assert w.current.paper_settings == PaperSettings()
