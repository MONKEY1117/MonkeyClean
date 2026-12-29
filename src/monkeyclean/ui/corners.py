"""Qt page outline editor and projected crop guide. No file I/O or full-size warps."""

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from monkeyclean.core.layout import output_size, valid_quad

from .style import box, button, label

FULL = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))


def _points(rect, corners):
    return QPolygonF(
        [QPointF(rect.x() + x * rect.width(), rect.y() + y * rect.height()) for x, y in corners]
    )


def _fit(widget, wh, margin=18):
    w, h = wh
    scale = min(max(1, widget.width() - 2 * margin) / w, max(1, widget.height() - 2 * margin) / h)
    rect = QRectF(0, 0, w * scale, h * scale)
    rect.moveCenter(QRectF(widget.rect()).center())
    return rect


def _shade(painter, rect, polygon):
    mask = QPainterPath()
    mask.addRect(rect)
    mask.addPolygon(polygon)
    painter.fillPath(mask, QColor(9, 20, 36, 162))
    painter.setPen(QPen(QColor("#368cf5"), 2))
    painter.drawPolygon(polygon)


class Handles(QWidget):
    moved = Signal(object)

    def __init__(self, image, corners):
        super().__init__()
        self.image = (
            image.scaled(
                1350,
                1350,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            if max(image.width(), image.height()) > 1350
            else image
        )
        self.corners = corners
        self.active = None
        self.setMouseTracking(True)
        self.setMinimumSize(195, 190)
        self.setAccessibleName("拖动蓝色角点贴合纸张边缘")

    def frame(self):
        return _fit(self, (self.image.width(), self.image.height()), 24)

    def points(self):
        return _points(self.frame(), self.corners)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHints(
                QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing
            )
            painter.drawImage(self.frame(), self.image)
            pts = self.points()
            _shade(painter, self.frame(), pts)
            painter.setPen(QPen(Qt.GlobalColor.white, 2))
            painter.setBrush(QColor("#1976e7"))
            for index, pt in enumerate(pts):
                painter.drawEllipse(pt, 10, 10)
                painter.drawText(
                    QRectF(pt.x() - 10, pt.y() - 10, 20, 20),
                    Qt.AlignmentFlag.AlignCenter,
                    str(index + 1),
                )

    def _pick(self, pos):
        distance, i = min(((pt - pos).manhattanLength(), i) for i, pt in enumerate(self.points()))
        return i if distance <= 24 else None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.active = self._pick(event.position())

    def mouseMoveEvent(self, event):
        if self.active is None:
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if self._pick(event.position()) is not None
                else Qt.CursorShape.ArrowCursor
            )
            return
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        rect = self.frame()
        point = event.position() - rect.topLeft()
        updated = list(self.corners)
        updated[self.active] = (
            min(1.0, max(0.0, point.x() / rect.width())),
            min(1.0, max(0.0, point.y() / rect.height())),
        )
        if valid_quad(tuple(updated)):
            self.corners = tuple(updated)
            self.update()
            self.moved.emit(self.corners)

    def mouseReleaseEvent(self, event):
        if self.active is not None:
            self.mouseMoveEvent(event)
        self.active = None
        self.setCursor(Qt.CursorShape.ArrowCursor)


class Projection(QWidget):
    """Reproject just the painted viewport. The export algorithm uses the original file."""

    def __init__(self):
        super().__init__()
        self.image = None
        self.setMinimumHeight(132)
        self.setAccessibleName("矫正预览，蓝框内为保留区域")

    def configure(self, image, wh, params, quad):
        self.image = image
        self.quad = quad or FULL
        self.rotation = params.rotation // 90
        self.natural = output_size(wh, replace(params, size="Original"), quad)
        self.crop = None
        if params.size != "Original" and params.fit == "cover":
            self.crop = output_size(wh, params, quad)
        self.update()

    def paintEvent(self, event):
        if self.image is None:
            return
        rect = _fit(self, self.natural, 8)
        original = _points(QRectF(self.image.rect()), self.quad)
        dest = _points(rect, FULL[self.rotation :] + FULL[: self.rotation])
        transform = QTransform()
        if not QTransform.quadToQuad(original, dest, transform):
            return
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.save()
            p.setClipRect(rect)
            p.setWorldTransform(transform)
            p.drawImage(0, 0, self.image)
            p.restore()
            if self.crop:
                w, h = self.crop
                scale = min(rect.width() / w, rect.height() / h)
                frame = QRectF(0, 0, w * scale, h * scale)
                frame.moveCenter(rect.center())
                _shade(p, rect, _points(frame, FULL))


class CornerDialog(QDialog):
    def __init__(self, parent, image, wh, params, quad):
        super().__init__(parent)
        self.setWindowTitle("手动四角调整")
        area = parent.screen().availableGeometry()
        self.resize(min(1000, area.width() - 40), min(712, area.height() - 72))
        body = QVBoxLayout(self)
        body.setContentsMargins(20, 16, 20, 18)
        body.setSpacing(12)
        body.addWidget(label("将蓝色角点拖到纸张四角", "heading"))
        body.addWidget(
            label("左侧调整取景范围，右侧实时查看矫正后的版面。确认后再净化纸面。", "small")
        )
        frame, row = box(spacing=12)
        body.addWidget(frame, 1)
        source, left = box(True, 0, (4, 9, 4, 4), "work")
        result, right = box(True, 0, (12, 9, 12, 10), "work")
        row.addWidget(source, 6)
        row.addWidget(result, 4)
        self.editor = Handles(image, quad or FULL)
        self.projected = Projection()
        left.addWidget(label("    原始照片", "accent"))
        left.addWidget(self.editor, 1)
        title = "矫正预览"
        if params.fit == "cover" and params.size != "Original":
            title += "  ·  蓝框外将裁剪"
        right.addWidget(label(title, "accent"))
        right.addWidget(self.projected, 1)
        self.editor.moved.connect(
            lambda points: self.projected.configure(image, wh, params, points)
        )
        self.editor.moved.emit(self.editor.corners)
        foot, controls = box(spacing=8)
        self.restore = button("恢复自动识别", kind="outline")
        self.restore.clicked.connect(lambda: self.done(2))
        controls.addWidget(self.restore)
        self.reset = button("使用整图")
        self.reset.clicked.connect(self.reset_points)
        controls.addWidget(self.reset)
        controls.addStretch()
        cancel = button("取消")
        cancel.clicked.connect(self.reject)
        controls.addWidget(cancel)
        self.confirm = button("应用四角", kind="primary")
        self.confirm.setDefault(True)
        self.confirm.clicked.connect(self.accept)
        controls.addWidget(self.confirm)
        body.addWidget(foot)

    def reset_points(self):
        self.editor.corners = FULL
        self.editor.update()
        self.editor.moved.emit(FULL)
