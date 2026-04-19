from __future__ import annotations

import json
from pathlib import Path

from fpdf import FPDF

from .config import settings


def export_txt(output_path: Path, text: str) -> Path:
    output_path.write_text(text, encoding="utf-8")
    return output_path


def export_pdf(output_path: Path, text: str) -> Path:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    if settings.bengali_font_path and Path(settings.bengali_font_path).exists():
        pdf.add_font("Bangla", "", settings.bengali_font_path)
        pdf.set_font("Bangla", size=12)
        content = text
    else:
        pdf.set_font("Arial", size=12)
        content = text.encode("latin-1", errors="replace").decode("latin-1")

    for line in content.splitlines() or [""]:
        safe_line = line
        if not safe_line.strip():
            pdf.multi_cell(0, 8, " ")
            continue

        # Avoid fpdf layout errors on extremely long unbroken text.
        max_chunk = 500
        start = 0
        while start < len(safe_line):
            chunk = safe_line[start : start + max_chunk]
            pdf.multi_cell(0, 8, chunk)
            start += max_chunk
    pdf.output(str(output_path))
    return output_path


def export_page_texts_json(output_path: Path, page_texts: list[str]) -> Path:
    output_path.write_text(json.dumps(page_texts, ensure_ascii=False), encoding="utf-8")
    return output_path
