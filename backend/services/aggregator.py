from __future__ import annotations


def aggregate_pages(page_texts: list[str]) -> str:
    chunks: list[str] = []
    for idx, text in enumerate(page_texts, start=1):
        chunks.append(f"[Page {idx}]\n{text}" if text else f"[Page {idx}]\n")
    return "\n\n".join(chunks).strip()
