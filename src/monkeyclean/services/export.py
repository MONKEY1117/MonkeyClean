"""Full-resolution PNG, JPEG, PDF and ZIP export with exclusive, atomic publication."""

import os
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from tempfile import mkstemp
from threading import Event
from zipfile import ZipFile

from monkeyclean.core.paper import PaperSettings, clean_paper
from monkeyclean.core.settings import Settings
from monkeyclean.image_io.pdf import ImagePDF
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.paths import native_path
from monkeyclean.services.processing import process


@dataclass(slots=True)
class ExportResult:
    folder: Path
    files: list[Path] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    count: int = 0
    cancelled: bool = False


def _names(stem: str, extension: str, label: str) -> Iterator[str]:
    # Leave room for a suffix and collision counter within NTFS's component limit.
    stem = (
        stem.encode("utf-16-le")[:440].decode("utf-16-le", errors="ignore")
        if os.name == "nt"
        else stem.encode()[:220].decode(errors="ignore")
    )
    for n in count(1):
        suffix = f"_{n}" if n > 1 else ""
        yield f"{stem}_{label}{suffix}{extension}"


@contextmanager
def _temporary(folder: Path) -> Iterator[Path]:
    handle, raw = mkstemp(dir=folder, prefix=".monkeyclean-", suffix=".part")
    os.close(handle)
    path = Path(raw)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def _publish(temp: Path, stem: str, extension: str, label: str) -> Path:
    """Commit without a check-then-overwrite race, even between app instances."""
    for name in _names(stem, extension, label):
        final = native_path(temp.with_name(name))
        try:
            if os.name == "nt":
                temp.rename(final)  # Windows never replaces an existing destination.
            else:
                os.link(temp, final)
        except FileExistsError:
            continue
        return final
    raise RuntimeError("无法分配文件名")


def _render(source: Path, settings: Settings | PaperSettings, cancel: Event):
    original = load_image(native_path(source))
    if cancel.is_set():
        return
    result = (
        clean_paper(original, settings)
        if isinstance(settings, PaperSettings)
        else process(original, settings)
    )
    del original
    if cancel.is_set():
        return
    return result


def _write_image(
    source: Path, settings: Settings | PaperSettings, dest: Path, cancel: Event, jpeg: bool
) -> None:
    result = _render(source, settings, cancel)
    if result is None:
        return
    image = to_pillow(result)
    metadata = {"dpi": (settings.dpi, settings.dpi)} if isinstance(settings, PaperSettings) else {}
    if jpeg:
        image.save(dest, format="JPEG", quality=96, subsampling=0, **metadata)
    else:
        image.save(dest, format="PNG", compress_level=3, **metadata)


def export_batch(
    items: Sequence[tuple[Path, Settings | PaperSettings]],
    target: Path,
    zipped: bool = False,
    *,
    jpeg: bool = False,
    pdf: bool = False,
    cancel: Event | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> ExportResult:
    """Export snapshots serially. Cancellation retains committed files, discards unfinished ZIP."""
    stop = cancel or Event()
    result = ExportResult(target)
    paper = bool(items) and isinstance(items[0][1], PaperSettings)
    if any(isinstance(s, PaperSettings) != paper for _, s in items):
        raise ValueError("单次批量导出只能使用一种工作模式")
    if pdf and (jpeg or zipped or not items):
        raise ValueError("PDF 需要至少一张图片且不能同时选择 JPG 或 ZIP")
    if jpeg and not paper:
        raise ValueError("背景透明化需要 PNG 格式以保留透明度")
    label = "cleaned" if paper else "transparent"
    extension = ".jpg" if jpeg else ".png"
    entries: set[str] = set()
    try:
        target = native_path(target, reserve=48)
        target.mkdir(parents=True, exist_ok=True)
        if pdf:
            with _temporary(target) as temp:
                with temp.open("wb") as stream:
                    doc = ImagePDF(stream)
                    for i, (source, settings) in enumerate(items, 1):
                        if stop.is_set():
                            break
                        try:
                            pixels = _render(source, settings, stop)
                            if pixels is None:
                                break
                            doc.add(pixels, settings)
                            del pixels
                        except Exception as exc:
                            result.errors.append(f"{source.name} · PDF 未保存 · {exc}")
                            break
                        if progress:
                            progress(i, len(items))
                    if not result.errors and not stop.is_set():
                        doc.finish()
                if not result.errors and not stop.is_set():
                    stem = items[0][0].stem if len(items) == 1 else "MonkeyClean"
                    result.files.append(_publish(temp, stem, ".pdf", label))
                    result.count = len(items)
            result.cancelled = stop.is_set()
            return result
        with _temporary(target) if zipped else nullcontext() as archive:
            with ZipFile(archive, "w") if archive else nullcontext() as bundle:
                for i, (source, settings) in enumerate(items, 1):
                    if stop.is_set():
                        break
                    with _temporary(target) as temp:
                        try:
                            _write_image(source, settings, temp, stop, jpeg)
                            if stop.is_set():
                                break
                            if bundle is None:
                                result.files.append(_publish(temp, source.stem, extension, label))
                                result.count += 1
                        except Exception as exc:
                            # A bad input or encoder error must not abort other images.
                            result.errors.append(f"{source.name} · {exc}")
                        else:
                            if bundle is not None:
                                name = next(
                                    n
                                    for n in _names(source.stem, extension, label)
                                    if n.casefold() not in entries
                                )
                                # Archive write errors invalidate the entire unpublished ZIP.
                                bundle.write(temp, name)
                                entries.add(name.casefold())
                    if progress is not None:
                        progress(i, len(items))
            if archive and entries and not stop.is_set():
                result.files.append(_publish(archive, "MonkeyClean", ".zip", label))
                result.count = len(entries)
    except Exception as exc:
        result.errors.append(f"导出目录 {target} · {exc}")
    result.cancelled = stop.is_set()
    return result
