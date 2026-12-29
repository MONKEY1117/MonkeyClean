"""Local preview surface. Backdrops and comparison controls exist only at paint time."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from monkeyclean import TAGLINE_EN

ViewState = tuple[bool, float, float, float, float]
ASSETS = Path(__file__).resolve().parents[1] / "assets"


def _checker() -> QBrush:
    """An opaque repeating tile. It is never composited into the image buffer."""
    tile = QPixmap(24, 24)
    tile.fill(Qt.GlobalColor.white)
    with QPainter(tile) as painter:
        for n in (0, 12):
            painter.fillRect(n, n, 12, 12, QColor("#e6e9ef"))
    return QBrush(tile)


class Canvas(QWidget):
    """Pan, inspect and compare straight-alpha previews with a shared image transform."""

    importRequested = Signal()
    zoomChanged = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAccessibleName("图片预览")
        self._original = QImage()
        self._result = QImage()
        self._scaled: dict[int, QImage] = {}
        self._full = QSize(0, 0)
        self._dimensions = {}
        self._background = "checker"
        self._mode = "result"
        self._zoom = 1.0
        self._auto_fit = True
        self._center = QPointF(0.5, 0.5)
        self._split = 0.5
        self._drag = ""
        self._last = QPointF()
        self._drop = False
        self._checker = _checker()
        self._mascot = QPixmap(str(ASSETS / "monkey-512.png"))
        self._title = QLabel(TAGLINE_EN, self)
        self._hint = QLabel("拖放图片或文件夹到这里", self)
        self._formats = QLabel("PNG  ·  JPG  ·  JPEG  ·  WEBP  ·  BMP", self)
        self._labels = (self._title, self._hint, self._formats)
        for label in self._labels:
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._open = QPushButton("选择图片", self)
        self._open.setObjectName("canvasImport")
        self._open.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open.setToolTip("导入一张或多张图片  Ctrl+O")
        self._open.clicked.connect(self.importRequested)
        self.set_dark(False)
        self._layout_empty()

    def set_dark(self, dark: bool) -> None:
        self._dark = dark
        foreground, secondary = ("#f2f6ff", "#a6b6cf") if dark else ("#202936", "#66758c")
        self._open.setStyleSheet("""
            QPushButton#canvasImport {
                background: #2479e6; color: white; border: 0; border-radius: 9px;
                font-size: 14px; font-weight: 600; padding: 0;
            }
            QPushButton#canvasImport:hover { background: #166cd8; }
            QPushButton#canvasImport:pressed { background: #1158bc; }
            QPushButton#canvasImport:focus { border: 2px solid #93c8ff; }
        """)
        styles = [
            (foreground, 20, 600),
            (foreground, 14, 400),
            (secondary, 12, 400),
        ]
        for label, (color, size, weight) in zip(self._labels, styles, strict=True):
            label.setStyleSheet(
                f"background: transparent; color:{color}; border:0; padding:0;"
                f"font-size:{size}px; font-weight:{weight};"
            )
        self._title.setStyleSheet(self._title.styleSheet() + 'font-family:"Segoe UI";')
        self.update()

    def set_drag_active(self, active: bool) -> None:
        """Highlight the drop zone while the main window accepts incoming files."""
        self._drop = active
        self.update()

    def set_images(
        self,
        original: QImage | None,
        result: QImage | None,
        full_size: tuple[int, int] | None = None,
        *,
        original_size: tuple[int, int] | None = None,
    ) -> None:
        """Show matching previews. full_size is the original width and height in pixels."""
        a = original if original is not None else QImage()
        b = result if result is not None else QImage()
        if original_size is None and not a.isNull() and not b.isNull() and a.size() != b.size():
            raise ValueError("Both previews must have the same size")
        size = a.size() if not a.isNull() else b.size()
        if full_size is not None and not size.isEmpty():
            size = QSize(*full_size)
            if size.isEmpty():
                raise ValueError("Expected positive full image dimensions")
        self._dimensions = {}
        if original_size is not None:
            self._dimensions = {"original": QSize(*original_size), "result": size}
            size = self._dimensions.get(self._mode, size)
        changed = self._full != size
        # Interpolate premultiplied channels to avoid halos from hidden RGB.
        fmt = QImage.Format.Format_ARGB32_Premultiplied
        self._original = a.convertToFormat(fmt)
        self._result = b.convertToFormat(fmt)
        self._scaled.clear()
        self._full = size
        if changed:
            self.reset_view()
            self._layout_empty()
            self._cursor()
        self.update()

    @property
    def zoom(self) -> float:
        return self._zoom

    def view_state(self) -> ViewState:
        """Return a resolution-independent pan position and split ratio for this item."""
        return self._auto_fit, self.zoom, self._center.x(), self._center.y(), self._split

    def restore_view(self, state: ViewState) -> None:
        auto, zoom, x, y, split = state
        self._split = split
        if auto:
            self.fit()
        else:
            self._auto_fit = False
            self._center = QPointF(x, y)
            self._set_zoom(zoom)

    def reset_view(self) -> None:
        self._split = 0.5
        self._drag = ""
        self.fit()

    def set_mode(self, mode: str) -> None:
        if mode not in ("original", "result", "split"):
            raise ValueError(mode)
        self._mode = mode
        if self._dimensions and self._full != self._dimensions[mode]:
            self._full = self._dimensions[mode]
            self.fit()
        self._drag = ""
        self._cursor()
        self.update()

    def set_background(self, background: str) -> None:
        if background not in ("checker", "white", "black"):
            raise ValueError(background)
        self._background = background
        self.update()

    def _set_zoom(self, zoom: float) -> None:
        if self._zoom != zoom:
            self._zoom = zoom
            self.zoomChanged.emit(zoom)
        self.update()

    def _fit_zoom(self) -> float:
        if self._full.isEmpty():
            return 1
        return min(
            32.0,
            self.devicePixelRatioF()
            * min(
                max(1, self.width() - 44) / self._full.width(),
                max(1, self.height() - 44) / self._full.height(),
            ),
        )

    def fit(self) -> None:
        self._auto_fit = True
        self._center = QPointF(0.5, 0.5)
        self._set_zoom(self._fit_zoom())

    def actual(self) -> None:
        """Display one source pixel per physical display pixel."""
        if not self._full.isEmpty():
            self._auto_fit = False
            self._set_zoom(1.0)

    def zoom_by(self, factor: float) -> None:
        self._scale(factor, QRectF(self.rect()).center())

    def _scale(self, factor: float, anchor: QPointF) -> None:
        if self._full.isEmpty() or factor <= 0:
            return
        self._auto_fit = False
        old = self.zoom
        new = min(32.0, max(min(self._fit_zoom(), 0.01), old * factor))
        # Keep the image pixel directly beneath the pointer stationary.
        delta = (anchor - QRectF(self.rect()).center()) * (new / old - 1.0)
        self._pan(-delta, new)
        self._set_zoom(new)

    def _pan(self, delta: QPointF, zoom: float) -> None:
        scale = self.devicePixelRatioF() / zoom
        x = self._center.x() - delta.x() * scale / self._full.width()
        y = self._center.y() - delta.y() * scale / self._full.height()
        self._center = QPointF(min(1.0, max(0.0, x)), min(1.0, max(0.0, y)))
        self.update()

    def _target(self) -> QRectF:
        scale = self.zoom / self.devicePixelRatioF()
        w, h = self._full.width() * scale, self._full.height() * scale
        return QRectF(
            self.width() / 2 - w * self._center.x(), self.height() / 2 - h * self._center.y(), w, h
        )

    def _visible(self) -> QRectF:
        return self._target().intersected(QRectF(self.rect()))

    def _comparing(self) -> bool:
        return self._mode == "split" and not self._original.isNull() and not self._result.isNull()

    def _divider(self) -> float:
        rect = self._visible()
        return rect.left() + rect.width() * self._split

    def _over_handle(self, point: QPointF) -> bool:
        if not self._comparing():
            return False
        rect = self._visible()
        offset = abs(point.y() - rect.center().y())
        return abs(point.x() - self._divider()) <= (18 if offset < 18 else 7) and offset <= max(
            rect.height() / 2, 18
        )

    def _cursor(self, point: QPointF | None = None) -> None:
        if self._drag == "split" or (point is not None and self._over_handle(point)):
            self.setCursor(Qt.CursorShape.SplitHCursor)
        elif self._drag:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._full.isEmpty():
            self.unsetCursor()
        else:
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def wheelEvent(self, event: QWheelEvent) -> None:
        ticks = event.angleDelta().y() or event.pixelDelta().y()
        if ticks and not self._full.isEmpty():
            self._scale(1.2 ** max(-12, min(12, ticks / 120)), event.position())
            event.accept()
        else:
            event.ignore()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self._full.isEmpty():
            self._last = event.position()
            self._drag = "split" if self._over_handle(self._last) else "pan"
            self._cursor()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        position = event.position()
        if self._drag == "pan":
            self._auto_fit = False
            self._pan(position - self._last, self.zoom)
            self._last = position
        elif self._drag == "split":
            rect = self._visible()
            fraction = (position.x() - rect.left()) / max(1, rect.width())
            self._split = max(0.0, min(1.0, fraction))
            self.update()
        else:
            self._cursor(position)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = ""
            self._cursor(event.position())
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._full.isEmpty():
                self.importRequested.emit()
            elif self._auto_fit:
                self.actual()
            else:
                self.fit()
        else:
            super().mouseDoubleClickEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._layout_empty()
        if self._auto_fit:
            self.fit()

    def _layout_empty(self) -> None:
        for child in (*self._labels, self._open):
            child.setVisible(self._full.isEmpty())
        if not self._full.isEmpty():
            return
        compact = self.height() < 350 or self.width() < 275
        tiny = self.width() < 248 or self.height() < 242
        self._title.setVisible(not tiny)
        self._hint.setVisible(self.width() >= 184 and self.height() >= 164)
        self._formats.setVisible(self.height() >= 290 and self.width() >= 248)
        extra = 0 if compact else 2
        foot = 30 if self._formats.isVisibleTo(self) else 0
        s = min(128, max(42, min(self.height() - 218 - extra - foot, self.width() - 100)))
        block = s + 138 + extra + foot
        top = (self.height() - block) // 2
        mid = self.width() // 2
        self._logo = QRectF(mid - s / 2, top, s, s)
        y = top + s + 12
        self._title.setGeometry(0, y, self.width(), 32)
        self._hint.setGeometry(0, y + 46 + extra, self.width(), 26)
        self._open.setGeometry(mid - 69, y + 85 + extra, 138, 40)
        self._formats.setGeometry(0, y + 135 + extra, self.width(), 22)
        if tiny:
            width = min(self.width() - 36, 138)
            text_height = 34 if self._hint.isVisibleTo(self) else 0
            s = min(max(0, self.height() - 112 - text_height), 74, self.width() - 32)
            top = max(8, (self.height() - s - text_height - 50) // 2)
            self._logo = QRectF(mid - s / 2, top, s, s)
            self._hint.setGeometry(0, top + s + 8, self.width(), 26)
            self._open.setGeometry(mid - width // 2, top + s + 12 + text_height, width, 36)
        margin = 10 if tiny else 22
        self._zone = QRectF(
            0, 0, min(540, self.width() - margin * 2), min(block + 100, self.height() - margin * 2)
        )
        self._zone.moveCenter(QRectF(self.rect()).center())

    def _paint_empty(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#405371" if self._dark else "#bfd2e9"), 1.5)
        pen.setDashPattern([4, 4])
        painter.setPen(pen)
        painter.setBrush(QColor("#1c293c" if self._dark else "#fafdff"))
        painter.drawRoundedRect(self._zone, 19, 19)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(self._logo, self._mascot, QRectF(self._mascot.rect()))

    def _paint_split(self, painter: QPainter, rect: QRectF) -> None:
        x = self._divider()
        y = rect.center().y()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#287de9"), 2))
        painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        painter.setBrush(QColor("#287de9"))
        painter.setPen(QPen(Qt.GlobalColor.white, 2))
        painter.drawEllipse(QPointF(x, y), 16, 16)
        for dx in (-1, 1):
            tip = QPointF(x + dx * 9, y)
            painter.drawLine(tip, QPointF(x + dx * 4, y - 5))
            painter.drawLine(tip, QPointF(x + dx * 4, y + 5))
        if rect.height() < 106:
            return
        font = QFont(self.font())
        font.setPixelSize(12)
        painter.setFont(font)
        # Keep page headers visible when both margins can accommodate a badge.
        outside = min(rect.left(), self.width() - rect.right()) >= 72
        for label, left, space in [
            ("原图", rect.left() + (-64 if outside else 12), x - rect.left()),
            ("结果", rect.right() + (12 if outside else -64), rect.right() - x),
        ]:
            if space < 80:
                continue
            box = QRectF(left, rect.top() + 12, 52, 26)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(21, 33, 54, 190))
            painter.drawRoundedRect(box, 7, 7)
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)

    def _display_image(self, image: QImage, target: QRectF) -> QImage:
        # Bilinear sampling can erase one-pixel lines when the image is reduced.
        # Area-resample once per visible layer and zoom. Keep no old zoom levels.
        width = max(1, round(target.width() * self.devicePixelRatioF()))
        if width >= image.width() * 0.8:
            return image
        key = image.cacheKey()
        cached = self._scaled.get(key)
        if cached is None or cached.width() != width:
            height = max(1, round(target.height() * self.devicePixelRatioF()))
            cached = image.scaled(
                width,
                height,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._scaled[key] = cached
        return cached

    def _paint_image(self, painter: QPainter) -> None:
        target = self._target()
        visible = self._visible()
        bg = self._checker if self._background == "checker" else QBrush(QColor(self._background))
        painter.fillRect(visible, bg)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        image = self._original if self._mode == "original" else self._result
        if image.isNull():
            image = self._result if self._original.isNull() else self._original
        image = self._display_image(image, target)
        # Only paint the visible subrectangle, even when zooming very large originals.
        sx, sy = image.width() / target.width(), image.height() / target.height()
        source = QRectF(
            (visible.x() - target.x()) * sx,
            (visible.y() - target.y()) * sy,
            visible.width() * sx,
            visible.height() * sy,
        )
        if not self._comparing():
            painter.drawImage(visible, image, source)
            return
        x = self._divider()
        for frame, x1, x2 in (
            (self._display_image(self._original, target), visible.left(), x),
            (image, x, visible.right()),
        ):
            painter.save()
            painter.setClipRect(QRectF(x1, visible.top(), x2 - x1, visible.height()))
            painter.drawImage(visible, frame, source)
            painter.restore()
        self._paint_split(painter, visible)

    def paintEvent(self, event: QPaintEvent) -> None:
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor("#151e2b" if self._dark else "#f3f6fa"))
            if self._full.isEmpty():
                self._paint_empty(painter)
            else:
                self._paint_image(painter)
            if self._drop:
                painter.setPen(QPen(QColor("#368cf5"), 2))
                painter.setBrush(QColor(54, 140, 245, 30))
                painter.drawRoundedRect(self.rect().adjusted(4, 4, -4, -4), 10, 10)
