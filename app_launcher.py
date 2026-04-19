from __future__ import annotations

import os
import socket
import subprocess
import shutil
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:  # noqa: BLE001
    tk = None
    messagebox = None


def _read_env_map(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def _write_env_map(env_path: Path, values: dict[str, str]) -> None:
    lines = [f"{key}={value}" for key, value in values.items()]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _candidate_tesseract_paths() -> list[Path]:
    candidates: list[Path] = []

    from_path = shutil.which("tesseract")
    if from_path:
        candidates.append(Path(from_path))

    candidates.extend(
        [
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ]
    )

    local_app_data = Path(os.getenv("LOCALAPPDATA", ""))
    if str(local_app_data):
        candidates.append(local_app_data / "Programs" / "Tesseract-OCR" / "tesseract.exe")

    exe_dir = Path(sys.executable).resolve().parent
    candidates.extend(
        [
            exe_dir / "tesseract.exe",
            exe_dir / "tesseract" / "tesseract.exe",
            exe_dir / "Tesseract-OCR" / "tesseract.exe",
        ]
    )

    dedup: list[Path] = []
    seen: set[str] = set()
    for item in candidates:
        normalized = str(item).lower()
        if normalized not in seen:
            seen.add(normalized)
            dedup.append(item)
    return dedup


def _find_tesseract() -> Path | None:
    for path in _candidate_tesseract_paths():
        if path.exists():
            return path
    return None


def _try_install_tesseract() -> bool:
    commands = [
        [
            "winget",
            "install",
            "--exact",
            "--id",
            "UB-Mannheim.TesseractOCR",
            "--accept-package-agreements",
            "--accept-source-agreements",
            "--silent",
        ],
        [
            "winget",
            "install",
            "--exact",
            "--id",
            "Tesseract-OCR.Tesseract",
            "--accept-package-agreements",
            "--accept-source-agreements",
            "--silent",
        ],
    ]

    for command in commands:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=900, check=False)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0:
            return True
    return False


def _download_file(url: str, target: Path) -> bool:
    try:
        with urlopen(url, timeout=120) as response:
            data = response.read()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return True
    except (URLError, TimeoutError, OSError):
        return False


def _resolve_tessdata_dir(env_map: dict[str, str], tesseract_cmd: Path, data_dir: Path, resource_root: Path) -> Path:
    candidates: list[Path] = []

    configured = env_map.get("TESSDATA_PREFIX")
    if configured:
        candidates.append(Path(configured))

    candidates.append(tesseract_cmd.parent / "tessdata")
    candidates.append(data_dir / "tessdata")
    candidates.append(resource_root / "backend" / "assets" / "tessdata")

    for path in candidates:
        if path.exists() and path.is_dir() and (path / "ben.traineddata").exists():
            return path

    def is_writable_dir(path: Path) -> bool:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return True
        except OSError:
            return False

    for path in candidates:
        if is_writable_dir(path):
            return path

    fallback = data_dir / "tessdata"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def _ensure_bengali_traineddata(tessdata_dir: Path, resource_root: Path) -> None:
    ben_file = tessdata_dir / "ben.traineddata"
    if ben_file.exists():
        return

    bundled = resource_root / "backend" / "assets" / "tessdata" / "ben.traineddata"
    if bundled.exists():
        tessdata_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundled, ben_file)
        return

    urls = [
        "https://github.com/tesseract-ocr/tessdata_fast/raw/main/ben.traineddata",
        "https://github.com/tesseract-ocr/tessdata/raw/main/ben.traineddata",
    ]
    for url in urls:
        if _download_file(url, ben_file):
            return

    raise RuntimeError(
        "Bengali OCR model (ben.traineddata) is missing and could not be downloaded. "
        "Please connect to internet once, then reopen the app."
    )


