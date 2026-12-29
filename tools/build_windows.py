"""Build local, unsigned x64 Windows packages using the project's Python 3.12."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tomllib
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from zipfile import ZIP_DEFLATED, ZipFile

import pefile

ROOT = Path(__file__).resolve().parents[1]
ICON = ROOT / "src/monkeyclean/assets/monkey.ico"
NAME = "MonkeyClean"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
RELEASE = ROOT / "release" / f"v{VERSION}"
INSTALL_DIR = f"{NAME}-{VERSION}"
# Hashes verified against the upstream source archives for the pinned Qt wheels.
QT_SOURCES = {
    "pyside-setup-everywhere-src-6.12.1.tar.xz": (
        "0aa1cc6fccad1a3d326c01a793597d2c7cc9c81a9da2c2dd37e5d0bab04f2300"
    ),
    "qtbase-everywhere-src-6.12.1.tar.xz": (
        "cd837bb9fd631e20439a04eaa0c2f252f19ad92fdf5adf10229d0fbc2fab2d53"
    ),
    "qtimageformats-everywhere-src-6.12.1.tar.xz": (
        "20a40732228cf0734c5b2335d4a816c1cab97dcdcc6d13073c0b1065e1c6c608"
    ),
    "qtsvg-everywhere-src-6.12.1.tar.xz": (
        "6a7157a9a0556a129ae6582c7fbe57a0d6c0b83083cfcbd38d5d4a93b30c46e1"
    ),
}
# Keep pre-release test builds separate from signed-off release outputs.
BUILD = ROOT / "build" / "windows"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def qt_sources() -> list[Path]:
    """Require matching Qt sources for redistribution. Never fetch files at runtime."""
    for package in ("PySide6-Essentials", "shiboken6"):
        if distribution(package).version != "6.12.1":
            raise RuntimeError(f"Expected {package} 6.12.1. Check requirements and Qt sources.")
    files = []
    for name, digest in QT_SOURCES.items():
        for folder in (ROOT / "build/qt-sources", ROOT / "release", RELEASE):
            path = folder / name
            if path.is_file() and sha256(path) == digest:
                files.append(path)
                break
        else:
            raise FileNotFoundError(
                f"Missing or damaged build/qt-sources/{name}. See docs/BUILD.md"
            )
    return files


def checksums(folder: Path, version: str, *, msi: bool, sources: bool) -> str:
    stem = f"{NAME}-v{version}"
    names = [f"{stem}-Notices.zip", f"{stem}-Windows-x64-Portable.zip", f"{stem}-Windows-x64.exe"]
    if msi:
        names.append(f"{stem}-Windows-x64-Setup.msi")
    if sources:
        names.extend(QT_SOURCES)
    return "".join(f"{sha256(folder / name)}  {name}\n" for name in sorted(names))


def make_notices(target: Path) -> None:
    """Collect the exact notices from the installed wheel files."""
    shutil.copytree(ROOT / "licenses", target)
    shutil.copyfile(ROOT / "LICENSE", target / "MIT.txt")
    shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", target / "THIRD_PARTY_NOTICES.md")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", target / "Python.txt")
    for name in ("numpy", "Pillow", "opencv-python-headless", "PyInstaller"):
        pkg = distribution(name)
        folder = target / name
        folder.mkdir()
        for i, relative in enumerate(pkg.metadata.get_all("License-File") or []):
            src = next(
                f.locate()
                for f in pkg.files
                if ".dist-info/" in str(f) and str(f).endswith("/" + relative)
            )
            label = src.name.removesuffix(".txt")
            shutil.copyfile(src, folder / f"{i:02d}-{label}.txt")
        if not any(folder.iterdir()):
            raise RuntimeError(f"Missing wheel licenses for {name}")


def write_version(dest: Path, version: str) -> None:
    values = tuple(map(int, version.split("."))) + (0,)
    props = {
        "CompanyName": "MONKEY1117",
        "FileDescription": "Monkey Clean",
        "FileVersion": version,
        "InternalName": NAME,
        "OriginalFilename": "MonkeyClean.exe",
        "ProductName": "Monkey Clean",
        "ProductVersion": version,
    }
    strings = ",".join(f"StringStruct({key!r}, {value!r})" for key, value in props.items())
    dest.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={values},prodvers={values},"
        "mask=0x3f,flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),"
        f"kids=[StringFileInfo([StringTable('040904B0',[{strings}])]),"
        "VarFileInfo([VarStruct('Translation',[1033,1200])])])",
        encoding="utf-8",
    )


def validate(path: Path, version: str = VERSION) -> None:
    with pefile.PE(str(path), fast_load=True) as pe:
        pe.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        if pe.FILE_HEADER.Machine != 0x8664 or pe.OPTIONAL_HEADER.Subsystem != 2:
            raise RuntimeError(f"Expected a Windows x64 graphical executable: {path}")
        if not {3, 14, 16}.issubset({item.id for item in pe.DIRECTORY_ENTRY_RESOURCE.entries}):
            raise RuntimeError(f"Icon or version information missing: {path}")
        major, minor, patch = map(int, version.split("."))
        expected = ((major << 16) | minor, patch << 16)
        info = pe.VS_FIXEDFILEINFO[0]
        if (info.FileVersionMS, info.FileVersionLS) != expected or (
            info.ProductVersionMS,
            info.ProductVersionLS,
        ) != expected:
            raise RuntimeError(f"Expected {version} in PE metadata of {path}")


def build(*, trial: bool, no_msi: bool) -> None:
    version = VERSION.split(".dev")[0] if trial else VERSION
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise RuntimeError("Use 64-bit Windows CPython 3.12")
    if not ICON.is_file():
        raise FileNotFoundError(ICON)
    sources = [] if trial else qt_sources()
    dest = BUILD / "trial" if trial else RELEASE
    if dest.is_symlink() or dest.is_junction():
        raise ValueError(f"Expected a local build directory: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=BUILD) as scratch:
        work = Path(scratch)
        dist = work / "dist"
        make_notices(work / "bundle-notices")
        write_version(work / "version.txt", version)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--distpath",
                str(dist),
                "--workpath",
                str(work / "cache"),
                "--log-level",
                "WARN",
                str(ROOT / "packaging/windows.spec"),
            ],
            cwd=ROOT,
            check=True,
        )
        folder = dist / NAME
        bundled = folder / "_internal"
        single = dist / "MonkeyCleanStandalone.exe"
        validate(single, version)
        validate(folder / "MonkeyClean.exe", version)
        for suffix in [
            "PySide6/plugins/platforms/qwindows.dll",
            "monkeyclean/assets/monkey.ico",
            "notices/THIRD_PARTY_NOTICES.md",
            "python312.dll",
        ]:
            if not (bundled / suffix).is_file():
                raise FileNotFoundError(suffix)
        shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE")
        shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", folder / "THIRD_PARTY_NOTICES.md")
        portable = dist / f"MonkeyClean-v{version}-Windows-x64-Portable.zip"
        with ZipFile(portable, "x", ZIP_DEFLATED, compresslevel=6) as archive:
            for item in sorted(folder.rglob("*")):
                if item.is_file():
                    archive.write(item, item.relative_to(dist))
        with ZipFile(portable) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Archive CRC check failed")
        setup = dist / "MonkeyClean-Setup.msi"
        if not no_msi:
            subprocess.run(
                [sys.executable, "-m", "tools.build_msi", str(folder), str(setup), version],
                cwd=ROOT,
                check=True,
            )
        # Preserve the last tree until the new artifacts have all been built.
        previous = dest / NAME
        if previous.exists():
            if (
                previous.is_symlink()
                or previous.is_junction()
                or not (previous / "_internal/notices/THIRD_PARTY_NOTICES.md").is_file()
            ):
                raise RuntimeError(f"Unrecognized package folder: {previous}")
            backup = Path(mkdtemp(prefix="previous-", dir=BUILD))
            previous.rename(backup / NAME)
        folder.rename(previous)
        single.replace(dest / f"MonkeyClean-v{version}-Windows-x64.exe")
        portable.replace(dest / portable.name)
        if not no_msi:
            setup.replace(dest / f"MonkeyClean-v{version}-Windows-x64-Setup.msi")
        shutil.make_archive(
            str(dest / f"MonkeyClean-v{version}-Notices"), "zip", work / "bundle-notices"
        )
        shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", dest / "THIRD_PARTY_NOTICES.md")
        for path in sources:
            if path.parent != dest:
                shutil.copyfile(path, dest / path.name)
        (dest / "SHA256SUMS.txt").write_text(
            checksums(dest, version, msi=not no_msi, sources=not trial),
            encoding="ascii",
            newline="\n",
        )
    print(f"Built {version} in {dest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", action="store_true", help="Use build/windows/trial")
    parser.add_argument("--no-msi", action="store_true", help="Skip the MSI package")
    args = parser.parse_args()
    build(trial=args.trial, no_msi=args.no_msi)
