from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from services.config import settings
from services.job_queue import job_queue
from services.pipeline import run_ocr_pipeline
from services.schemas import JobStatusResponse, OCRResponse
from services.storage import ensure_runtime_dirs


app = FastAPI(
    title="PDF to Bengali Text Extraction",
    version="1.0.0",
    description="Offline-first PDF OCR pipeline for Bengali text extraction",
)

def _resolve_frontend_dist() -> Path:
    local_dist = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()
    if local_dist.exists():
        return local_dist
    bundled_dist = (Path(__file__).resolve().parent / "frontend_dist").resolve()
    return bundled_dist


frontend_dist = _resolve_frontend_dist()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    ensure_runtime_dirs()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/process", response_model=OCRResponse)
async def process_pdf_sync(
    file: Annotated[UploadFile, File(...)],
    ocr_lang: Annotated[str, Form()] = settings.default_ocr_lang,
) -> OCRResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        result = await run_ocr_pipeline(file=file, ocr_lang=ocr_lang)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return OCRResponse(**result)


@app.post("/jobs/process")
async def process_pdf_async(
    file: Annotated[UploadFile, File(...)],
    ocr_lang: Annotated[str, Form()] = settings.default_ocr_lang,
) -> dict[str, str]:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        job_id = await job_queue.enqueue(file=file, ocr_lang=ocr_lang)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"job_id": job_id, "status": "queued"}


@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str) -> JobStatusResponse:
    job = job_queue.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return JobStatusResponse(**job)


@app.get("/jobs/{job_id}/download/txt")
def download_txt(job_id: str) -> FileResponse:
    path = job_queue.get_output_path(job_id, "txt")
    if path is None:
        raise HTTPException(status_code=404, detail="Text output not found.")
    return FileResponse(path=path, media_type="text/plain", filename=Path(path).name)


@app.get("/jobs/{job_id}/download/pdf")
def download_pdf(job_id: str) -> FileResponse:
    path = job_queue.get_output_path(job_id, "pdf")
    if path is None:
        raise HTTPException(status_code=404, detail="PDF output not found.")
    return FileResponse(path=path, media_type="application/pdf", filename=Path(path).name)


@app.get("/jobs/{job_id}/pages")
def get_job_pages(job_id: str) -> dict[str, list[str]]:
    page_texts = job_queue.read_page_texts(job_id)
    if page_texts is None:
        raise HTTPException(status_code=404, detail="Page-wise output not found.")
    return {"page_texts": page_texts}


@app.get("/jobs/{job_id}/text")
def get_job_text(job_id: str) -> dict[str, str]:
    text = job_queue.read_full_text(job_id)
    if text is None:
        raise HTTPException(status_code=404, detail="Text output not found.")
    return {"text": text}


if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
