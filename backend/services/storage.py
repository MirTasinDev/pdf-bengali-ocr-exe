from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from .config import settings


def ensure_runtime_dirs() -> None:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    settings.temp_dir.mkdir(parents=True, exist_ok=True)


def create_job_workspace(job_id: str | None = None) -> Path:
    jid = job_id or uuid.uuid4().hex
    workdir = settings.temp_dir / jid
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir


def cleanup_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)
