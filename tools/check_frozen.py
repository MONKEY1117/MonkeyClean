"""Launch local release builds outside the source tree and without Python PATH entries."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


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
    report = json.loads((folder / "result.json").read_text(encoding="utf8"))
    assert result.returncode == 0 and report["passed"] and report["frozen"], report
    return {**report, "process_seconds": seconds}


def main() -> None:
    release = ROOT / "release"
    report = {}
    with TemporaryDirectory(prefix="Test MonkeyClean-") as temp:
        root = Path(temp)
        with ZipFile(release / "MonkeyClean-v1.0.0-Windows-x64-Portable.zip") as z:
            assert z.testzip() is None
            z.extractall(root)
        media = root / "installer"
        msi = Path(os.environ["SystemRoot"]) / "System32/msiexec.exe"
        setup = release / "MonkeyClean-v1.0.0-Windows-x64-Setup.msi"
        subprocess.run(
            f'"{msi}" /a "{setup}" /qn TARGETDIR="{media}"',
            check=True,
            timeout=180,
        )
        single = root / "standalone.exe"
        shutil.copyfile(release / "MonkeyClean-v1.0.0-Windows-x64.exe", single)
        for name, exe in {
            "portable": root / "MonkeyClean/MonkeyClean.exe",
            "single": single,
            "msi_media": media / "MonkeyClean/MonkeyClean.exe",
        }.items():
            assert exe.is_file(), exe
            for run in (1, 2):
                key = f"{name}-{run}"
                report[key] = check(exe, root / key)
                print(key, report[key], flush=True)
    out = ROOT / "artifacts/frozen.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
