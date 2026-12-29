"""Small vector glyphs and scoped workspace themes."""

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

ASSETS = Path(__file__).resolve().parents[1] / "assets"

PATHS = {
    "add": "M12 4v16M4 12h16",
    "minus": "M4 12h16",
    "folder": "M3 19V5q0-1 1-1h6l2 3h8q1 0 1 1v11q0 1-1 1H4q-1 0-1-1z M3 10h18",
    "trash": "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7",
    "settings": "M10 2h4l.8 2.4 2 .9 2.4-1 "
    "2.1 3.6L19.5 10v4l1.8 2.1-2.1 3.6-2.4-1-2 .9L14 22h-4l-.8-2.4-2-.9-2.4 1-2.1-3.6"
    "L4.5 14v-4L2.7 7.9l2.1-3.6 2.4 1 2-.9Z M15.3 "
    "12a3.3 3.3 0 1 1-6.6 0 3.3 3.3 0 1 1 6.6 0",
    "info": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5m0-9v.4",
    "close": "M6 6l12 12M6 18L18 6",
    "export": "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    "stack": "M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5",
    "fit": "M3 9V4h6m6 0h6v5m0 6v5h-6m-6 0H3v-5",
    "reset": "M3 4v6h6M3 10a9 9 0 1 1 1 7",
    "cutout": "M3 8V4h4M17 4h4v4M3 16v4h4M17 20h4v-4M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "paper": "M5 3h9l5 5v13H5zM14 3v5h5M9 12h6M9 16h4",
    "adaptive": "M4 20L16 8l-3-3L1 17zM9 9l3 3M19 12v6m-3-3h6M5 2v5M2.5 4.5h5M20 2v4M18 4h4",
    "global": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 3v18M15 7v10M18 10v4",
    "shadow": "M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v3"
    "m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2",
    "faint": "M4 15L16 3q1-1 2 0l3 3q1 1 0 2L9 20l-6 1zM14 5l5 5M4 15l5 5",
    "split": "M12 2v20M8 5H3v14h5M16 5h5v14h-5",
    "image": "M3 4h18v16H3zM3 16l5-5 5 5 3-3 5 5M16 8a1 1 0 1 0 0 .1",
    "check": "M4 12l5 5L20 6",
    "shield": "M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5",
    "down": "M6 9l6 6 6-6",
}


def glyph(name: str, color: str, size: int = 18) -> QIcon:
    path = PATHS.get(name, "")
    body = (
        f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    )
    if name in ("checker", "white", "black"):
        fill = {"white": "white", "black": "#141920", "checker": "#fff"}[name]
        body = f'<rect x="2" y="2" width="20" height="20" rx="4" fill="{fill}" stroke="#9cabbf"/>'
        if name == "checker":
            body += '<path fill="#b2bdcd" d="M3 3h9v9H3zM12 12h9v9h-9z"/>'
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'
    pix = QPixmap(size * 3, size * 3)
    pix.fill(Qt.GlobalColor.transparent)
    paint = QPainter(pix)
    QSvgRenderer(svg.encode()).render(paint)
    paint.end()
    return QIcon(pix)


def button(
    text: str = "", icon: str = "", tip: str = "", kind: str = "flat", height: int = 34
) -> QPushButton:
    b = QPushButton((" " if icon and text else "") + text)
    b.setProperty("kind", kind)
    b.setFixedHeight(height)
    b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon:
        b.setProperty("glyph", icon)
        b.setIconSize(QSize(18, 18))
    if not text:
        b.setFixedWidth(height)
    b.setAccessibleName(text or tip)
    b.setToolTip(tip)
    return b


def label(text: str = "", role: str = "") -> QLabel:
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setProperty("role", role)
    return item


def box(
    vertical: bool = False, spacing: int = 0, margin: tuple = (0, 0, 0, 0), name: str = ""
) -> tuple:
    widget = QWidget()
    widget.setObjectName(name)
    layout = (QVBoxLayout if vertical else QHBoxLayout)(widget)
    layout.setContentsMargins(*margin)
    layout.setSpacing(spacing)
    return widget, layout


def line(vertical: bool = False) -> QFrame:
    f = QFrame()
    f.setObjectName("line")
    if vertical:
        f.setFixedWidth(1)
    else:
        f.setFixedHeight(1)
    return f


