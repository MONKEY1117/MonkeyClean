from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QSizePolicy, QVBoxLayout, QWidget

from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Settings

from .style import box, button, glyph, label


class Entry(QWidget):
    def __init__(self, path: Path, image: QImage, width: int, height: int):
        super().__init__()
        self.path = path
        self.size_px = (width, height)
        self.settings = Settings()
        self.paper_settings = PaperSettings()
        self.view = None
        self.mode = "result"
        self.item = QListWidgetItem()
        self.item.setSizeHint(QSize(1, 80))
        self.item.setToolTip(str(path))
        from PySide6.QtWidgets import QHBoxLayout

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 3, 3, 3)
        layout.setSpacing(7)
        preview = label()
        preview.setFixedSize(48, 54)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = QPixmap.fromImage(image).scaled(
            96, 108, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        pix.setDevicePixelRatio(2)
        preview.setPixmap(pix)
        layout.addWidget(preview)
        text, col = box(True, 1)
        self.title = label()
        self.title.setToolTip(str(path))
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.state = label("待预览", "small")
        col.addWidget(self.title)
        dims = label(f"{width} × {height}", "small")
        dims.setMinimumWidth(0)
        col.addWidget(dims)
        col.addWidget(self.state)
        layout.addWidget(text, 1)
        self.remove = button(icon="close", tip="从列表移除", kind="mini", height=22)
        self.remove.setIcon(glyph("close", "#8191a7"))
        layout.addWidget(self.remove)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.title.setText(
            self.title.fontMetrics().elidedText(
                self.path.name, Qt.TextElideMode.ElideMiddle, self.title.width() - 2
            )
        )

    def status(self, value: str) -> None:
        self.state.setText(value)
        role = {"已就绪": "success", "处理中": "accent", "预览失败": "failure"}.get(value, "small")
        self.state.setProperty("role", role)
        self.state.style().unpolish(self.state)
        self.state.style().polish(self.state)


class Library(QWidget):
    selected = Signal(object)
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        top, row = box(spacing=8, margin=(17, 15, 14, 13))
        row.addWidget(label("图片列表", "heading"))
        self.count = label("0", "count")
        row.addWidget(self.count)
        row.addStretch()
        layout.addWidget(top)
        self.items = QListWidget()
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.items.currentItemChanged.connect(self._select)
        self.entries = {}
        layout.addWidget(self.items, 1)
        self.empty, col = box(True, 6)
        col.addStretch()
        icon = label()
        icon.setPixmap(glyph("image", "#a1b1c5", 32).pixmap(32, 32))
        for w in (icon, label("暂无图片", "small")):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(w)
        col.addStretch()
        layout.addWidget(self.empty, 1)
        self._refresh()

    def _select(self, item, previous):
        self.selected.emit(self.items.itemWidget(item) if item else None)

    def _refresh(self):
        self.count.setText(str(len(self.entries)))
        self.empty.setVisible(not self.entries)
        self.items.setVisible(bool(self.entries))
        self.changed.emit()

    def add(self, path: Path, thumb: QImage, w: int, h: int) -> bool:
        if path in self.entries:
            return False
        entry = Entry(path, thumb, w, h)
        self.entries[path] = entry
        self.items.addItem(entry.item)
        self.items.setItemWidget(entry.item, entry)
        entry.remove.clicked.connect(lambda: self.remove(path))
        self._refresh()
        if len(self.entries) == 1:
            self.items.setCurrentRow(0)
        return True

    def remove(self, path: Path) -> None:
        entry = self.entries.pop(path, None)
        if entry:
            self.items.takeItem(self.items.row(entry.item))
            self._refresh()
            if self.items.currentRow() < 0 and self.entries:
                self.items.setCurrentRow(0)

    def clear(self):
        self.entries.clear()
        self.items.clear()
        self._refresh()

    def step(self, delta: int):
        target = self.items.currentRow() + delta
        if 0 <= target < self.items.count():
            self.items.setCurrentRow(target)
