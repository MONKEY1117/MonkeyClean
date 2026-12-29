"""Collapsible per-page controls and explicit crop feedback."""

from dataclasses import replace

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from monkeyclean.core.layout import SIZES, output_size

from .corners import CornerDialog, Projection
from .style import box, button, label


class PageControls(QWidget):
    changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.image = QImage()
        self.original = None
        self.quad = None
        self.syncing = False
        self.detected = False
        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)
        self.toggle = button("纸张矫正与尺寸  ▾", "paper", "展开或收起页面设置", "mode", 34)
        self.toggle.setCheckable(True)
        layout.addWidget(self.toggle)
        self.extra, body = box(True, 7)
        layout.addWidget(self.extra)
        self.extra.hide()
        self.toggle.toggled.connect(self.extra.setVisible)
        self.toggle.toggled.connect(
            lambda on: self.toggle.setText(" 纸张矫正与尺寸  " + ("▴" if on else "▾"))
        )
        self.toggle.toggled.connect(lambda _: self.describe())
        self.auto = QCheckBox("自动透视矫正")
        self.auto.clicked.connect(lambda on: self.set(auto=on, corners=None))
        self.manual = button("手动四角", kind="outline", height=30)
        self.manual.clicked.connect(self.edit)

        def row(*controls):
            widget, group = box(spacing=5)
            for item in controls:
                group.addWidget(item)
            body.addWidget(widget)

        row(self.auto, self.manual)
        self.cancel = button("取消矫正", height=27)
        self.cancel.clicked.connect(lambda: self.set(auto=False, corners=None))
        self.rotate = button("顺时针 90°", kind="mode", height=29)
        self.rotate.clicked.connect(lambda: self.set(rotation=(self.params.rotation + 90) % 360))
        self.angle = label("0°", "small")
        row(self.angle, self.rotate, self.cancel)
        self.size_box = QComboBox()
        self.size_box.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.size_box.setMinimumContentsLength(8)
        self.size_box.addItem("原始尺寸", "Original")
        for key, (w, h) in SIZES.items():
            self.size_box.addItem(key, key)
            self.size_box.setItemData(
                self.size_box.count() - 1, f"{w} × {h} mm", Qt.ItemDataRole.ToolTipRole
            )
        self.size_box.addItem("自定义尺寸", "Custom")
        self.size_box.currentIndexChanged.connect(
            lambda: self.set(size=self.size_box.currentData())
        )
        self.a4 = button("A4 推荐", tip="A4 纵向 · 300 DPI · 强制拉伸", kind="outline", height=30)
        self.a4.clicked.connect(
            lambda: self.set(size="A4", landscape=False, dpi=300, fit="stretch")
        )
        row(self.size_box, self.a4)
        self.mm = label("", "small")
        body.addWidget(self.mm)
        self.custom, dims = box(spacing=4)
        self.width_mm = QDoubleSpinBox()
        self.height_mm = QDoubleSpinBox()
        for key, control in (("width_mm", self.width_mm), ("height_mm", self.height_mm)):
            control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            control.setRange(10, 1200)
            control.setDecimals(1)
            control.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            control.setKeyboardTracking(False)
            control.setSuffix(" mm")
            control.setAccessibleName("纸张边长 " + key)
            control.valueChanged.connect(lambda v, k=key: self.set(**{k: v}))
            dims.addWidget(control, 1)
            if key == "width_mm":
                dims.addWidget(label("×"))
        body.addWidget(self.custom)
        self.landscape = QCheckBox("横向")
        self.landscape.clicked.connect(lambda on: self.set(landscape=on))
        self.presets = QComboBox()
        for n in (150, 200, 300, 600):
            self.presets.addItem(f"{n} DPI", n)
        self.presets.addItem("自定义", None)
        self.presets.activated.connect(self.choose_dpi)
        self.dpi = QSpinBox()
        self.dpi.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.dpi.setSuffix(" DPI")
        self.dpi.setRange(36, 1200)
        self.dpi.setKeyboardTracking(False)
        self.dpi.setAccessibleName("自定义 DPI")
        self.dpi.valueChanged.connect(lambda v: self.set(dpi=v))
        row(self.landscape, self.presets)
        body.addWidget(self.dpi)
        self.fit = QComboBox()
        for text, code in (
            ("强制拉伸", "stretch"),
            ("等比例补白", "contain"),
            ("等比例裁剪", "cover"),
        ):
            self.fit.addItem(text, code)
        self.fit.currentIndexChanged.connect(lambda: self.set(fit=self.fit.currentData()))
        row(label("尺寸适配"), self.fit)
        self.warning = label("蓝框内保留，框外将被裁掉", "failure")
        self.guide = Projection()
        body.addWidget(self.warning)
        body.addWidget(self.guide)
        self.status = label("", "small")
        self.status.setWordWrap(True)
        self.pixels = label("", "accent")
        self.pixels.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addWidget(self.pixels)
        for widget in (
            self.size_box,
            self.width_mm,
            self.height_mm,
            self.dpi,
            self.presets,
            self.fit,
        ):
            widget.installEventFilter(self)
            widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            widget.setMinimumHeight(28)
            widget.setMinimumWidth(0)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Wheel and not obj.hasFocus():
            event.ignore()
            return True
        return super().eventFilter(obj, event)

    def choose_dpi(self, index):
        value = self.presets.itemData(index)
        if value is None:
            self.dpi.show()
            self.dpi.setFocus()
            self.dpi.selectAll()
        else:
            self.dpi.hide()
            self.set(dpi=value)

    def set(self, **updates):
        if not self.syncing:
            self.changed.emit(replace(self.params, **updates))

    def begin(self, original):
        self.original = original
        self.image = QImage()
        self.quad = None
        self.guide.image = None
        self.detected = False
        self.manual.setEnabled(False)
        self.guide.hide()
        self.status.hide()
        self.pixels.hide()

    def preview(self, image, quad):
        self.image = image
        self.manual.setEnabled(not image.isNull())
        self.quad = quad
        self.detected = True
        self.describe()

    def edit(self):
        if self.image.isNull():
            return
        dialog = CornerDialog(
            self, self.image, self.original, self.params, self.params.corners or self.quad
        )
        choice = dialog.exec()
        if choice == 1:
            self.set(auto=False, corners=dialog.editor.corners)
        elif choice == 2:
            self.set(auto=True, corners=None)
        dialog.deleteLater()

    def sync(self, s):
        self.syncing = True
        self.params = s
        self.auto.setChecked(s.auto)
        self.angle.setText(f"{s.rotation}°")
        self.cancel.setEnabled(s.auto or s.corners is not None)
        self.size_box.setCurrentIndex(self.size_box.findData(s.size))
        self.custom.setVisible(s.size == "Custom")
        self.mm.setVisible(s.size in SIZES)
        if s.size in SIZES:
            w, h = SIZES[s.size]
            if s.landscape:
                w, h = h, w
            self.mm.setText(f"纸张规格    {w} × {h} mm")
        self.width_mm.setValue(s.width_mm)
        self.height_mm.setValue(s.height_mm)
        self.landscape.setChecked(s.landscape)
        self.dpi.setValue(s.dpi)
        index = self.presets.findData(s.dpi)
        self.presets.setCurrentIndex(index if index >= 0 else self.presets.count() - 1)
        self.dpi.setVisible(index < 0)
        self.fit.setCurrentIndex(self.fit.findData(s.fit))
        for item in (self.landscape, self.fit):
            item.setEnabled(s.size != "Original")
        self.syncing = False
        self.describe()

    def describe(self):
        s = self.params
        cover = s.size != "Original" and s.fit == "cover"
        self.warning.setVisible(cover)
        self.guide.hide()
        if self.original is None:
            return
        msg = ""
        if s.corners is not None:
            msg = "已使用手动四角"
        elif s.auto:
            msg = (
                ("已自动识别纸张四角" if self.quad else "未可靠识别，保留整图。请手动调整四角。")
                if self.detected
                else "正在识别纸张…"
            )
        if cover and not self.toggle.isChecked():
            msg += "  已启用裁剪，展开查看范围。"
        self.status.setText(msg.strip())
        self.status.setVisible(bool(msg))
        try:
            self.manual.setEnabled(not self.image.isNull())
            w, h = output_size(self.original, s, self.quad if s.auto else None)
            suffix = f"  ·  {s.dpi} DPI"
            if s.size != "Original":
                suffix += "  ·  " + ("横向" if s.landscape else "纵向")
            self.pixels.setText(f"{w} × {h} px" + suffix)
            if cover and not self.image.isNull():
                self.guide.configure(
                    self.image, self.original, s, s.corners or (self.quad if s.auto else None)
                )
                self.guide.show()
        except ValueError as exc:
            self.manual.setEnabled(False)
            self.pixels.setText(str(exc))
        self.pixels.show()