def theme(root: QWidget, dark: bool) -> None:
    base, bg, ink, muted, border, accent, tint, hover, disabled = (
        (
            "#202936",
            "#141b25",
            "#edf3ff",
            "#afbed1",
            "#354154",
            "#75b4ff",
            "#213f61",
            "#303d4f",
            "#7d8da3",
        )
        if dark
        else (
            "#ffffff",
            "#f3f6fa",
            "#202936",
            "#66758b",
            "#e2e8f0",
            "#176bdd",
            "#eaf4ff",
            "#f0f4f9",
            "#9aa8b9",
        )
    )
    for b in root.findChildren(QPushButton):
        name = b.property("glyph")
        if name:
            color = (
                "#ffffff"
                if b.property("kind") == "primary"
                else accent
                if b.property("kind") in ("mode", "outline", "workMode")
                else muted
            )
            b.setIcon(glyph(name, color))
    root.setStyleSheet(f"""
    QWidget {{
        font-family:'Microsoft YaHei UI','Microsoft YaHei','Segoe UI';
        font-size:13px;
        color:{ink};
    }}
    QWidget#panel,
    QDialog,
    QMenu,
    QMessageBox,
    QListWidget,
    QScrollArea,
    QWidget#settingsBody {{
        background:{base};
        border:none;
    }}
    QWidget#work,QWidget#group,QWidget#count{{background:{bg};border-radius:7px;}}
    QComboBox QAbstractItemView{{
        background:{base};
        color:{ink};
        selection-background-color:{tint};
    }}
    QComboBox QAbstractItemView{{selection-color:{accent};}}
    QMessageBox QPushButton{{border:1px solid {border};min-width:55px;}}
    QWidget#line {{background:{border};}}
    QWidget#tray{{background:{base};border-radius:8px;border:1px solid {border};}}
    QLabel[role="success"]{{font-size:12px;color:{"#66dfbb" if dark else "#0e8069"};}}
    QLabel[role="failure"]{{font-size:12px;color:{"#ff9d92" if dark else "#be3929"};}}
    QLabel[role="brand"]{{font-family:"Segoe UI";font-size:19px;font-weight:700;}}
    QLabel[role="heading"]{{font-size:14px;font-weight:600;}}
    QLabel[role="small"]{{font-size:12px;color:{muted};}}
    QLabel[role="accent"]{{font-size:12px;color:{accent};font-weight:600;}}
    QLabel[role="count"]{{
        font-size:12px;
        background:{tint};
        color:{accent};
        border-radius:9px;
        padding:1px 7px;
    }}
    QPushButton{{
        background:transparent;
        border:1px solid transparent;
        border-radius:7px;
        padding:0 7px;
    }}
    QPushButton:!enabled{{color:{disabled};}}
    QPushButton:hover{{background:{hover};}}
    QPushButton:pressed{{background:{border};}}
    QPushButton:focus{{border:1px solid {accent};}}
    QPushButton[kind="primary"]{{background:#247bf0;color:white;font-weight:600;padding:0 13px;}}
    QPushButton[kind="primary"]:hover{{background:#116be2;}}
    QPushButton[kind="primary"]:pressed{{background:#125ab4;}}
    QPushButton[kind="primary"]:disabled{{
        background:{"#315278" if dark else "#a1c9fc"};
        color:{base};
    }}
    QPushButton[kind="outline"],
    QPushButton[kind="mode"]{{
        background:{base};
        border:1px solid {border};
    }}
    QPushButton[kind="outline"]{{color:{accent};font-weight:600;}}
    QPushButton[kind="mode"]:hover,
    QPushButton[kind="outline"]:hover{{
        background:{hover};
        border-color:{accent};
    }}
    QPushButton[kind="outline"]:disabled{{color:{disabled};}}
    QPushButton[kind="mode"]:checked,
    QPushButton[kind="swatch"]:checked{{
        background:{tint};
        border:1px solid #368cf5;
        color:{accent};
        font-weight:600;
    }}
    QWidget#workModes{{background:{bg};border:1px solid {border};border-radius:10px;}}
    QPushButton[kind="workMode"]{{font-weight:600;}}
    QPushButton[kind="workMode"]:hover{{background:{hover};}}
    QPushButton[kind="workMode"]:checked{{
        background:{tint};
        color:{accent};
        border:1px solid #368cf5;
    }}
    QPushButton[kind="seg"]:checked{{
        background:{base};
        color:{accent};
        border:1px solid {border};
        font-weight:600;
    }}
    QPushButton[kind="seg"]{{padding:0 10px;}}
    QPushButton[kind="mini"],QPushButton[kind="swatch"]{{padding:0;}}
    QSpinBox,QDoubleSpinBox,
    QComboBox{{
        border:1px solid {border};
        border-radius:5px;
        background:{bg};
        padding:2px 3px;
    }}
    QSpinBox:focus,QDoubleSpinBox:focus,QComboBox:focus{{border:1px solid {accent};}}
    QSlider::groove:horizontal{{background:{border};height:4px;border-radius:2px;}}
    QSlider::sub-page:horizontal{{background:#368cf5;border-radius:2px;}}
    QSlider::handle:horizontal{{
        background:white;
        border:2px solid #368cf5;
        width:11px;
        margin:-5px 0;
        border-radius:7px;
    }}
    QSlider::handle:horizontal:hover{{background:#d1e8ff;}}
    QSlider::sub-page:horizontal:disabled,
    QSlider::handle:horizontal:disabled{{
        background:{border};
        border-color:{disabled};
    }}
    QScrollBar:vertical{{width:7px;background:transparent;}}
    QScrollBar::handle:vertical{{min-height:30px;border-radius:3px;background:{disabled};}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}
    QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{{background:none;}}
    QListWidget{{outline:0;padding:0 8px;}}
    QListWidget::item{{border:1px solid transparent;border-radius:8px;margin:2px 0;}}
    QListWidget::item:hover{{background:{hover};}}
    QListWidget::item:selected{{background:{tint};border:1px solid #72affb;}}
    QMenu{{border:1px solid {border};padding:5px;}}
    QMenu::item{{padding:7px 20px;border-radius:4px;}}
    QMenu::item:selected{{background:{tint};color:{accent};}}
    QProgressBar{{border:none;background:{border};border-radius:3px;}}
    QProgressBar::chunk{{background:#368cf5;border-radius:3px;}}
    QToolTip{{background:{base};color:{ink};padding:4px;border:1px solid {border};}}
    """)
