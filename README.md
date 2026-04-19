# PDF to Bengali Text Extraction System

End-to-end full-stack application for extracting Bengali text from multi-page PDF files using a fully local and free OCR pipeline.

## Features

- Upload and process multi-page PDF files
- Bengali OCR using Tesseract (`ben` language model)
- PDF to image conversion with configurable DPI
- Basic preprocessing (grayscale, denoise, threshold, upscale)
- Text aggregation with page order preservation
- Page-wise output display in UI
- Synchronous processing endpoint (`/process`)
- Background job mode with progress (`/jobs/process`, `/jobs/{job_id}`)
- Download extracted output as `.txt` and `.pdf`
- Streaming-style page processing for very large PDFs (low memory footprint)
- Large-document safe job status (preview in API, full output in files)
- Local/offline deployment friendly

## Architecture

```text
React Frontend
    -> FastAPI Backend
        -> PDF to Images (pdf2image + Poppler or pypdfium2 fallback)
        -> Preprocessing (Pillow)
        -> OCR (Tesseract + ben)
        -> Aggregation + Export
    -> JSON Response / Downloadable Files
```

## Project Structure

```text
PDF OCR/
  backend/
    main.py
    requirements.txt
    .env.example
    services/
      config.py
      pipeline.py
      pdf_to_image.py
      preprocess.py
      ocr.py
      aggregator.py
      exporters.py
      storage.py
      job_queue.py
      schemas.py
  frontend/
    package.json
    index.html
    vite.config.js
    src/
      App.jsx
      api.js
      styles.css
```

## Prerequisites

### Required (All Free)

- Python 3.10+
- Node.js 18+
- Tesseract OCR
- Bengali language data (`ben.traineddata`)
- Poppler (optional when `PDF_RENDERER=auto`, required when `PDF_RENDERER=poppler`)

### Windows setup notes

1. Install Tesseract and Bengali language pack.
2. Install Poppler for Windows (optional but recommended).
3. Add both to `PATH`, or set these env vars:
   - `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe`
   - `POPPLER_PATH=C:\path\to\poppler\Library\bin`
   - `BENGALI_FONT_PATH=C:\Windows\Fonts\Nirmala.ttf` (optional for better Bangla PDF export)

## Backend Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn main:app --reload
```

Backend runs at: `http://127.0.0.1:8000`

## One-click launcher / EXE

If you do not want to run backend/frontend commands manually:

- Local launcher (no packaging): double-click `run_local.bat`
- Build a single Windows EXE: run `build_exe.bat`

Then run:

- `dist\PDF_Bengali_OCR.exe`

The EXE starts backend internally and opens browser automatically.
See `EXE_GUIDE.md` for full details.

## Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at: `http://127.0.0.1:5173`

## API Endpoints

### Health

- `GET /health`

### Synchronous OCR

- `POST /process`
- Form-data:
  - `file`: PDF
  - `ocr_lang`: default `ben`

Response:

```json
{
  "text": "...",
  "pages": 4,
  "page_texts": ["...", "...", "...", "..."]
}
```

### Background OCR

- `POST /jobs/process` -> returns `job_id`
- `GET /jobs/{job_id}` -> status and progress
- `GET /jobs/{job_id}/text` -> full extracted text
- `GET /jobs/{job_id}/pages` -> full page-wise texts from output file
- `GET /jobs/{job_id}/download/txt`
- `GET /jobs/{job_id}/download/pdf`

Job status response:

```json
{
  "job_id": "...",
  "status": "processing",
  "progress": 42,
  "message": "Processed page 2/5",
  "text": "...preview...",
  "pages": null,
  "page_texts": ["...preview pages..."],
  "has_full_text": true,
  "text_truncated": true,
  "page_texts_truncated": true,
  "outputs": null
}
```

## Configuration

Use `backend/.env`:

- `MAX_UPLOAD_MB` (default: `1024`)
- `PDF_DPI` (default: `300`)
- `OCR_RETRY_DPI` (default: `450`)
- `OCR_MIN_PAGE_CHARS` (default: `80`)
- `PDF_RENDERER` (default: `auto`, values: `auto`, `poppler`, `pypdfium2`)
- `OCR_LANG` (default: `ben`)
- `OCR_OEM` (default: `1`)
- `OCR_ACCURACY_MODE` (default: `max`, values: `fast`, `balanced`, `max`)
- `OCR_PSM_PRIMARY` (default: `6`)
- `OCR_PSM_FALLBACK` (default: `11`)
- `WORKER_THREADS` (default: `2`)
- `STATUS_TEXT_CHAR_LIMIT` (default: `200000`)
- `STATUS_PAGE_PREVIEW_LIMIT` (default: `30`)
- `TESSERACT_CMD` (optional)
- `TESSDATA_PREFIX` (optional, useful if language files are not found)
- `POPPLER_PATH` (optional)
- `BENGALI_FONT_PATH` (optional)
- `CORS_ORIGINS`

Recommended for 400-500 pages:

- Use **Background OCR mode** in frontend
- Keep `PDF_DPI=300` (raise only if accuracy is poor)
- Keep enough free disk space in `backend/temp` and `backend/outputs`
- Increase `MAX_UPLOAD_MB` as needed (default now `1024`)

## Error Handling

- Invalid file type -> `400`
- Oversized PDF -> `400`
- Missing conversion/OCR dependencies -> `500`
- Invalid `job_id` -> `404`

## Limitations

- OCR quality depends on scan quality and preprocessing
- Handwritten Bengali is unreliable with baseline Tesseract
- Complex layouts (tables, columns) can lose structure
- Exported PDF uses simple encoding fallback for portability

Note: if PDF export fails for a specific document layout, TXT output is still generated and processing continues.

## Free/Offline Guarantee

This implementation uses open-source tools only and can run fully on your local PC with no external API usage limits.
