"""Launch local release builds outside the source tree and without Python PATH entries."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from tools.build_windows import INSTALL_DIR, NAME, RELEASE, ROOT, VERSION


def check(executable: Path, folder: Path) -> dict:
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("PYTHON", "VIRTUAL_ENV", "QT_", "PYSIDE", "_PYI"))
    }
    env["PATH"] = os.pathsep.join((str(Path(env["SYSTEMROOT"]) / "System32"), env["SYSTEMROOT"]))
    start = perf_counter()
    result = subprocess.run(
        [str(executable), "--self-test", str(folder)],
        cwd=folder.parent,
        env=env,
        timeout=90,
        check=False,
    )
    seconds = round(perf_counter() - start, 3)
    path = folder / "result.json"
    if not path.is_file():
        raise RuntimeError(
            f"{folder.name} did not produce a report. Exit 0x{result.returncode & 0xFFFFFFFF:08X}, "
            f"elapsed {seconds}s, test folder created: {folder.exists()}"
        )
    report = json.loads(path.read_text(encoding="utf8"))
    if not (
        result.returncode == 0
        and report["passed"]
        and report["frozen"]
        and report["version"] == VERSION
        and report["paper"] == "ok"
    ):
        raise RuntimeError(report)
    return {**report, "process_seconds": seconds}


def main() -> None:
    stem = f"{NAME}-v{VERSION}-Windows-x64"
    report = {}
    with TemporaryDirectory(prefix="Test MonkeyClean-") as temp:
        root = Path(temp)
        with ZipFile(RELEASE / f"{stem}-Portable.zip") as z:
            assert z.testzip() is None
            z.extractall(root)
        media = root / "installer"
        msi = Path(os.environ["SystemRoot"]) / "System32/msiexec.exe"
        setup = RELEASE / f"{stem}-Setup.msi"
        subprocess.run(
            f'"{msi}" /a "{setup}" /qn TARGETDIR="{media}"',
            check=True,
            timeout=180,
        )
        single = root / "standalone.exe"
        shutil.copyfile(RELEASE / f"{stem}.exe", single)
        for name, exe in {
            "portable": root / "MonkeyClean/MonkeyClean.exe",
            "single": single,
            "msi_media": media / INSTALL_DIR / "MonkeyClean.exe",
        }.items():
            assert exe.is_file(), exe
            for run in (1, 2):
                key = f"{name}-{run}"
                report[key] = check(exe, root / key)
                print(key, report[key], flush=True)
    out = ROOT / f"artifacts/frozen-v{VERSION}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
