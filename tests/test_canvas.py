"""Qt canvas interaction, display-only transparency and packaged artwork checks."""

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QWheelEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QPushButton

from monkeyclean.ui.canvas import ASSETS, Canvas


@pytest.fixture
def canvas(qapp):
    widget = Canvas()
    widget.resize(480, 360)
    widget.show()
    qapp.processEvents()
    yield widget
    widget.close()


def _frame(color):
    frame = QImage(256, 192, QImage.Format.Format_RGBA8888)
    frame.fill(QColor(color))
    return frame


def _sample(canvas, x, y):
    image = canvas.grab().toImage()
    return image.pixelColor(
        round(x * image.devicePixelRatio()), round(y * image.devicePixelRatio())
    )


def test_icons(qapp):
    sizes = {16, 24, 32, 48, 64, 128, 256}
    with Image.open(ASSETS / "monkey.ico") as icon:
        assert icon.ico.sizes() == {(n, n) for n in sizes}
        for s in sizes:
            assert icon.ico.getimage((s, s)).getpixel((0, 0))[3] == 0
    for n in (512, 1024):
        image = QImage(str(ASSETS / f"monkey-{n}.png"))
        assert image.width() == image.height() == n
        assert image.hasAlphaChannel() and image.pixelColor(0, 0).alpha() == 0


def test_empty_and_import(canvas):
    trigger = QSignalSpy(canvas.importRequested)
    button = canvas.findChild(QPushButton, "canvasImport")
    for size in [(228, 210), (340, 316), (700, 520)]:
        canvas.resize(*size)
        assert button.isVisible() and canvas.rect().contains(button.geometry())
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert trigger.count() == 1
    canvas.set_images(_frame("red"), None)
    assert not button.isVisible()
    canvas.set_images(None, None)
    assert button.isVisible()
    light = _sample(canvas, 4, 4)
    canvas.set_dark(True)
    assert _sample(canvas, 4, 4).lightness() < light.lightness()


def test_preview_alpha_and_color(canvas):
    image = _frame(QColor(255, 0, 0, 128))
    before = image.copy()
    canvas.set_images(_frame("blue"), image)
    canvas.set_background("black")
    assert _sample(canvas, 240, 180) == QColor(128, 0, 0)
    canvas.set_background("white")
    assert _sample(canvas, 240, 180) == QColor(255, 127, 127)
    canvas.set_background("checker")
    assert _sample(canvas, 246, 186) != _sample(canvas, 258, 186)
    canvas.set_mode("original")
    assert _sample(canvas, 240, 180) == QColor("blue")
    assert image == before


def test_split_pan_restore(canvas):
    canvas.set_images(_frame("red"), _frame("blue"))
    canvas.set_mode("split")
    assert _sample(canvas, 188, 180) == QColor("red")
    assert _sample(canvas, 294, 180) == QColor("blue")
    left = Qt.MouseButton.LeftButton
    QTest.mousePress(canvas, left, pos=QPoint(240, 180))
    QTest.mouseMove(canvas, QPoint(352, 180))
    QTest.mouseRelease(canvas, left, pos=QPoint(352, 180))
    assert _sample(canvas, 294, 180) == QColor("red")
    QTest.mousePress(canvas, left, pos=QPoint(170, 130))
    QTest.mouseMove(canvas, QPoint(202, 96))
    QTest.mouseRelease(canvas, left, pos=QPoint(202, 96))
    state = canvas.view_state()
    assert state[2] < 0.5 < state[3] and state[4] > 0.7
    canvas.set_images(_frame("red"), _frame("green"))
    assert canvas.view_state() == state
    canvas.reset_view()
    assert canvas.view_state()[2:] == (0.5, 0.5, 0.5)
    canvas.restore_view(state)
    assert canvas.view_state() == state


def test_fit_wheel_and_actual(qapp, canvas):
    spy = QSignalSpy(canvas.zoomChanged)
    canvas.set_images(_frame("white"), None, (4000, 3000))
    assert 0 < canvas.zoom < 1
    canvas.actual()
    assert canvas.zoom == 1
    wheel = QWheelEvent(
        QPointF(300, 180),
        QPointF(300, 180),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    qapp.sendEvent(canvas, wheel)
    assert canvas.zoom == pytest.approx(1.2)
    assert canvas.view_state()[2] > 0.5
    canvas.zoom_by(0.5)
    assert canvas.zoom == pytest.approx(0.6)
    canvas.fit()
    first = canvas.zoom
    canvas.resize(340, 240)
    assert canvas.zoom < first
    assert spy.count() >= 6


def test_fit_keeps_single_pixel_lines(canvas):
    # A simple bilinear sample at this zoom misses two thirds of the vertical lines.
    from PySide6.QtGui import QPainter

    image = QImage(2400, 1800, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    with QPainter(image) as painter:
        for x in range(0, 2400, 20):
            painter.drawLine(x, 0, x, 1799)
    canvas.resize(444, 344)
    canvas.set_images(image, image)
    preview = canvas.grab().toImage()
    row = preview.height() // 2
    ink = [preview.pixelColor(x, row).red() < 228 for x in range(preview.width())]
    runs = sum(ink[i] and not ink[i - 1] for i in range(1, len(ink)))
    assert runs == 120
