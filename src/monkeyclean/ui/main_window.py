"""Main-thread document selection, controls and task lifecycle."""

import tempfile
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
)

from monkeyclean import APP_NAME
from monkeyclean.core.layout import output_size
from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Settings
from monkeyclean.services.export import ExportResult

from .adjust import Adjustments, PaperAdjustments
from .canvas import Canvas
from .dialogs import about, preferences
from .jobs import Jobs
from .library import Entry, Library
from .style import ASSETS, box, button, label, line, theme


def geometry_key(s: PaperSettings):
    return (
        s.auto,
        s.corners,
        s.rotation,
        s.size,
        s.fit,
        s.landscape,
        s.width_mm,
        s.height_mm,
        s.dpi,
    )


class MainWindow(QMainWindow):
    def __init__(self, config: QSettings | None = None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(ASSETS / "monkey.ico")))
        self.setAcceptDrops(True)
        self.config = (
            config
            if config is not None
            else QSettings(
                QSettings.Format.IniFormat, QSettings.Scope.UserScope, "MONKEY1117", "MonkeyClean"
            )
        )
        self.dark = self.config.value("dark", False, type=bool)
        self.background = self.config.value("background", "checker")
        if self.background not in ("checker", "white", "black"):
            self.background = "checker"
        self.jobs = Jobs(self)
        self.current = None
        self.token = 0
        self.paper_mode = False
        self.exporting = False
        self.loading = False
        self.held = False
        self.mistakes = []
        self.duplicates = 0
        self.clipboard_dir = None
        self.pastes = 0
        self.last_export = None
        self.root, layout = box(True, name="panel")
        self.setCentralWidget(self.root)
        layout.addWidget(self._toolbar())
        layout.addWidget(line())
        middle, columns = box()
        self.library = Library()
        self.adjust = Adjustments()
        self.paper_adjust = PaperAdjustments()
        self.inspector = QStackedWidget()
        self.inspector.addWidget(self.adjust)
        self.inspector.addWidget(self.paper_adjust)
        columns.addWidget(self.library)
        columns.addWidget(line(True))
        columns.addWidget(self._workspace(), 1)
        columns.addWidget(line(True))
        columns.addWidget(self.inspector)
        layout.addWidget(middle, 1)
        layout.addWidget(line())
        layout.addWidget(self._footer())
        self._connect()
        self.apply_theme(self.dark, self.background)
        self.select(None)
        self.setMinimumSize(848, 452)
        area = self.screen().availableGeometry()
        self.resize(min(1380, area.width() - 36), min(900, area.height() - 60))
        saved = self.config.value("geometry")
        if saved:
            self.restoreGeometry(saved)
        self._responsive()
        QApplication.instance().installEventFilter(self)

    def _toolbar(self):
        top, row = box(spacing=6, margin=(16, 10, 15, 10))
        logo = label()
        pix = QPixmap(str(ASSETS / "monkey-512.png")).scaledToWidth(
            84, Qt.TransformationMode.SmoothTransformation
        )
        pix.setDevicePixelRatio(2)
        logo.setPixmap(pix)
        row.addWidget(logo)
        row.addWidget(label(APP_NAME, "brand"))
        row.addSpacing(15)
        row.addWidget(line(True))
        row.addSpacing(10)
        self.open = button("导入图片", "add", "导入图片  Ctrl+O", "primary", 36)
        self.open.clicked.connect(self.browse)
        row.addWidget(self.open)
        self.folder_button = button("添加文件夹", "folder", "导入文件夹及其子目录")
        self.folder_button.clicked.connect(self.folder)
        row.addWidget(self.folder_button)
        self.clear = button("清空列表", "trash", "从列表移除全部图片，不删除源文件")
        self.clear.clicked.connect(self.clear_all)
        row.addWidget(self.clear)
        row.addStretch()
        group, choices = box(spacing=2, margin=(4, 4, 4, 4), name="workModes")
        self.work_modes = QButtonGroup(self)
        for i, (text, icon, tip) in enumerate(
            (
                ("背景透明化", "cutout", "去除纸张背景，导出透明 PNG"),
                ("纸张净化", "paper", "校正光照和底色，导出白底 PNG 或 JPG"),
            )
        ):
            option = button(text, icon, tip, "workMode", 34)
            option.setCheckable(True)
            option.setFixedWidth(111)
            self.work_modes.addButton(option, i)
            choices.addWidget(option)
        self.work_modes.button(0).setChecked(True)
        self.work_modes.idClicked.connect(lambda index: self.set_paper(index == 1))
        row.addWidget(group)
        row.addSpacing(6)
        self.settings_button = button(icon="settings", tip="设置", kind="mini")
        self.settings_button.clicked.connect(self.settings_dialog)
        row.addWidget(self.settings_button)
        info = button(icon="info", tip="关于 Monkey Clean", kind="mini")
        info.clicked.connect(lambda: about(self))
        row.addWidget(info)
        return top

    def _workspace(self):
        area, col = box(True, name="work")
        self.views, row = box(spacing=6, margin=(12, 9, 12, 5))
        group, tabs = box(spacing=1, margin=(3, 3, 3, 3), name="tray")
        self.tabs = QButtonGroup(self)
        self.modes = ["original", "result", "split"]
        for i, text in enumerate(("原图", "结果", "对比")):
            b = button(
                text,
                tip=["查看原图（按住空格）", "查看处理结果", "拖动分界线对比原图和结果"][i],
                kind="seg",
                height=29,
            )
            b.setCheckable(True)
            self.tabs.addButton(b, i)
            tabs.addWidget(b)
        self.tabs.idClicked.connect(self.set_mode)
        self.tabs.button(1).setChecked(True)
        row.addWidget(group)
        row.addStretch()
        self.swatches = QButtonGroup(self)
        self.backgrounds = ["checker", "white", "black"]
        for i, text in enumerate(("透明棋盘格", "白色背景", "黑色背景")):
            b = button(icon=self.backgrounds[i], tip=text, kind="swatch", height=29)
            b.setCheckable(True)
            self.swatches.addButton(b, i)
            row.addWidget(b)
        self.swatches.idClicked.connect(self.set_background)
        self.white_note = label("白底输出", "count")
        self.white_note.setToolTip("净化后的白色背景会写入图片")
        self.white_note.hide()
        row.addWidget(self.white_note)
        col.addWidget(self.views)
        self.stack = QStackedWidget()
        self.canvas = Canvas()
        self.canvas.importRequested.connect(self.browse)
        self.stack.addWidget(self.canvas)
        self.wait = label("正在准备预览…", "small")
        self.wait.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.wait.setWordWrap(True)
        self.stack.addWidget(self.wait)
        col.addWidget(self.stack, 1)
        self.zoom_bar, row = box(margin=(4, 4, 4, 10))
        row.addStretch()
        tray, buttons = box(spacing=2, margin=(5, 3, 5, 3), name="tray")
        self.zoom_text = label("100%")
        self.zoom_text.setFixedWidth(58)
        self.zoom_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for name, tip, func in (
            ("minus", "缩小", lambda: self.canvas.zoom_by(0.8)),
            ("add", "放大", lambda: self.canvas.zoom_by(1.25)),
            ("fit", "适应窗口  Ctrl+0", self.canvas.fit),
            ("", "实际大小  Ctrl+1", self.canvas.actual),
        ):
            b = button("" if name else "100%", name, tip, "mini" if name else "flat", 29)
            b.clicked.connect(func)
            buttons.addWidget(b)
            if name == "minus":
                buttons.addWidget(self.zoom_text)
            if name == "add":
                buttons.addWidget(line(True))
        self.canvas.zoomChanged.connect(self._zoom)
        row.addWidget(tray)
        row.addStretch()
        col.addWidget(self.zoom_bar)
        return area

    def _footer(self):
        bar, row = box(spacing=8, margin=(16, 10, 17, 10))
        self.status = label("", "small")
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setFixedSize(96, 6)
        self.progress.setTextVisible(False)
        self.progress.hide()
        row.addWidget(self.progress)
        self.cancel = button("取消导出")
        self.cancel.clicked.connect(self.jobs.cancel_export)
        self.cancel.hide()
        row.addWidget(self.cancel)
        self.show_folder = button("打开文件夹", "folder")
        self.show_folder.clicked.connect(self.open_export)
        self.show_folder.hide()
        row.addWidget(self.show_folder)
        self.batch = button("批量导出", "stack", "批量导出 PNG 或 ZIP  Ctrl+Shift+S", "outline", 38)
        self.batch.clicked.connect(self.batch_dialog)
        row.addWidget(self.batch)
        self.export = button("导出当前图片", "export", "原始分辨率透明 PNG  Ctrl+S", "primary", 38)
        self.export.clicked.connect(lambda: self.choose_export(False))
        row.addWidget(self.export)
        return bar

    def _connect(self):
        self.library.selected.connect(self.select)
        self.library.changed.connect(self.refresh)
        for panel in (self.adjust, self.paper_adjust):
            panel.changed.connect(self.change)
            panel.applyAll.connect(self.apply_all)
        self.adjust.formats.idClicked.connect(self._export_labels)
        self.paper_adjust.formats.idClicked.connect(self._export_labels)
        self.jobs.loaded.connect(self.loaded)
        self.jobs.failed.connect(self.mistakes.append)
        self.jobs.importDone.connect(self.import_done)
        self.jobs.geometryReady.connect(self.geometry_ready)
        self.jobs.ready.connect(self.ready)
        self.jobs.previewFailed.connect(self.preview_failed)
        self.jobs.progress.connect(self.update_progress)
        self.jobs.exportDone.connect(self.export_done)

    def _responsive(self):
        size = self.width()
        self.library.setFixedWidth(max(202, min(276, int(size * 0.183))))
        self.inspector.setFixedWidth(max(288, min(346, int(size * 0.233))))
        self.folder_button.setText("" if size < 1000 else " 添加文件夹")
        self.clear.setText("" if size < 1000 else " 清空列表")
        self._export_labels()

    @property
    def jpeg(self) -> bool:
        return self.paper_mode and self.paper_adjust.formats.checkedId() == 1

    @property
    def pdf(self) -> bool:
        return (
            self.paper_adjust.formats.checkedId() == 2
            if self.paper_mode
            else self.adjust.formats.checkedId() == 1
        )

    def _export_labels(self):
        fmt = "PDF" if self.pdf else "JPG" if self.jpeg else "PNG"
        self.batch.setText("合并 PDF" if self.pdf else "批量导出")
        what = "白底" if self.paper_mode else "透明"
        self.export.setText(
            f" 导出 {fmt}" if self.pdf or self.paper_mode or self.width() < 980 else " 导出当前图片"
        )
        self.export.setToolTip(f"导出{what} {fmt}  Ctrl+S")
        self.batch.setToolTip(
            "按列表顺序合并为多页 PDF  Ctrl+Shift+S"
            if self.pdf
            else f"批量导出{what} {fmt} 或 ZIP  Ctrl+Shift+S"
        )

    def set_paper(self, enabled: bool) -> None:
        """Keep library, selection and viewport while invalidating the previous result."""
        if self.paper_mode == enabled:
            return
        self.paper_mode = enabled
        self.work_modes.button(int(enabled)).setChecked(True)
        self.inspector.setCurrentIndex(int(enabled))
        for swatch in self.swatches.buttons():
            swatch.setVisible(not enabled)
        self.white_note.setVisible(enabled)
        self.canvas.set_background("white" if enabled else self.background)
        self._export_labels()
        for entry in self.library.entries.values():
            if entry is not self.current and entry.state.text() != "待预览":
                entry.status("待预览")
        self.select(self.current)

    def _params(self, entry: Entry) -> Settings | PaperSettings:
        return entry.paper_settings if self.paper_mode else entry.settings

    @staticmethod
    def _assign(entry: Entry, settings: Settings | PaperSettings) -> None:
        if isinstance(settings, PaperSettings):
            entry.paper_settings = settings
        else:
            entry.settings = settings

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "export"):
            self._responsive()
            self.message(self.status.toolTip())

    def _zoom(self, scale):
        self.zoom_text.setText(f"{scale * 100:.1f}%" if scale < 0.1 else f"{scale * 100:.0f}%")

    def set_mode(self, index: int):
        if self.current:
            self.current.mode = self.modes[index]
            self.tabs.button(index).setChecked(True)
            self.canvas.set_mode(self.current.mode)

    def set_background(self, index: int):
        self.background = self.backgrounds[index]
        self.swatches.button(index).setChecked(True)
        self.canvas.set_background("white" if self.paper_mode else self.background)

    def settings_dialog(self):
        choice = preferences(self, self.dark, self.background)
        if choice is not None:
            self.apply_theme(*choice)

    def apply_theme(self, dark: bool, background: str) -> None:
        self.dark = dark
        theme(self, dark)
        self.set_background(self.backgrounds.index(background))
        self.canvas.set_dark(dark)

    def message(self, text: str):
        if self.exporting and not text.startswith("正在导出"):
            return
        self.status.setText(
            self.status.fontMetrics().elidedText(
                text, Qt.TextElideMode.ElideRight, max(175, self.status.width())
            )
            if self.isVisible()
            else text
        )
        self.status.setToolTip(text)

    def warn(self, title: str, errors: list[str]):
        dialog = QMessageBox(self)
        dialog.setWindowTitle(APP_NAME)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(title)
        dialog.setInformativeText(errors[0][:150])
        dialog.setDetailedText("\n".join(errors))
        dialog.exec()

    def browse(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "导入图片", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp);;所有文件 (*)"
        )
        self.add_paths([Path(p) for p in paths])

    def folder(self):
        path = QFileDialog.getExistingDirectory(self, "添加文件夹")
        if path:
            self.add_paths([Path(path)])

    def paste(self):
        clipboard = QApplication.clipboard()
        data = clipboard.mimeData()
        if data and data.hasUrls():
            self.add_paths([Path(u.toLocalFile()) for u in data.urls() if u.isLocalFile()])
            return
        img = clipboard.image()
        if img.isNull():
            self.message("剪贴板里没有可用的图片")
            return
        try:
            if not self.clipboard_dir:
                self.clipboard_dir = tempfile.TemporaryDirectory(
                    prefix="MonkeyClean-", ignore_cleanup_errors=True
                )
            self.pastes += 1
            path = Path(self.clipboard_dir.name) / f"剪贴板-{self.pastes}.png"
            if not img.save(str(path), "PNG"):
                raise OSError("无法暂存剪贴板图片")
            self.add_paths([path])
        except OSError as exc:
            self.warn("粘贴失败", [str(exc)])

    def dragEnterEvent(self, event):
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()
            self.canvas.set_drag_active(True)

    def dragLeaveEvent(self, event):
        self.canvas.set_drag_active(False)
        event.accept()

    def dropEvent(self, event):
        self.canvas.set_drag_active(False)
        self.add_paths([Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()

    def add_paths(self, paths: list[Path]) -> None:
        if paths:
            self.loading = True
            self.message("正在读取图片…")
            self.refresh()
            self.jobs.add(paths)

    def loaded(self, path: Path, image: QImage, width: int, height: int) -> None:
        if not self.library.add(path, image, width, height):
            self.duplicates += 1
        self.refresh()

    def import_done(self):
        self.loading = False
        self.refresh()
        if self.duplicates:
            self.message(f"已跳过 {self.duplicates} 张重复图片")
            self.duplicates = 0
        elif not self.current:
            self.message("未导入图片")
        elif self.current.state.text() == "已就绪":
            self.preview_status()
        if self.mistakes:
            errors = self.mistakes.copy()
            self.mistakes.clear()
            self.warn(f"{len(errors)} 项导入失败", errors)

    def refresh(self):
        enabled = bool(self.current)
        self.clear.setEnabled(enabled or self.loading)
        self.export.setEnabled(enabled and not self.exporting)
        self.batch.setEnabled(enabled and not self.exporting and not self.loading)
        self.inspector.currentWidget().apply.setEnabled(
            len(self.library.entries) > 1 and not self.loading
        )

    def clear_all(self):
        if (self.current or self.loading) and QMessageBox.question(
            self, "清空列表", "移除全部图片及本次调整？原始文件将保留。"
        ) != QMessageBox.StandardButton.Yes:
            return
        self.jobs.clear()
        self.loading = False
        self.duplicates = 0
        self.mistakes.clear()
        self.library.clear()
        self.select(None)

    def select(self, entry: Entry | None) -> None:
        if self.current and self.current.path in self.library.entries:
            if self.stack.currentWidget() == self.canvas:
                self.current.view = self.canvas.view_state()
            if self.current.state.text() == "处理中":
                self.current.status("待预览")
        self.held = False
        self.current = entry
        self.preview_quad = None
        self.paper_adjust.page.begin(entry.size_px if self.paper_mode and entry else None)
        self.tabs.button(2).setEnabled(True)
        self.token += 1
        self.canvas.set_images(None, None)
        self.inspector.setEnabled(bool(entry))
        self.views.setVisible(bool(entry))
        self.zoom_bar.setVisible(bool(entry))
        self.refresh()
        if not entry:
            self.jobs.discard_preview()
            self.inspector.currentWidget().sync(PaperSettings() if self.paper_mode else Settings())
            self.stack.setCurrentWidget(self.canvas)
            self.message("本地处理   ·   图片不会上传")
            return
        self.inspector.currentWidget().sync(self._params(entry))
        self.set_mode(self.modes.index(entry.mode))
        self.wait.setText("正在准备预览…")
        self.stack.setCurrentWidget(self.wait)
        self.schedule()

    def change(self, settings: Settings | PaperSettings) -> None:
        if self.paper_mode != isinstance(settings, PaperSettings):
            return
        if self.current and self._params(self.current) != settings:
            if self.paper_mode:
                old = self.current.paper_settings
                page = self.paper_adjust.page
                if (old.auto, old.corners) != (settings.auto, settings.corners):
                    page.detected = False
                    page.quad = None
                if geometry_key(old) != geometry_key(settings):
                    self.current.view = None
                    self.set_mode(1)
                    self.stack.setCurrentWidget(self.wait)
                    self.wait.setText("正在更新版面…")
            self._assign(self.current, settings)
            self.inspector.currentWidget().sync(settings)
            self.schedule()

    def apply_all(self):
        if not self.current:
            return
        params = self._params(self.current)
        prompt = "仅将当前模式的参数应用到其他图片？"
        if self.paper_mode and params.corners is not None:
            prompt += "\n手动角点不会复制，其他图片保留各自的矫正方式。"
        if self.paper_mode and params.fit == "cover" and params.size != "Original":
            prompt += "\n已选择居中裁剪，超出纸张的内容将丢失。"
        if QMessageBox.question(self, "应用到全部图片", prompt) != QMessageBox.StandardButton.Yes:
            return
        for entry in self.library.entries.values():
            if entry != self.current:
                value = params
                if self.paper_mode and params.corners is not None:
                    value = replace(
                        params, corners=entry.paper_settings.corners, auto=entry.paper_settings.auto
                    )
                self._assign(entry, value)
                entry.status("待预览")
        self.message(f"已将参数应用到 {len(self.library.entries)} 张图片")

    def schedule(self):
        self.token += 1
        self.current.status("处理中")
        self.message("正在更新预览…")
        self.jobs.preview(self.token, self.current.path, self._params(self.current))

    def geometry_ready(self, token, quad):
        if token == self.token:
            self.preview_quad = quad

    def ready(self, token: int, original: QImage, result: QImage):
        if token != self.token or not self.current:
            return
        first = self.stack.currentWidget() != self.canvas
        self.stack.setCurrentWidget(self.canvas)
        size = self.current.size_px
        transformed = False
        if self.paper_mode:
            params = self.current.paper_settings
            self.paper_adjust.page.preview(original, self.preview_quad)
            size = output_size(size, params, self.preview_quad)
            transformed = bool(params.rotation or self.preview_quad or params.size != "Original")
        self.tabs.button(2).setEnabled(not transformed)
        self.tabs.button(2).setToolTip(
            "版面已改变，请用原图和结果分别查看" if transformed else "拖动分界线对比原图和结果"
        )
        if transformed and self.current.mode == "split":
            self.set_mode(1)
        self.canvas.set_images(
            original, result, size, original_size=self.current.size_px if transformed else None
        )
        if first and self.current.view:
            self.canvas.restore_view(self.current.view)
        self._zoom(self.canvas.zoom)
        self.current.status("已就绪")
        self.preview_status()

    def preview_status(self):
        w, h = self.current.size_px
        if self.paper_mode:
            params = self.current.paper_settings
            size = output_size((w, h), params, self.preview_quad)
            extra = (
                "未检测到可靠边缘，保留整图"
                if params.auto and not self.preview_quad
                else "按住空格查看原图"
            )
            self.message(f"输出 {size[0]} × {size[1]} px   ·   {params.dpi} DPI   ·   {extra}")
            return
        hint = "缩略预览，导出保留原尺寸" if w * h > 6_000_000 else "预览已就绪"
        self.message(f"{w} × {h} px    ·    {hint}    ·    按住空格查看原图")

    def preview_failed(self, token: int, reason: str):
        if token == self.token and self.current:
            self.current.status("预览失败")
            self.wait.setText("无法预览图片\n" + reason[:100])
            self.stack.setCurrentWidget(self.wait)
            self.message("预览失败，请确认源文件仍可读取")

    def batch_dialog(self):
        if not self.batch.isEnabled():
            return
        if self.pdf:
            self.choose_export(True)
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle("批量导出")
        dialog.setText(f"导出全部 {len(self.library.entries)} 张图片")
        dialog.setInformativeText("按各图的设置处理，同名文件自动编号。")
        fmt = "JPG" if self.jpeg else "PNG"
        folder = dialog.addButton(f"{fmt} 文件夹", QMessageBox.ButtonRole.AcceptRole)
        archive = dialog.addButton("ZIP 压缩包", QMessageBox.ButtonRole.ActionRole)
        dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        dialog.exec()
        if dialog.clickedButton() in (folder, archive):
            self.choose_export(True, dialog.clickedButton() == archive)

    def choose_export(self, batch: bool, zipped: bool = False):
        if not self.current or self.exporting:
            return
        if self.paper_mode:
            items = self.library.entries.values() if batch else [self.current]
            count = sum(
                e.paper_settings.fit == "cover" and e.paper_settings.size != "Original"
                for e in items
            )
            if (
                count
                and QMessageBox.question(
                    self,
                    "确认裁剪",
                    f"{count} 张图片将居中裁剪，各图范围可能不同。"
                    "蓝框外内容不会导出，确认已查看裁剪范围？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
        target = QFileDialog.getExistingDirectory(
            self,
            "选择合并 PDF 的保存目录" if self.pdf and batch else "选择导出目录",
            self.config.value("folder", ""),
        )
        if target:
            self.start_export(Path(target), batch, zipped, jpeg=self.jpeg)

    def start_export(self, target: Path, batch: bool, zipped: bool = False, jpeg: bool = False):
        if self.exporting or not self.current:
            return
        entries = self.library.entries.values() if batch else [self.current]
        snapshot = [(e.path, self._params(e)) for e in entries]
        self.exporting = True
        self.refresh()
        self.show_folder.hide()
        self.progress.show()
        self.cancel.show()
        self.update_progress(0, len(snapshot))
        if self.pdf:
            self.jobs.export(snapshot, target, pdf=True)
        elif self.paper_mode and jpeg:
            self.jobs.export(snapshot, target, zipped, jpeg=True)
        else:
            self.jobs.export(snapshot, target, zipped)

    def update_progress(self, done: int, total: int):
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.message(f"正在导出  {done} / {total}")

    def export_done(self, result: ExportResult):
        self.exporting = False
        self.last_export = result
        self.refresh()
        self.progress.hide()
        self.cancel.hide()
        self.show_folder.setVisible(bool(result.files))
        if result.files:
            self.config.setValue("folder", str(result.folder))
        prefix = "已取消，" if result.cancelled else ""
        if result.files and result.files[0].suffix == ".pdf":
            self.message(f"已导出 {result.count} 页 PDF · {result.files[0].name}")
        else:
            self.message(f"{prefix}已导出 {result.count} 张图片")
        if result.errors:
            self.warn(f"已导出 {result.count} 张，{len(result.errors)} 项失败", result.errors)

    def open_export(self):
        if self.last_export:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_export.folder)))

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.WindowDeactivate and obj == self:
            self.release_space()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            return False
        if not self.isActiveWindow() or QApplication.activeModalWidget():
            return False
        key = event.key()
        keys = Qt.Key
        if kind == QEvent.Type.KeyRelease:
            if key == keys.Key_Space and self.held and not event.isAutoRepeat():
                self.release_space()
                return True
            return False
        focus = QApplication.focusWidget()
        if isinstance(focus, (QLineEdit, QSpinBox, QComboBox, QDoubleSpinBox)):
            return False
        mods = event.modifiers()
        ctrl = Qt.KeyboardModifier.ControlModifier
        if mods == ctrl:
            shortcuts = {
                keys.Key_O: self.browse,
                keys.Key_V: self.paste,
                keys.Key_S: lambda: self.choose_export(False),
                keys.Key_0: self.canvas.fit,
                keys.Key_1: self.canvas.actual,
            }
            if key in shortcuts:
                if not event.isAutoRepeat():
                    shortcuts[key]()
                return True
        if mods == (ctrl | Qt.KeyboardModifier.ShiftModifier) and key == keys.Key_S:
            self.batch_dialog()
            return True
        if mods != Qt.KeyboardModifier.NoModifier or not self.current:
            return False
        if key == keys.Key_Delete:
            if not event.isAutoRepeat():
                self.library.remove(self.current.path)
            return True
        if key in (keys.Key_Left, keys.Key_Right) and not isinstance(focus, QSlider):
            self.library.step(1 if key == keys.Key_Right else -1)
            return True
        if key == keys.Key_Space:
            self.held = True
            self.canvas.set_mode("original")
            return True
        return False

    def release_space(self):
        self.held = False
        if self.current:
            self.canvas.set_mode(self.current.mode)

    def closeEvent(self, event):
        if (
            self.exporting
            and QMessageBox.question(
                self, "正在导出", "取消剩余导出并退出？已完成的图片将保留，未完成的 ZIP 将丢弃。"
            )
            != QMessageBox.StandardButton.Yes
        ):
            event.ignore()
            return
        QApplication.instance().removeEventFilter(self)
        self.config.setValue("geometry", self.saveGeometry())
        self.config.setValue("dark", self.dark)
        self.config.setValue("background", self.background)
        self.config.sync()
        self.jobs.shutdown()
        if self.clipboard_dir:
            self.clipboard_dir.cleanup()
        event.accept()
