"""Check local Windows release archives without installing into the user profile."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.build_windows import NAME, ROOT, VERSION, validate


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


def check_release(folder: Path) -> None:
    """Verify GUI PE resources, ZIP entries and an administrative MSI extraction."""
    portable = folder / NAME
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
    setup = folder / f"MonkeyClean-v{VERSION}-Windows-x64-Setup.msi"
    if not setup.exists():
        print("Installer not present. Skipping MSI verification.")
        return
    with TemporaryDirectory(dir=ROOT / "build") as temp:
        target = Path(temp) / "unpacked"
        # /a extracts the admin image only. No product registration or shortcuts.
        subprocess.run(
            f'"{Path(os.environ["SystemRoot"]) / "System32/msiexec.exe"}" '
            f'/a "{setup}" /qn TARGETDIR="{target}"',
            check=True,
            timeout=180,
        )
        if tree_hashes(target / NAME) != expected:
            raise ValueError("MSI image differs from portable directory")
    print(f"MSI matched all {len(expected)} files")


if __name__ == "__main__":
    check_release(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "release")
