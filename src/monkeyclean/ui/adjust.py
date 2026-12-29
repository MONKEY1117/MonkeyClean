"""Editing widgets translate slider actions to immutable per-image settings."""

from dataclasses import replace
from functools import partial

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QGridLayout,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from monkeyclean.core.clarity import PRESETS
from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import SLIDERS, Mode, Settings, Slider

from .page_controls import PageControls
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


PAPER_FIELDS = {
    "sharpness": ("边缘锐度", "%", "增强文字边缘，出现锯齿时调低。"),
    "blackness": ("墨色加深", "%", "加深灰色笔画，字内空隙变小时调低。"),
    "denoise": ("降噪强度", "%", "减少细碎噪点，细节变淡时调低。"),
    "strength": ("净化强度", "%", "调高可进一步减少纸纹和底色。若浅色内容变淡，可适当调低。"),
    "density": ("文字浓度", "%", "调整文字和图形的深浅，100% 保持自然浓度。"),
    "protect": ("细线保护", "%", "调高可保留浅色表格和细小笔画，也可能保留部分纸纹。"),
}
PAPER_SLIDERS = {
    "sharpness": Slider(0, 100),
    "blackness": Slider(0, 100),
    "denoise": Slider(0, 100),
    "strength": Slider(0, 100),
    "density": Slider(50, 150),
    "protect": Slider(0, 100),
}


class Parameter(QWidget):
    changed = Signal(int)

    def __init__(self, key: str, *, paper: bool = False):
        super().__init__()
        name, unit, tip = (PAPER_FIELDS if paper else FIELDS)[key]
        bounds = (PAPER_SLIDERS if paper else SLIDERS)[key]
        default = getattr(PaperSettings() if paper else Settings(), key)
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
            control.setRange(bounds.low, bounds.high)
        self.spin.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(self.spin.setValue)
        self.slider.valueChanged.connect(self.changed)
        restore.clicked.connect(lambda: self.slider.setValue(default))
        row.addWidget(self.spin)
        layout.addWidget(head)
        layout.addWidget(self.slider)

    def eventFilter(self, obj, event):
        # Scrolling the narrow inspector must not change values under the pointer.
        if event.type() == QEvent.Type.Wheel and not obj.hasFocus():
            event.ignore()
            return True
        return super().eventFilter(obj, event)


class _Panel(QWidget):
    changed = Signal(object)
    applyAll = Signal()

    def __init__(self, defaults: Settings | PaperSettings):
        super().__init__()
        self.setObjectName("panel")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        header, row = box(margin=(18, 11, 10, 9))
        row.addWidget(label("参数调整", "heading"))
        row.addStretch()
        self.reset = button("重置", "reset", "恢复当前图片的默认参数", height=30)
        self.reset.clicked.connect(lambda: self.changed.emit(defaults))
        row.addWidget(self.reset)
        outer.addWidget(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body, layout = box(True, 7, (18, 2, 18, 10), "settingsBody")
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)
        self.body = layout
        outer.addWidget(line())
        foot, row = box(margin=(16, 10, 16, 10))
        self.apply = button(
            "应用到全部图片", "stack", "用当前参数替换所有已导入图片的参数", "outline", 36
        )
        self.apply.clicked.connect(self.applyAll.emit)
        row.addWidget(self.apply)
        outer.addWidget(foot)

    def _options(self, options: tuple[str, ...]) -> QButtonGroup:
        group = QButtonGroup(self)
        widget, row = box(spacing=6)
        for idx, text in enumerate(options):
            choice = button(text, kind="mode", height=34)
            choice.setCheckable(True)
            group.addButton(choice, idx)
            row.addWidget(choice, 1)
        group.button(0).setChecked(True)
        self.body.addWidget(widget)
        return group

    def change(self, key: str, value: object, *_) -> None:
        self.changed.emit(replace(self.current, **{key: value}))


