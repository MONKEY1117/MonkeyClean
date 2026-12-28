# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH).parent
pkg = root / "src" / "monkeyclean"
assets = pkg / "assets"
metadata = Path(workpath).parents[1] / "bundle-notices"
a = Analysis(
    [str(pkg / "__main__.py")],
    pathex=[str(root / "src")],
    datas=[(str(assets), "monkeyclean/assets"), (str(metadata), "notices")],
    hiddenimports=[
        "PySide6.QtSvg", "PIL.WebPImagePlugin", "PIL.JpegImagePlugin",
        "PIL.PngImagePlugin", "PIL.BmpImagePlugin",
        "monkeyclean.services.processing", "monkeyclean.image_io.pixels",
    ],
    excludes=["tkinter", "PyQt5", "PyQt6", "pytest", "IPython"],
)
# This is a still-image application. Do not redistribute video support, Haar
# detection models or the optional software OpenGL renderer with this build.
a.binaries = [item for item in a.binaries
              if not Path(item[0]).name.lower().startswith(("opencv_videoio_ffmpeg", "opengl32sw"))]
# Prefer the locally installed Microsoft runtime. NumPy wheels may reference
# a private filename. Bind that import to the system DLL in the staged copy.
import pefile
import re

native = []
for dest, src, kind in a.binaries:
    filename = Path(dest).name.lower()
    if filename.startswith(("msvcp140", "vcruntime140", "api-ms-win-", "ucrtbase.dll")):
        continue
    if dest.lower().startswith("numpy") and filename.endswith(".pyd"):
        with pefile.PE(src, fast_load=True) as pe:
            pe.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
            for imp in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
                if re.fullmatch(rb"msvcp140-[0-9a-f]+\.dll", imp.dll, re.I):
                    new_name = b"MSVCP140.dll".ljust(len(imp.dll), b"\0")
                    if not pe.set_bytes_at_rva(imp.struct.Name, new_name):
                        raise RuntimeError("Cannot link the system runtime")
                    output = Path(workpath) / "system-runtime" / dest
                    output.parent.mkdir(exist_ok=True, parents=True)
                    pe.write(str(output))
                    src = str(output)
    native.append((dest,src,kind))
a.binaries = native
a.datas = [item for item in a.datas if not Path(item[0]).name.startswith("haarcascade_")]
pyz = PYZ(a.pure)
options = dict(
    debug=False, console=False, upx=False, strip=False,
    icon=str(assets / "monkey.ico"),
    version=str(Path(workpath).parents[1] / "version.txt"),
)
launcher = EXE(pyz, a.scripts, [], exclude_binaries=True, name="MonkeyClean", **options)
portable = COLLECT(launcher, a.binaries, a.datas, strip=False, upx=False, name="MonkeyClean")
standalone = EXE(
    pyz, a.scripts, a.binaries, a.datas, [], name="MonkeyCleanStandalone", **options
)
