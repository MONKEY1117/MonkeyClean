"""Explicit --self-test smoke check for the frozen build. Uses only generated pixels."""

import json
import sys
import traceback
from io import BytesIO
from pathlib import Path
from time import monotonic
from zipfile import ZipFile

from PIL import Image, ImageDraw
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from monkeyclean.core.paper import PaperSettings
from monkeyclean.core.settings import Mode
from monkeyclean.ui.main_window import MainWindow
from monkeyclean.ui.style import ASSETS


def run(app: QApplication, location: str) -> int:
    """Require a new output directory. Keep the normal preferences untouched."""
    root = Path(location).absolute()
    root.mkdir(exist_ok=False)
    prefs = QSettings(str(root / "test.ini"), QSettings.Format.IniFormat)
    win = MainWindow(prefs)
    app.setWindowIcon(win.windowIcon())
    start = monotonic()
    report = {
        "version": app.applicationVersion(),
        "platform": app.platformName(),
        "frozen": bool(getattr(sys, "frozen", False)),
    }
    errors = []
    win.warn = lambda title, details: errors.extend(details)

    def check(condition: bool, message: str) -> None:
        if not condition:
            raise RuntimeError(message)

    def check_paper(image: Image.Image, jpeg: bool) -> None:
        check(image.mode == "RGB" and image.size == (920, 540), "paper size or mode")
        check(image.format == ("JPEG" if jpeg else "PNG"), "paper format")
        check(image.getpixel((20, 20)) == (255, 255, 255), "paper white")
        check(max(image.getpixel((400, 270))) < 120, "thin line")
        red, green, blue = image.getpixel((350, 160))
        check(blue > red + 60 and blue > green + 30, "blue mark")

    def scenario():
        win.show()
        yield
        check(win.isVisible() and not win.windowIcon().isNull(), "window or ICO")
        check(not QPixmap(str(ASSETS / "monkey-512.png")).isNull(), "PNG resource")
        report["icons"] = "ok"
        report["window_ms"] = round((monotonic() - start) * 1000)
        samples = []
        for i in range(2):
            path = root / f"合成图-{i}.png"
            image = Image.new("RGB", (920, 540), "white" if not i else (215, 207, 192))
            draw = ImageDraw.Draw(image)
            draw.line((90, 270, 800, 270), (40, 12, 20), width=3)
            draw.rectangle((310, 135, 390, 185), fill=(20, 70, 155))
            image.save(path)
            samples.append(path)
        win.add_paths(samples)
        while win.loading or win.stack.currentWidget() != win.canvas:
            yield
        check(len(win.library.entries) == 2, "import")
        for i, mode in enumerate(Mode):
            win.adjust.modes.button(i).click()
            while win.current.state.text() == "处理中":
                yield
            check(
                win.current.settings.mode == mode and win.current.state.text() == "已就绪",
                str(mode),
            )
        report["modes"] = [str(mode) for mode in Mode]
        win.adjust.modes.button(1).click()
        win.adjust.controls["density"].spin.setValue(50)
        win.tabs.button(2).click()
        while win.current.state.text() == "处理中":
            yield
        check(win.current.mode == "split" and win.current.settings.density == 50, "controls")
        win.start_export(root, False)
        while win.exporting:
            yield
        with Image.open(win.last_export.files[0]) as image:
            check(image.mode == "RGBA" and image.size == (920, 540), "PNG size or mode")
            check(image.getpixel((400, 270)) == (40, 12, 20, 128), "color or alpha")
            check(image.getpixel((0, 0))[3] == 0, "background")
        report["png"] = "ok"
        for zipped in (False, True):
            win.start_export(root, True, zipped)
            while win.exporting:
                yield
            check(win.last_export.count == 2, "batch")
        with ZipFile(win.last_export.files[0]) as archive:
            check(len(archive.namelist()) == 2 and archive.testzip() is None, "ZIP")
        report["batch"] = "ok"
        selected, size = win.current, win.size()
        win.work_modes.button(1).click()
        while win.current.state.text() == "处理中":
            yield
        check(win.paper_mode and win.current is selected and win.size() == size, "mode switch")
        check(win.current.state.text() == "已就绪", "paper preview")
        check(win.canvas._result.pixelColor(20, 20).getRgb() == (255,) * 4, "opaque preview")
        check(not win.jpeg, "default PNG")
        for jpeg in (False, True):
            win.paper_adjust.formats.button(int(jpeg)).click()
            check(win.jpeg == jpeg, "paper format selector")
            suffix = ".jpg" if jpeg else ".png"
            for batch, zipped in ((False, False), (True, False), (True, True)):
                win.start_export(root, batch, zipped, jpeg=win.jpeg)
                while win.exporting:
                    yield
                exported = win.last_export
                check(exported.count == (2 if batch else 1) and not exported.errors, "paper export")
                if zipped:
                    with ZipFile(exported.files[0]) as archive:
                        check(
                            len(archive.namelist()) == 2 and archive.testzip() is None, "paper ZIP"
                        )
                        for name in archive.namelist():
                            check(name.endswith("_cleaned" + suffix), "ZIP member name")
                            with Image.open(BytesIO(archive.read(name))) as image:
                                check_paper(image, jpeg)
                else:
                    for path in exported.files:
                        check(path.suffix == suffix and "_cleaned" in path.stem, "cleaned name")
                        with Image.open(path) as image:
                            check_paper(image, jpeg)
        report["paper"] = "ok"
        report["paper_exports"] = ["RGB PNG", "RGB JPG", "batch PNG/JPG", "ZIP PNG/JPG"]
        # Blue stamp on a trapezoid. Its x coordinate on the full camera frame
        # is outside its corrected range, so silently skipping the warp fails.
        desk = Image.new("RGB", (800, 960), (45, 51, 62))
        pen = ImageDraw.Draw(desk)
        corners = [(159, 70), (700, 126), (742, 869), (65, 900)]
        pen.polygon(corners, fill=(235, 230, 221))
        pen.rectangle((240, 262, 314, 309), fill=(20, 80, 190))
        pen.line((170, 637, 681, 634), fill=(25, 30, 43), width=4)
        camera = root / "梯形样张.png"
        desk.save(camera)
        win.add_paths([camera])
        while win.loading:
            yield
        check(len(win.library.entries) == 3, "geometry import")
        win.library.items.setCurrentRow(2)
        manual = tuple((x / 799, y / 959) for x, y in corners)
        checks = [
            (PaperSettings(auto=True, size="A4"), (2480, 3508), (560, 1020), False),
            (
                PaperSettings(corners=manual, rotation=90, size="A5", landscape=True, dpi=150),
                (1240, 874),
                (875, 198),
                True,
            ),
        ]
        for parameters, expected, stamp, jpeg in checks:
            win.change(parameters)
            while win.current.state.text() == "处理中":
                yield
            check(win.current.state.text() == "已就绪", "geometry preview")
            win.start_export(root, False, jpeg=jpeg)
            while win.exporting:
                yield
            check(win.last_export.count == 1 and not win.last_export.errors, "geometry export")
            with Image.open(win.last_export.files[0]) as page:
                check(page.size == expected and page.mode == "RGB", "standard dimensions")
                check(page.format == ("JPEG" if jpeg else "PNG"), "standard format")
                check(all(abs(value - parameters.dpi) < 0.013 for value in page.info["dpi"]), "dpi")
                red, _, blue = page.getpixel(stamp)
                check(blue > red + 90, "corrected stamp position")
        win.paper_adjust.enhance.click()
        while win.current.state.text() == "处理中":
            yield
        check(
            win.current.paper_settings.enhance and win.current.state.text() == "已就绪",
            "text preview",
        )
        win.start_export(root, False)
        while win.exporting:
            yield
        check(win.last_export.count == 1 and not win.last_export.errors, "text export")
        report["text"] = "ok"
        win.paper_adjust.formats.button(2).click()
        check(win.pdf, "PDF selector")
        win.start_export(root, True)
        while win.exporting:
            yield
        check(
            win.last_export.count == len(win.library.entries) and not win.last_export.errors,
            "PDF batch",
        )
        pdf = win.last_export.files[0].read_bytes()
        check(
            pdf.startswith(b"%PDF-")
            and pdf.endswith(b"%%EOF\n")
            and pdf.count(b"/Type /Page ") == win.last_export.count,
            "PDF structure",
        )
        report["pdf"] = "ok"
        report["geometry"] = ["auto A4 300 DPI PNG", "manual +90 A5 landscape 150 DPI JPG"]
        win.library.items.setCurrentRow(0)
        win.work_modes.button(0).click()
        while win.current.state.text() == "处理中":
            yield
        check(not win.paper_mode and win.current is selected, "return to transparency")
        check(win.current.settings.density == 50 and win.size() == size, "independent settings")
        check(win.canvas._result.pixelColor(0, 0).alpha() == 0, "transparent preview")
        report["switch"] = "ok"
        win.apply_theme(True, "white")
        win.close()
        check(not win.isVisible(), "close")
        second = MainWindow(prefs)
        second.show()
        yield
        check(second.dark and second.background == "white", "preferences")
        second.close()
        check(not second.isVisible(), "second close")
        report["restart"] = "ok"

    app.setQuitOnLastWindowClosed(False)
    task = scenario()

    def tick():
        try:
            check(not errors, str(errors))
            check(monotonic() - start < 60, "timeout")
            next(task)
        except StopIteration:
            report["passed"] = True
        except Exception:
            report["passed"] = False
            report["error"] = traceback.format_exc()
        else:
            QTimer.singleShot(20, tick)
            return
        win.jobs.shutdown()
        (root / "result.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        app.exit(0 if report["passed"] else 1)

    QTimer.singleShot(0, tick)
    return app.exec()
