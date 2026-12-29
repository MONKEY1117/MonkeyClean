"""Bounded asynchronous task lanes for the main window.

All public entry points and the public signals stay on the GUI thread. Workers can
only publish detached images and immutable metadata through a queued connection.
"""

import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore, Event

from PIL import UnidentifiedImageError
from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QImage

from monkeyclean.core.extraction import Pixels
from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Settings
from monkeyclean.services.export import ExportResult, export_batch
from monkeyclean.services.paths import native_path
from monkeyclean.services.preview import SUPPORTED, PreviewCache, thumbnail


def _details(exc: Exception) -> str:
    if isinstance(exc, UnidentifiedImageError):
        return "文件损坏或无法识别图片内容"
    if isinstance(exc, PermissionError):
        return "没有读取权限"
    if isinstance(exc, FileNotFoundError):
        return "文件不存在或已移动"
    return str(exc) or type(exc).__name__


def _qimage(pixels: Pixels) -> QImage:
    """Copy into Qt-owned storage. ARGB32 on Windows stores straight BGRA bytes."""
    fmt = QImage.Format.Format_BGR888 if pixels.shape[2] == 3 else QImage.Format.Format_ARGB32
    h, w = pixels.shape[:2]
    return QImage(pixels.data, w, h, pixels.strides[0], fmt).copy()


def _scan(paths: list[Path], stop: Event, post: Callable) -> None:
    def on_error(exc: OSError) -> None:
        post("failure", f"{exc.filename} · {_details(exc)}")

    def load(path: Path) -> None:
        try:
            rgba, (w, h), full = thumbnail(path)
            thumb = QImage(rgba, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
            post("thumbnail", (path, thumb, *full))
        except Exception as exc:
            post("failure", f"{path.name} · {_details(exc)}")

    for path in paths:
        if stop.is_set():
            return
        path = native_path(path.absolute())
        if not path.is_dir():
            load(path)
            continue
        found = False
        for root, dirs, files in os.walk(path, onerror=on_error):
            if stop.is_set():
                return
            dirs[:] = sorted(d for d in dirs if not (Path(root) / d).is_junction())
            for name in sorted(files):
                if stop.is_set():
                    return
                if Path(name).suffix.lower() in SUPPORTED:
                    found = True
                    load(Path(root) / name)
        if not found:
            post("failure", f"{path.name} · 文件夹中没有可导入的图片")


class Jobs(QObject):
    loaded = Signal(object, object, int, int)
    failed = Signal(str)
    importDone = Signal()
    geometryReady = Signal(int, object)
    ready = Signal(int, object, object)
    previewFailed = Signal(int, str)
    progress = Signal(int, int)
    exportDone = Signal(object)
    _notice = Signal(str, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="MonkeyClean")
        self._closed = False
        self._notice.connect(self._deliver, Qt.ConnectionType.QueuedConnection)
        self._slots = BoundedSemaphore(12)
        self._import_stop = Event()
        self._importing = False
        self._paths: list[Path] = []
        self._cache = PreviewCache()
        self._revision = 0
        self._pending: tuple[int, Path, Settings | PaperSettings] | None = None
        self._rendering = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._start_preview)
        self._export_stop: Event | None = None

    def add(self, paths: list[Path]) -> None:
        if not self._closed and paths:
            self._paths.extend(paths)
            self._start_import()

    def _start_import(self) -> None:
        if self._importing or not self._paths:
            return
        self._importing = True
        paths, self._paths = self._paths, []
        stop = self._import_stop

        def post(kind: str, value: object) -> None:
            # Don't enqueue unbounded QImages while the GUI is busy.
            while not stop.is_set():
                if self._slots.acquire(timeout=0.05):
                    self._notice.emit(kind, (stop, value))
                    return

        def work() -> None:
            try:
                _scan(paths, stop, post)
            except Exception as exc:
                post("failure", _details(exc))
            finally:
                self._notice.emit("import_end", stop)

        self._pool.submit(work)

    def preview(self, token: int, path: Path, settings: Settings | PaperSettings) -> None:
        """Coalesce input bursts to one revision. Never enqueue work behind a busy render."""
        if not self._closed:
            self._revision += 1
            self._pending = (token, path, settings)
            self._timer.start(60)

    @Slot()
    def _start_preview(self) -> None:
        if self._closed or self._rendering or self._pending is None or self._timer.isActive():
            return
        self._rendering = True
        (token, path, settings), self._pending = self._pending, None
        cache, revision = self._cache, self._revision

        def work() -> None:
            try:
                original, output = cache.render(path, settings)
                images = (_qimage(original), _qimage(output), cache.quad)
            except Exception as exc:
                self._notice.emit("preview_end", (revision, token, None, _details(exc)))
            else:
                self._notice.emit("preview_end", (revision, token, images, None))

        self._pool.submit(work)

    def discard_preview(self) -> None:
        self._timer.stop()
        self._pending = None
        self._revision += 1
        self._cache = PreviewCache()

    def export(
        self,
        items: list[tuple[Path, Settings | PaperSettings]],
        target: Path,
        zipped: bool = False,
        *,
        jpeg: bool = False,
        pdf: bool = False,
    ) -> None:
        if self._closed or self._export_stop is not None:
            raise RuntimeError("暂时无法开始新的导出")
        self._export_stop = stop = Event()
        batch = tuple(items)

        def report(done: int, total: int) -> None:
            self._notice.emit("progress", (done, total))

        def work() -> None:
            try:
                result = export_batch(
                    batch,
                    target,
                    zipped,
                    jpeg=jpeg,
                    cancel=stop,
                    progress=report,
                    **({"pdf": True} if pdf else {}),
                )
            except Exception as exc:
                result = ExportResult(target, errors=[_details(exc)])
            self._notice.emit("export_end", result)

        self._pool.submit(work)

    def cancel_export(self) -> None:
        if self._export_stop is not None:
            self._export_stop.set()

    @Slot(str, object)
    def _deliver(self, kind: str, payload: object) -> None:
        if self._closed:
            return
        if kind in ("thumbnail", "failure"):
            self._slots.release()
            stop, value = payload
            if not stop.is_set():
                if kind == "thumbnail":
                    self.loaded.emit(*value)
                else:
                    self.failed.emit(value)
        elif kind == "import_end":
            self._importing = False
            if self._paths:
                self._start_import()
            elif not payload.is_set():
                self.importDone.emit()
        elif kind == "preview_end":
            self._rendering = False
            revision, token, images, error = payload
            if revision == self._revision:
                if images is not None:
                    self.geometryReady.emit(token, images[2])
                    self.ready.emit(token, images[0], images[1])
                else:
                    self.previewFailed.emit(token, error)
            self._start_preview()
        elif kind == "progress":
            self.progress.emit(*payload)
        elif kind == "export_end":
            self._export_stop = None
            self.exportDone.emit(payload)

    def clear(self) -> None:
        self._import_stop.set()
        self._paths.clear()
        self._import_stop = Event()
        self.discard_preview()

    def shutdown(self) -> None:
        """Stop callbacks first, then wait for active I/O before Qt is destroyed."""
        if self._closed:
            return
        self._closed = True
        self.clear()
        self.cancel_export()
        self._pool.shutdown(wait=True, cancel_futures=True)