class Adjustments(_Panel):
    def __init__(self):
        super().__init__(Settings())
        layout = self.body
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
        layout.addWidget(label("导出格式", "heading"))
        self.formats = self._options(("透明 PNG", "PDF"))
        layout.addStretch()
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

    def color(self, index: int, *_) -> None:
        values = [self.current.color, (0, 0, 0), (64, 64, 64)]
        if index == 3:
            choice = QColorDialog.getColor(QColor(*self.current.color), self, "自定义笔迹颜色")
            if not choice.isValid():
                self.sync(self.current)
                return
            values.append(choice.getRgb()[:3])
        self.changed.emit(replace(self.current, keep_color=index == 0, color=values[index]))


class PaperAdjustments(_Panel):
    """Document settings follow each image. Output format is a session choice."""

    def __init__(self):
        super().__init__(PaperSettings())
        layout = self.body
        self.controls = {}
        self.page = PageControls()
        self.page.changed.connect(self.changed)
        layout.addWidget(self.page)
        layout.addWidget(label("纸面与阴影", "heading"))
        for key in ("strength", "density", "protect"):
            if key == "density":
                self._hint("自动校正阴影和偏色，提亮纸面。")
                self._section("文字与线条")
            ctrl = Parameter(key, paper=True)
            ctrl.changed.connect(partial(self.change, key))
            self.controls[key] = ctrl
            layout.addWidget(ctrl)
        self._hint("浅色横线变淡时，可提高细线保护。")
        self.enhance = QCheckBox("文字清晰度增强")
        self.enhance.clicked[bool].connect(partial(self.change, "enhance"))
        layout.addWidget(self.enhance)
        self.details, area = box(True, 6)
        self.presets = QComboBox()
        self.presets.addItems([*PRESETS, "自定义"])
        self.presets.model().item(len(PRESETS)).setEnabled(False)
        self.presets.activated.connect(self.apply_preset)
        area.addWidget(self.presets)
        for key in ("sharpness", "blackness", "denoise"):
            ctrl = Parameter(key, paper=True)
            ctrl.changed.connect(partial(self.change, key))
            self.controls[key] = ctrl
            area.addWidget(ctrl)
        self.fine = QCheckBox("保护细小笔画")
        self.fine.clicked[bool].connect(partial(self.change, "fine_lines"))
        area.addWidget(self.fine)
        layout.addWidget(self.details)
        self._section("印刷颜色")
        self.colors = self._options(("保留彩色", "转为灰度"))
        self.colors.idClicked.connect(lambda i: self.change("keep_color", i == 0))
        self._section("导出格式")
        self.formats = self._options(("PNG", "JPG", "PDF"))
        self._hint("按所选尺寸导出白底文件。批量 PDF 按列表顺序合并。")
        layout.addStretch()
        self.sync(PaperSettings())

    def _section(self, title: str) -> None:
        self.body.addSpacing(4)
        self.body.addWidget(line())
        self.body.addSpacing(4)
        self.body.addWidget(label(title, "heading"))

    def _hint(self, text: str) -> None:
        hint = label(text, "small")
        hint.setWordWrap(True)
        self.body.addWidget(hint)

    def apply_preset(self, index: int) -> None:
        values = PRESETS.get(self.presets.itemText(index))
        if values:
            self.changed.emit(
                replace(self.current, **dict(zip(self.text_fields, values, strict=True)))
            )

    text_fields = ("sharpness", "blackness", "denoise", "fine_lines", "monochrome")

    def sync(self, settings: PaperSettings) -> None:
        self.enhance.setChecked(settings.enhance)
        self.details.setVisible(settings.enhance)
        self.fine.setChecked(settings.fine_lines)
        values = tuple(getattr(settings, k) for k in self.text_fields)
        self.presets.setCurrentText(next((k for k, v in PRESETS.items() if v == values), "自定义"))
        mono = settings.enhance and settings.monochrome
        for choice in self.colors.buttons():
            choice.setEnabled(not mono)
            choice.setToolTip("切换到自然增强或印刷增强可恢复彩色设置" if mono else "")
        self.current = settings
        self.page.sync(settings)
        for key, ctrl in self.controls.items():
            ctrl.blockSignals(True)
            ctrl.slider.setValue(getattr(settings, key))
            ctrl.blockSignals(False)
        self.colors.button(int(mono or not settings.keep_color)).setChecked(True)
