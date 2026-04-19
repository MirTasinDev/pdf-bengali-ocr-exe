from __future__ import annotations

import asyncio
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import UploadFile

from .config import settings
from .pipeline import run_ocr_from_pdf_path
from .storage import cleanup_path, create_job_workspace


class InMemoryJobQueue:
    def __init__(self) -> None:
        self.jobs: dict[str, dict] = {}
        self.executor = ThreadPoolExecutor(max_workers=settings.worker_threads)

    async def enqueue(self, file: UploadFile, ocr_lang: str) -> str:
        job_id = uuid.uuid4().hex
        workspace = create_job_workspace(job_id)
        pdf_path = workspace / "input.pdf"

        data = await file.read()
        max_bytes = settings.max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            cleanup_path(workspace)
            raise ValueError(f"File is too large. Maximum allowed size is {settings.max_upload_mb} MB.")
        pdf_path.write_bytes(data)

        self.jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 0,
            "message": "Queued",
            "text": None,
            "pages": None,
            "page_texts": None,
            "has_full_text": False,
            "text_truncated": False,
            "page_texts_truncated": False,
            "outputs": None,
        }

        loop = asyncio.get_running_loop()
        loop.create_task(self._run(job_id, pdf_path, ocr_lang, workspace))
        return job_id

    async def _run(self, job_id: str, pdf_path: Path, ocr_lang: str, workspace: Path) -> None:
        def on_progress(progress: int, message: str) -> None:
            job = self.jobs[job_id]
            job["status"] = "processing"
            job["progress"] = progress
            job["message"] = message

        self.jobs[job_id]["status"] = "processing"
        self.jobs[job_id]["message"] = "Starting"

        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(
                self.executor,
                lambda: run_ocr_from_pdf_path(
                    pdf_path=pdf_path,
                    job_id=job_id,
                    ocr_lang=ocr_lang,
                    on_progress=on_progress,
                ),
            )

            job = self.jobs[job_id]
            job["status"] = "done"
            job["progress"] = 100
            job["message"] = "Completed"
            full_text = result["text"]
            text_limit = settings.status_text_char_limit
            job["text"] = full_text[:text_limit]
            job["text_truncated"] = len(full_text) > text_limit
            job["pages"] = result["pages"]
            page_preview_limit = settings.status_page_preview_limit
            job["page_texts"] = result["page_texts"][:page_preview_limit]
            job["page_texts_truncated"] = len(result["page_texts"]) > page_preview_limit
            job["has_full_text"] = True
            job["outputs"] = result["outputs"]
        except Exception as exc:  # noqa: BLE001
            job = self.jobs[job_id]
            job["status"] = "failed"
            job["message"] = str(exc)
        finally:
            cleanup_path(workspace)

    def get(self, job_id: str) -> dict | None:
        return self.jobs.get(job_id)

    def get_output_path(self, job_id: str, kind: str) -> str | None:
        job = self.jobs.get(job_id)
        if not job or job.get("status") != "done":
            return None
        outputs = job.get("outputs") or {}
        path = outputs.get(kind)
        if not path:
            return None
        if not Path(path).exists():
            return None
        return path

    def read_page_texts(self, job_id: str) -> list[str] | None:
        job = self.jobs.get(job_id)
        if not job or job.get("status") != "done":
            return None
        outputs = job.get("outputs") or {}
        page_path = outputs.get("pages_json")
        if not page_path:
            return None
        file_path = Path(page_path)
        if not file_path.exists():
            return None
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [str(item) for item in data]
        except Exception:  # noqa: BLE001
            return None
        return None

    def read_full_text(self, job_id: str) -> str | None:
        job = self.jobs.get(job_id)
        if not job or job.get("status") != "done":
            return None
        outputs = job.get("outputs") or {}
        text_path = outputs.get("txt")
        if not text_path:
            return None
        file_path = Path(text_path)
        if not file_path.exists():
            return None
        try:
            return file_path.read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            return None


job_queue = InMemoryJobQueue()
