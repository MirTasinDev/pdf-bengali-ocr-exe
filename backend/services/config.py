from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


default_env_file = Path(__file__).resolve().parent.parent / ".env"
custom_env_file = os.getenv("APP_ENV_FILE")
if custom_env_file:
    load_dotenv(custom_env_file)
elif default_env_file.exists():
    load_dotenv(default_env_file)


def _split_csv(value: str) -> list[str]:
    parts = [item.strip() for item in value.split(",")]
    return [item for item in parts if item]


@dataclass(frozen=True)
class Settings:
    app_root: Path = Path(__file__).resolve().parent.parent
    runtime_root: Path = Path(os.getenv("APP_DATA_DIR", str(app_root)))
    upload_dir: Path = runtime_root / "uploads"
    output_dir: Path = runtime_root / "outputs"
    temp_dir: Path = runtime_root / "temp"
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "1024"))
    default_dpi: int = int(os.getenv("PDF_DPI", "300"))
    ocr_retry_dpi: int = int(os.getenv("OCR_RETRY_DPI", "450"))
    ocr_min_page_chars: int = int(os.getenv("OCR_MIN_PAGE_CHARS", "80"))
    pdf_renderer: str = os.getenv("PDF_RENDERER", "auto").lower()
    default_ocr_lang: str = os.getenv("OCR_LANG", "ben")
    ocr_oem: int = int(os.getenv("OCR_OEM", "1"))
    ocr_accuracy_mode: str = os.getenv("OCR_ACCURACY_MODE", "max").lower()
    ocr_psm_primary: int = int(os.getenv("OCR_PSM_PRIMARY", "6"))
    ocr_psm_fallback: int = int(os.getenv("OCR_PSM_FALLBACK", "11"))
    tesseract_cmd: str | None = os.getenv("TESSERACT_CMD")
    poppler_path: str | None = os.getenv("POPPLER_PATH")
    bengali_font_path: str | None = os.getenv("BENGALI_FONT_PATH")
    cors_origins: list[str] = field(
        default_factory=lambda: _split_csv(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )
    worker_threads: int = int(os.getenv("WORKER_THREADS", "2"))
    status_text_char_limit: int = int(os.getenv("STATUS_TEXT_CHAR_LIMIT", "200000"))
    status_page_preview_limit: int = int(os.getenv("STATUS_PAGE_PREVIEW_LIMIT", "30"))


settings = Settings()
