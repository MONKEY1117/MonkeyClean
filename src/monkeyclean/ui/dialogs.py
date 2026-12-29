from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QVBoxLayout

from monkeyclean import APP_NAME, TAGLINE, VERSION

from .style import ASSETS, box, button, label


def about(parent) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("关于 Monkey Clean")
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(28, 22, 28, 22)
    layout.setSpacing(10)
    icon = label()
    icon.setPixmap(
        QPixmap(str(ASSETS / "monkey-512.png")).scaledToWidth(
            104, Qt.TransformationMode.SmoothTransformation
        )
    )
    for w in (
        icon,
        label(APP_NAME, "brand"),
        label(TAGLINE),
        label(f"v{VERSION}   ·   MONKEY1117", "accent"),
        label("图片仅在本机处理，无需登录或连接网络。", "small"),
        label("Qt / PySide6 / Shiboken · LGPL v3 · 详见 THIRD_PARTY_NOTICES.md", "small"),
    ):
        w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(w)
    ok = button("关闭", kind="primary")
    ok.clicked.connect(dialog.accept)
    layout.addWidget(ok)
    dialog.exec()


def preferences(parent, dark: bool, background: str) -> tuple | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("设置")
    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(24, 22, 24, 22)
    outer.setSpacing(18)
    outer.addWidget(label("工作区偏好", "heading"))
    form = QFormLayout()
    form.setSpacing(12)
    theme = QComboBox()
    theme.addItems(["浅色", "深色"])
    theme.setCurrentIndex(int(dark))
    backgrounds = ["checker", "white", "black"]
    bg = QComboBox()
    bg.addItems(["透明棋盘格", "白色", "黑色"])
    bg.setCurrentIndex(backgrounds.index(background))
    for title, combo in (("界面主题", theme), ("透明化预览背景", bg)):
        combo.setMinimumSize(210, 34)
        form.addRow(title, combo)
    outer.addLayout(form)
    outer.addWidget(label("透明化模式保留透明度，纸张净化模式输出白底图片。", "small"))
    footer, row = box(spacing=8)
    row.addStretch()
    for text, action, kind in (
        ("取消", dialog.reject, "flat"),
        ("保存设置", dialog.accept, "primary"),
    ):
        b = button(text, kind=kind)
        row.addWidget(b)
        b.clicked.connect(action)
    outer.addWidget(footer)
    if dialog.exec():
        return bool(theme.currentIndex()), backgrounds[bg.currentIndex()]
    return None
