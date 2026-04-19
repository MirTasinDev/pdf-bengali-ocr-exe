from __future__ import annotations

import uuid
from collections.abc import Callable
from pathlib import Path

from fastapi import UploadFile

from .aggregator import aggregate_pages
from .config import settings
from .exporters import export_page_texts_json, export_pdf, export_txt
from .ocr import extract_text
from .pdf_to_image import get_pdf_page_count, render_pdf_page
from .preprocess import preprocess_image
from .storage import cleanup_path, create_job_workspace


ProgressCallback = Callable[[int, str], None]


async def _save_upload_to_path(file: UploadFile, target: Path) -> None:
    content = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValueError(f"File is too large. Maximum allowed size is {settings.max_upload_mb} MB.")
    target.write_bytes(content)


async def run_ocr_pipeline(file: UploadFile, ocr_lang: str = "ben") -> dict:
    job_id = uuid.uuid4().hex
    workdir = create_job_workspace(job_id)
    pdf_path = workdir / "input.pdf"

    await _save_upload_to_path(file, pdf_path)
    try:
        return run_ocr_from_pdf_path(pdf_path=pdf_path, job_id=job_id, ocr_lang=ocr_lang)
    finally:
        cleanup_path(workdir)


def run_ocr_from_pdf_path(
    pdf_path: Path,
    job_id: str,
    ocr_lang: str = "ben",
    on_progress: ProgressCallback | None = None,
) -> dict:
    pages_dir = pdf_path.parent / "pages"
    preprocessed_dir = pdf_path.parent / "preprocessed"
    pages_dir.mkdir(parents=True, exist_ok=True)
    preprocessed_dir.mkdir(parents=True, exist_ok=True)

    if on_progress:
        on_progress(3, "Reading PDF metadata")
    total = get_pdf_page_count(pdf_path)
    if total <= 0:
        raise RuntimeError("No pages were detected in the PDF.")

    page_texts: list[str] = []
    if settings.ocr_accuracy_mode == "max":
        variants = ["gray", "balanced", "soft", "aggressive"]
    elif settings.ocr_accuracy_mode == "balanced":
        variants = ["balanced", "gray"]
    else:
        variants = ["balanced"]

    for index in range(1, total + 1):
        raw_image = pages_dir / f"page_{index:04d}.png"

        render_pdf_page(pdf_path=pdf_path, output_path=raw_image, page_number=index)

        variant_texts: list[str] = []
        for variant in variants:
            preprocessed = preprocessed_dir / f"page_{index:04d}_{variant}.png"
            preprocess_image(raw_image, preprocessed, variant=variant)
            variant_texts.append(extract_text(preprocessed, lang=ocr_lang))
            cleanup_path(preprocessed)

        text = max(variant_texts, key=_final_bangla_page_score)

        # Retry low-content pages at higher DPI to recover missing lines.
        if _needs_retry(text):
            retry_image = pages_dir / f"page_{index:04d}_retry.png"
            render_pdf_page(
                pdf_path=pdf_path,
                output_path=retry_image,
                page_number=index,
                dpi=settings.ocr_retry_dpi,
            )

            retry_variant_texts: list[str] = []
            for variant in variants:
                retry_preprocessed = preprocessed_dir / f"page_{index:04d}_{variant}_retry.png"
                preprocess_image(retry_image, retry_preprocessed, variant=variant)
                retry_variant_texts.append(extract_text(retry_preprocessed, lang=ocr_lang))
                cleanup_path(retry_preprocessed)

            retry_text = max(retry_variant_texts, key=_final_bangla_page_score)
            if _final_bangla_page_score(retry_text) > _final_bangla_page_score(text):
                text = retry_text

            cleanup_path(retry_image)

        page_texts.append(text)

        cleanup_path(raw_image)

        if on_progress:
            pct = 3 + int((index / total) * 92)
            on_progress(pct, f"Processed page {index}/{total}")

    merged_text = aggregate_pages(page_texts)
    outdir = settings.output_dir / job_id
    outdir.mkdir(parents=True, exist_ok=True)
    txt_path = export_txt(outdir / "extracted.txt", merged_text)
    pdf_out_path: Path | None = None
    try:
        pdf_out_path = export_pdf(outdir / "extracted.pdf", merged_text)
    except Exception:  # noqa: BLE001
        pdf_out_path = None
    pages_json_path = export_page_texts_json(outdir / "pages.json", page_texts)

    outputs = {"txt": str(txt_path), "pages_json": str(pages_json_path)}
    if pdf_out_path is not None:
        outputs["pdf"] = str(pdf_out_path)

    if on_progress:
        on_progress(100, "Completed")

    return {
        "text": merged_text,
        "pages": len(page_texts),
        "page_texts": page_texts,
        "outputs": outputs,
    }


def _final_bangla_page_score(text: str) -> float:
    if not text:
        return 0.0
    total = len(text)
    if total == 0:
        return 0.0
    bangla_chars = sum(1 for ch in text if "\u0980" <= ch <= "\u09FF")
    bad_markers = text.count("?") + text.count("�")
    non_empty_lines = [line for line in text.splitlines() if line.strip()]
    line_bonus = min(len(non_empty_lines) * 0.01, 0.2)
    return (bangla_chars / total) - (bad_markers * 0.02) + line_bonus


def _needs_retry(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    if len(stripped) < settings.ocr_min_page_chars:
        return True

    non_empty_lines = [line for line in stripped.splitlines() if line.strip()]
    if len(non_empty_lines) <= 2:
        return True
    return False
