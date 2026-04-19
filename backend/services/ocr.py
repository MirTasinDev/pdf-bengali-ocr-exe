from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

import pytesseract
from pytesseract import TesseractNotFoundError

from .config import settings


def _env_file_hint() -> str:
    configured = os.getenv("APP_ENV_FILE")
    if configured:
        return configured
    return str(settings.app_root / ".env")


def _candidate_tesseract_paths() -> list[str]:
    candidates: list[str] = []
    if settings.tesseract_cmd:
        candidates.append(settings.tesseract_cmd)

    from_path = shutil.which("tesseract")
    if from_path:
        candidates.append(from_path)

    if os.name == "nt":
        candidates.extend(
            [
                r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            ]
        )

    exe_dir = Path(sys.executable).resolve().parent
    candidates.extend(
        [
            str(exe_dir / "tesseract.exe"),
            str(exe_dir / "tesseract" / "tesseract.exe"),
            str(exe_dir / "Tesseract-OCR" / "tesseract.exe"),
        ]
    )
    return candidates


def _resolve_tesseract_cmd() -> str | None:
    for item in _candidate_tesseract_paths():
        path = Path(item)
        if path.exists():
            return str(path)
    return None


def extract_text(image_path: Path, lang: str) -> str:
    resolved_tesseract = _resolve_tesseract_cmd()
    if resolved_tesseract:
        pytesseract.pytesseract.tesseract_cmd = resolved_tesseract

    configs: list[str] = [
        f"--oem {settings.ocr_oem} --psm {settings.ocr_psm_primary} preserve_interword_spaces=1",
        f"--oem {settings.ocr_oem} --psm {settings.ocr_psm_fallback} preserve_interword_spaces=1",
    ]
    if settings.ocr_accuracy_mode == "max":
        configs.extend(
            [
                f"--oem {settings.ocr_oem} --psm 3 preserve_interword_spaces=1",
                f"--oem {settings.ocr_oem} --psm 4 preserve_interword_spaces=1",
            ]
        )

    try:
        candidates: list[str] = []
        for config in configs:
            candidates.append(pytesseract.image_to_string(str(image_path), lang=lang, config=config))

        text = _pick_best_text(candidates)
    except TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract not found. Install Tesseract OCR, then set TESSERACT_CMD in "
            f"{_env_file_hint()} if auto-detection does not work."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise RuntimeError(
            f"Tesseract OCR failed. Ensure language data '{lang}' is installed (e.g. ben.traineddata). "
            "If needed, set TESSDATA_PREFIX in your env file."
        ) from exc
    return _post_process_bangla_text(text)


def _pick_best_text(candidates: list[str]) -> str:
    best_text = ""
    best_score = -10.0
    for text in candidates:
        score = _bangla_score(text)
        if score > best_score:
            best_score = score
            best_text = text
    return best_text


def _bangla_score(text: str) -> float:
    if not text:
        return 0.0

    total = len(text)
    if total == 0:
        return 0.0

    bangla_chars = sum(1 for ch in text if "\u0980" <= ch <= "\u09FF")
    replacement_chars = text.count("?")
    latin_chars = sum(1 for ch in text if ("a" <= ch.lower() <= "z"))

    bangla_ratio = bangla_chars / total
    penalty = (replacement_chars * 0.03) + (latin_chars * 0.008)

    broken_sequences = len(re.findall(r"[\u0980-\u09FF]\s+[\u09BE-\u09CC\u09CD\u09D7]", text))
    punctuation_noise = text.count("|") + text.count("¦")

    return bangla_ratio - penalty - (broken_sequences * 0.01) - (punctuation_noise * 0.005)


def _post_process_bangla_text(text: str) -> str:
    if not text:
        return ""

    normalized = text.replace("¦", "।")
    normalized = re.sub(r"\|", "।", normalized)

    # Fix broken spacing before Bengali vowel signs and hasanta.
    normalized = re.sub(r"\s+([\u09BE-\u09CC\u09CD\u09D7])", r"\1", normalized)

    # Collapse excessive spaces while preserving line breaks.
    normalized = re.sub(r"[ \t]{2,}", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)

    # Common OCR ligature/line-fragment cleanup for Bangla.
    normalized = normalized.replace(" ্", "্")
    normalized = re.sub(r"([\u0980-\u09FF])\s+([\u0980-\u09FF])", r"\1 \2", normalized)

    return normalized.strip()