def _verify_bengali_lang(tesseract_cmd: Path, tessdata_dir: Path) -> None:
    env = os.environ.copy()
    env["TESSDATA_PREFIX"] = str(tessdata_dir)
    try:
        result = subprocess.run(
            [str(tesseract_cmd), "--list-langs"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Could not verify Tesseract language setup.") from exc

    output = f"{result.stdout}\n{result.stderr}".lower()
    if "ben" not in output:
        raise RuntimeError(
            "Tesseract is installed but Bengali language data is not available. "
            "Please ensure ben.traineddata is present."
        )


def _ensure_tesseract_config(env_path: Path) -> None:
    env_map = _read_env_map(env_path)

    configured = env_map.get("TESSERACT_CMD")
    if configured and Path(configured).exists():
        detected = Path(configured)
    else:
        detected = _find_tesseract()
        if not detected:
            installed = _try_install_tesseract()
            if installed:
                time.sleep(2)
                detected = _find_tesseract()

    if not detected:
        raise RuntimeError(
            "Tesseract OCR is missing. Install it once and reopen this app. "
            "Recommended path: C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
        )

    resource_root = _resource_root()
    tessdata_dir = _resolve_tessdata_dir(env_map, detected, _app_data_dir(), resource_root)
    _ensure_bengali_traineddata(tessdata_dir, resource_root)
    _verify_bengali_lang(detected, tessdata_dir)

    env_map["TESSERACT_CMD"] = str(detected)
    env_map["TESSDATA_PREFIX"] = str(tessdata_dir)

    _write_env_map(env_path, env_map)
    os.environ["TESSERACT_CMD"] = str(detected)
    os.environ["TESSDATA_PREFIX"] = str(tessdata_dir)


def _show_error(title: str, text: str) -> None:
    if tk is not None and messagebox is not None:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, text)
        root.destroy()
    else:
        print(f"{title}: {text}")


def _project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return _project_root()


def _app_data_dir() -> Path:
    base = Path(os.getenv("LOCALAPPDATA", str(_project_root()))).resolve()
    app_data = base / "PDF_Bengali_OCR"
    app_data.mkdir(parents=True, exist_ok=True)
    return app_data


def _pick_free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _run_server(port: int, env_path: Path, data_dir: Path, backend_resource_dir: Path) -> None:
    os.chdir(str(backend_resource_dir))
    if str(backend_resource_dir.parent) not in sys.path:
        sys.path.insert(0, str(backend_resource_dir.parent))
    if str(backend_resource_dir) not in sys.path:
        sys.path.insert(0, str(backend_resource_dir))
    os.environ["APP_ENV_FILE"] = str(env_path)
    os.environ["APP_DATA_DIR"] = str(data_dir)
    from backend.main import app

    uvicorn.run(app, host="127.0.0.1", port=port, reload=False, log_level="info")


def main() -> None:
    root = _project_root()
    resource_root = _resource_root()
    backend_resource_dir = resource_root / "backend"

    data_dir = _app_data_dir()
    env_path = data_dir / ".env"
    env_example = backend_resource_dir / ".env.example"
    if not env_path.exists() and env_example.exists():
        env_path.write_text(env_example.read_text(encoding="utf-8"), encoding="utf-8")

    try:
        _ensure_tesseract_config(env_path)
    except Exception as exc:  # noqa: BLE001
        _show_error(
            "PDF Bengali OCR",
            f"{exc}\n\nSet TESSERACT_CMD in:\n{env_path}",
        )
        return

    outputs_dir = data_dir / "outputs"
    outputs_dir.mkdir(parents=True, exist_ok=True)

    port = _pick_free_port()
    url = f"http://127.0.0.1:{port}"

    thread = threading.Thread(
        target=_run_server,
        args=(port, env_path, data_dir, backend_resource_dir),
        daemon=False,
    )
    thread.start()

    # Wait briefly for server bootstrap.
    time.sleep(1.5)
    webbrowser.open(url)
    thread.join()


if __name__ == "__main__":
    main()
