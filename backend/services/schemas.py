from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class OCRResponse(BaseModel):
    text: str
    pages: int
    page_texts: list[str]


class JobStatusResponse(BaseModel):
    job_id: str
    status: Literal["queued", "processing", "done", "failed"]
    progress: int
    message: str | None = None
    text: str | None = None
    pages: int | None = None
    page_texts: list[str] | None = None
    has_full_text: bool | None = None
    text_truncated: bool | None = None
    page_texts_truncated: bool | None = None
    outputs: dict[str, str] | None = None
