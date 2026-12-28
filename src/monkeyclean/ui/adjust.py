"""Editing widgets translate slider actions to immutable P1 settings."""

from dataclasses import replace
from functools import partial

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QButtonGroup,
    QColorDialog,
    QGridLayout,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from monkeyclean.core.settings import SLIDERS, Mode, Settings

from .style import box, button, label, line

MODES = {
    Mode.ADAPTIVE: ("自适应去底", "适合纸面拍照、线稿和手写文字"),
    Mode.GLOBAL: ("全局阈值", "适合光照均匀的白底图片和扫描件"),
    Mode.SHADOW: ("强阴影校正", "减少局部投影和不均匀的纸张底色"),
    Mode.FAINT: ("浅色笔迹", "增强铅笔和浅色线条，可能保留纸纹"),
}
FIELDS = {
    "filter_level": ("背景过滤", "", "越高越能滤除纸纹，也可能去掉较淡的线条。"),
    "radius_percent": ("估算范围", "%", "较宽的笔画可提高范围。较小范围更能跟随光照变化。"),
    "shadow_percent": ("阴影校正", "%", "提高强度以减少局部阴影边缘的残留。"),
    "threshold": ("亮度阈值", "", "亮于阈值的区域透明。调低可去除较深的纸张底色。"),
    "transition": ("过渡宽度", "", "增加半透明过渡的亮度范围，减少锯齿。"),
    "density": ("笔迹浓度", "%", "调高可使笔迹更不透明。"),
    "thickness": ("线条粗细", " px", "正值加粗，负值变细。过细的线条可能消失。"),
    "softness": ("边缘柔和", "", "适当柔化边缘，过高可能模糊细节。"),
}


class Parameter(QWidget):
    changed = Signal(int)

    def __init__(self, key: str):
        super().__init__()
        name, unit, tip = FIELDS[key]
        self.setToolTip(tip)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        head, row = box(spacing=3)
        row.addWidget(label(name))
        row.addStretch()
        restore = button(icon="reset", tip=f"恢复{name}默认值", kind="mini", height=24)
        restore.setIconSize(restore.iconSize() * 0.8)
        row.addWidget(restore)
        self.spin = QSpinBox()
        self.spin.setKeyboardTracking(False)
        self.spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.spin.setFixedSize(62, 25)
        self.spin.setSuffix(unit)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setFixedHeight(21)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        for control in (self.spin, self.slider):
            control.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            control.installEventFilter(self)
            control.setAccessibleName(name)
            control.setRange(SLIDERS[key].low, SLIDERS[key].high)
        self.spin.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(self.spin.setValue)
        self.slider.valueChanged.connect(self.changed)
        restore.clicked.connect(lambda: self.slider.setValue(getattr(Settings(), key)))
        row.addWidget(self.spin)
        layout.addWidget(head)
        layout.addWidget(self.slider)

    def eventFilter(self, obj, event):
        # Scrolling the narrow inspector must not change values under the pointer.
        if event.type() == QEvent.Type.Wheel and not obj.hasFocus():
            event.ignore()
            return True
        return super().eventFilter(obj, event)


class Adjustments(QWidget):
    changed = Signal(object)
    applyAll = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        header, row = box(margin=(18, 11, 10, 9))
        row.addWidget(label("参数调整", "heading"))
        row.addStretch()
        self.reset = button("重置", "reset", "恢复当前图片的默认参数", height=30)
        self.reset.clicked.connect(lambda: self.changed.emit(Settings()))
        row.addWidget(self.reset)
        outer.addWidget(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body, layout = box(True, 7, (18, 2, 18, 10), "settingsBody")
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)
        self.modes = QButtonGroup(self)
        grid = QGridLayout()
        grid.setSpacing(7)
        for i, (mode, (name, tip)) in enumerate(MODES.items()):
            b = button(name, mode.value, tip, "mode", 37)
            b.setCheckable(True)
            self.modes.addButton(b, i)
            b.clicked.connect(partial(self.change, "mode", mode))
            grid.addWidget(b, i // 2, i % 2)
        layout.addLayout(grid)
        self.description = label("", "small")
        layout.addWidget(self.description)
        self.controls = {}
        for key in FIELDS:
            if key in ("filter_level", "density"):
                layout.addSpacing(3)
                layout.addWidget(line())
                layout.addSpacing(3)
                layout.addWidget(
                    label("背景去除" if key == "filter_level" else "笔迹调整", "heading")
                )
            ctrl = Parameter(key)
            ctrl.changed.connect(partial(self.change, key))
            self.controls[key] = ctrl
            layout.addWidget(ctrl)
        layout.addWidget(label("笔迹颜色"))
        colors, row = box(spacing=5)
        self.colors = QButtonGroup(self)
        for idx, text in enumerate(("原色", "纯黑", "深灰", "自定义")):
            b = button(text, kind="mode", height=31)
            b.setCheckable(True)
            self.colors.addButton(b, idx)
            b.clicked.connect(partial(self.color, idx))
            row.addWidget(b, 1)
        layout.addWidget(colors)
        layout.addStretch()
        outer.addWidget(line())
        foot, row = box(margin=(16, 10, 16, 10))
        self.apply = button(
            "应用到全部图片", "stack", "用当前参数替换所有已导入图片的参数", "outline", 36
        )
        self.apply.clicked.connect(self.applyAll.emit)
        row.addWidget(self.apply)
        outer.addWidget(foot)
        self.sync(Settings())

    def sync(self, settings: Settings) -> None:
        self.current = settings
        self.modes.button(list(Mode).index(settings.mode)).setChecked(True)
        self.description.setText(MODES[settings.mode][1])
        for key, ctrl in self.controls.items():
            ctrl.blockSignals(True)
            ctrl.slider.setValue(getattr(settings, key))
            ctrl.setVisible(key in settings.active_fields())
            ctrl.blockSignals(False)
        selected = (
            0 if settings.keep_color else {(0, 0, 0): 1, (64, 64, 64): 2}.get(settings.color, 3)
        )
        self.colors.button(selected).setChecked(True)
        custom = self.colors.button(3)
        color = QColor(*settings.color)
        custom.setStyleSheet(f"border-bottom: 4px solid {color.name()};" if selected == 3 else "")
        custom.setToolTip(f"选择 RGB 颜色  {color.name()}")

    def change(self, key: str, value: object, *_) -> None:
        self.changed.emit(replace(self.current, **{key: value}))

    def color(self, index: int, *_) -> None:
        values = [self.current.color, (0, 0, 0), (64, 64, 64)]
        if index == 3:
            choice = QColorDialog.getColor(QColor(*self.current.color), self, "自定义笔迹颜色")
            if not choice.isValid():
                self.sync(self.current)
                return
            values.append(choice.getRgb()[:3])
        self.changed.emit(replace(self.current, keep_color=index == 0, color=values[index]))
