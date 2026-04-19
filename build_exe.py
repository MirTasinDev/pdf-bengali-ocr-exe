from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT / "frontend"
BACKEND_DIR = ROOT / "backend"
TESSDATA_DIR = BACKEND_DIR / "assets" / "tessdata"


def ensure_bengali_model_asset() -> None:
    target = TESSDATA_DIR / "ben.traineddata"
    if target.exists():
        return

    TESSDATA_DIR.mkdir(parents=True, exist_ok=True)
    urls = [
        "https://github.com/tesseract-ocr/tessdata_fast/raw/main/ben.traineddata",
        "https://github.com/tesseract-ocr/tessdata/raw/main/ben.traineddata",
    ]

    for url in urls:
        try:
            with urlopen(url, timeout=180) as response:
                target.write_bytes(response.read())
            if target.exists() and target.stat().st_size > 0:
                return
        except (URLError, OSError, TimeoutError):
            continue

    raise RuntimeError("Could not download ben.traineddata for offline EXE bundle.")


def run(command: list[str], workdir: Path) -> None:
    normalized = command[:]
    if os.name == "nt" and normalized and normalized[0].lower() == "npm":
        normalized[0] = "npm.cmd"
    subprocess.run(normalized, cwd=str(workdir), check=True)


def ensure_clean_frontend_bundle() -> None:
    target = BACKEND_DIR / "frontend_dist"
    if target.exists():
        shutil.rmtree(target)


def copy_frontend_to_backend() -> None:
    src = FRONTEND_DIR / "dist"
    dst = BACKEND_DIR / "frontend_dist"
    shutil.copytree(src, dst)


def build() -> None:
    run([sys.executable, "-m", "pip", "install", "pyinstaller"], ROOT)
    run(["npm", "run", "build"], FRONTEND_DIR)
    ensure_bengali_model_asset()
    ensure_clean_frontend_bundle()
    copy_frontend_to_backend()

    pyinstaller_cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        "PDF_Bengali_OCR",
        "--add-data",
        f"{BACKEND_DIR}{os.pathsep}backend",
        "--add-data",
        f"{BACKEND_DIR / 'frontend_dist'}{os.pathsep}backend/frontend_dist",
        "--hidden-import",
        "fastapi",
        "--hidden-import",
        "starlette",
        "--hidden-import",
        "uvicorn",
        "--hidden-import",
        "pydantic",
        "--hidden-import",
        "fpdf",
        "--hidden-import",
        "pdf2image",
        "--hidden-import",
        "pytesseract",
        "--collect-all",
        "fastapi",
        "--collect-all",
        "starlette",
        "--collect-all",
        "uvicorn",
        "--collect-all",
        "pydantic",
        "--collect-all",
        "fpdf",
        "--collect-all",
        "pdf2image",
        "--collect-all",
        "pytesseract",
        "--collect-all",
        "pypdfium2",
        "app_launcher.py",
    ]
    run(pyinstaller_cmd, ROOT)


if __name__ == "__main__":
    build()
