"""Check local Windows release archives without installing into the user profile."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.build_windows import (
    INSTALL_DIR,
    NAME,
    QT_SOURCES,
    RELEASE,
    ROOT,
    VERSION,
    checksums,
    sha256,
    validate,
)


def tree_hashes(path: Path) -> dict[str, str]:
    """Read every shipped file, including files nested under _internal."""
    result = {}
    for entry in path.rglob("*"):
        if entry.is_file():
            with entry.open("rb") as stream:
                result[entry.relative_to(path).as_posix()] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return result


def check_installer(path: Path) -> None:
    """Read installer tables, leaving the local MSI registration database alone."""
    import msilib

    from tools.build_msi import guid

    db = msilib.OpenDatabase(str(path), msilib.MSIDBOPEN_READONLY)

    def column(sql: str) -> str:
        view = db.OpenView(sql)
        view.Execute(None)
        try:
            return view.Fetch().GetString(1)
        finally:
            view.Close()

    for key, value in {
        "ProductName": f"Monkey Clean {VERSION}",
        "ProductCode": guid("Product:" + VERSION),
        "ProductVersion": VERSION,
        "UpgradeCode": guid("Upgrade:" + VERSION),
    }.items():
        if column(f"SELECT `Value` FROM `Property` WHERE `Property`='{key}'") != value:
            raise ValueError(f"Unexpected MSI {key}")
    if not column("SELECT `Name` FROM `Shortcut`").endswith(f"|Monkey Clean {VERSION}"):
        raise ValueError("Unexpected shortcut name")
    directory = column("SELECT `DefaultDir` FROM `Directory` WHERE `Directory`='INSTALLDIR'")
    if not directory.endswith(f"|{INSTALL_DIR}"):
        raise ValueError("Unexpected installation directory")
    print(f"Verified MSI version, product identities, shortcut and install path for {VERSION}")


def check_release(folder: Path) -> None:
    """Verify GUI PE resources, ZIP entries and an administrative MSI extraction."""
    portable = folder / NAME
    setup = folder / f"MonkeyClean-v{VERSION}-Windows-x64-Setup.msi"
    manifest = (folder / "SHA256SUMS.txt").read_text(encoding="ascii")
    trial = folder == ROOT / "build/windows/trial"
    if manifest != checksums(folder, VERSION, msi=setup.exists(), sources=not trial):
        raise ValueError("SHA256SUMS.txt does not match the release artifacts")
    if not trial:
        for name, expected_digest in QT_SOURCES.items():
            if sha256(folder / name) != expected_digest:
                raise ValueError(f"Incorrect Qt source archive: {name}")
    with ZipFile(folder / f"{NAME}-v{VERSION}-Notices.zip") as notices:
        if (
            notices.testzip()
            or notices.read("THIRD_PARTY_NOTICES.md")
            != (ROOT / "THIRD_PARTY_NOTICES.md").read_bytes()
        ):
            raise ValueError("Invalid third-party notices archive")
    print("SHA256SUMS and third-party notices verified")
    validate(portable / "MonkeyClean.exe")
    validate(folder / f"MonkeyClean-v{VERSION}-Windows-x64.exe")
    expected = tree_hashes(portable)
    archive = folder / f"{NAME}-v{VERSION}-Windows-x64-Portable.zip"
    with ZipFile(archive) as package:
        if len(package.infolist()) != len(expected):
            raise ValueError("Unexpected portable ZIP file count")
        for name, digest in expected.items():
            with package.open(NAME + "/" + name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(name)
    print(f"ZIP matched all {len(expected)} files")
    if not setup.exists():
        print("Installer not present. Skipping MSI verification.")
        return
    check_installer(setup)
    with TemporaryDirectory(dir=ROOT / "build") as temp:
        target = Path(temp) / "unpacked"
        # /a extracts the admin image only. No product registration or shortcuts.
        subprocess.run(
            f'"{Path(os.environ["SystemRoot"]) / "System32/msiexec.exe"}" '
            f'/a "{setup}" /qn TARGETDIR="{target}"',
            check=True,
            timeout=180,
        )
        if tree_hashes(target / INSTALL_DIR) != expected:
            raise ValueError("MSI image differs from portable directory")
    print(f"MSI matched all {len(expected)} files")


if __name__ == "__main__":
    check_release(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else RELEASE)
