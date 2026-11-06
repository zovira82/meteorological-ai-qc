"""All runtime reads/writes stay inside this checkout (including symlink resolution)."""

import os
import sys
from pathlib import Path

ROOT = Path(sys._MEIPASS).resolve() if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[2]


def project_path(value: str | Path, *, mkdir: bool = False) -> Path:
    path = Path(value)
    path = (path if path.is_absolute() else ROOT / path).resolve()
    if not path.is_relative_to(ROOT) or path == ROOT:
        raise ValueError("文件路径必须在本项目目录内，且不能是项目根目录")
    if mkdir:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def setup_runtime() -> None:
    for name in ("tmp", "cache", "cache/matplotlib"):
        project_path(name).mkdir(parents=True, exist_ok=True)
    # Process only. Do not change user/system environment or global configuration.
    for key, value in {
        "TEMP": "tmp", "TMP": "tmp", "TMPDIR": "tmp", "MPLCONFIGDIR": "cache/matplotlib",
        "XDG_CACHE_HOME": "cache", "PIP_CACHE_DIR": "cache/pip",
    }.items():
        os.environ[key] = str(project_path(value))
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"

