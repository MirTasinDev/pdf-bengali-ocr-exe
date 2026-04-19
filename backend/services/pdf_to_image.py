from __future__ import annotations

from pathlib import Path

from pdf2image import convert_from_path, pdfinfo_from_path
from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError, PDFSyntaxError
import pypdfium2 as pdfium

from .config import settings


def _page_count_with_pdfium(pdf_path: Path) -> int:
    try:
        document = pdfium.PdfDocument(str(pdf_path))
        return len(document)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Failed to read PDF metadata.") from exc


def _render_page_with_pdfium(pdf_path: Path, output_path: Path, page_number: int, dpi: int) -> Path:
    try:
        document = pdfium.PdfDocument(str(pdf_path))
        page_index = page_number - 1
        if page_index < 0 or page_index >= len(document):
            raise RuntimeError(f"Page {page_number} is out of range.")
        page = document[page_index]
        scale = max(dpi / 72.0, 1.0)
        bitmap = page.render(scale=scale)
        image = bitmap.to_pil()
        image.save(output_path, format="PNG")
        return output_path
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Failed to render page {page_number}.") from exc


def get_pdf_page_count(pdf_path: Path) -> int:
    if settings.pdf_renderer == "pypdfium2":
        return _page_count_with_pdfium(pdf_path)
    if settings.pdf_renderer == "poppler":
        try:
            info = pdfinfo_from_path(str(pdf_path), poppler_path=settings.poppler_path)
            return int(info.get("Pages", 0))
        except PDFInfoNotInstalledError as exc:
            raise RuntimeError(
                "Poppler not found. Install Poppler and set POPPLER_PATH in backend/.env if needed."
            ) from exc
        except PDFPageCountError as exc:
            raise RuntimeError("Failed to read PDF page count. The file may be corrupted.") from exc

    try:
        info = pdfinfo_from_path(str(pdf_path), poppler_path=settings.poppler_path)
        pages = int(info.get("Pages", 0))
        return pages
    except PDFInfoNotInstalledError as exc:
        if settings.pdf_renderer == "auto":
            return _page_count_with_pdfium(pdf_path)
        raise RuntimeError(
            "Poppler not found. Install Poppler and set POPPLER_PATH in backend/.env if needed."
        ) from exc
    except PDFPageCountError as exc:
        raise RuntimeError("Failed to read PDF page count. The file may be corrupted.") from exc
    except RuntimeError as exc:
        if settings.pdf_renderer == "auto":
            return _page_count_with_pdfium(pdf_path)
        raise


def render_pdf_page(pdf_path: Path, output_path: Path, page_number: int, dpi: int | None = None) -> Path:
    used_dpi = dpi or settings.default_dpi

    if settings.pdf_renderer == "pypdfium2":
        return _render_page_with_pdfium(pdf_path, output_path, page_number, used_dpi)
    if settings.pdf_renderer == "poppler":
        try:
            images = convert_from_path(
                str(pdf_path),
                dpi=used_dpi,
                fmt="png",
                first_page=page_number,
                last_page=page_number,
                poppler_path=settings.poppler_path,
            )
        except PDFInfoNotInstalledError as exc:
            raise RuntimeError(
                "Poppler not found. Install Poppler and set POPPLER_PATH in backend/.env if needed."
            ) from exc
        except PDFSyntaxError as exc:
            raise RuntimeError(f"Failed to render page {page_number}. PDF syntax appears invalid.") from exc
        if not images:
            raise RuntimeError(f"Failed to render page {page_number}.")
        images[0].save(output_path, format="PNG")
        return output_path

    try:
        images = convert_from_path(
            str(pdf_path),
            dpi=used_dpi,
            fmt="png",
            first_page=page_number,
            last_page=page_number,
            poppler_path=settings.poppler_path,
        )
    except PDFInfoNotInstalledError as exc:
        if settings.pdf_renderer == "auto":
            return _render_page_with_pdfium(pdf_path, output_path, page_number, used_dpi)
        raise RuntimeError(
            "Poppler not found. Install Poppler and set POPPLER_PATH in backend/.env if needed."
        ) from exc
    except PDFSyntaxError as exc:
        raise RuntimeError(f"Failed to render page {page_number}. PDF syntax appears invalid.") from exc
    except RuntimeError:
        if settings.pdf_renderer == "auto":
            return _render_page_with_pdfium(pdf_path, output_path, page_number, used_dpi)
        raise
    if not images:
        raise RuntimeError(f"Failed to render page {page_number}.")
    images[0].save(output_path, format="PNG")
    return output_path
