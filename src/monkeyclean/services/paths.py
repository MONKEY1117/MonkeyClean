"""Long Windows paths without changing the user's system configuration."""

import os
from pathlib import Path


def native_path(path: Path, reserve: int = 0) -> Path:
    """Add the extended prefix only where legacy Win32 length limits may apply."""
    if os.name != "nt" or str(path).startswith("\\\\?\\"):
        return path
    absolute = os.path.abspath(path)
    if len(absolute.encode("utf-16-le")) // 2 + reserve < 248:
        return path
    if absolute.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + absolute[2:])
    return Path("\\\\?\\" + absolute)
