# EXE Run Guide (No Terminal for Users)

This guide makes the app run as a single `.exe` so you do not need to start backend/frontend manually.

## What end users will do

1. Double-click `PDF_Bengali_OCR.exe`.
2. Browser opens automatically.
3. Upload PDF.
4. Wait for processing.
5. See extracted text.

No terminal command is needed for normal use.

## Build the EXE (one-time on your machine)

From project root, run:

```bat
build_exe.bat
```

Output file:

- `dist\PDF_Bengali_OCR.exe`

## Local run without packaging (for quick test)

Double-click:

- `run_local.bat`

This behaves like the EXE launcher but uses Python directly.

## Runtime data location

When EXE runs, app data is stored in:

- `%LOCALAPPDATA%\PDF_Bengali_OCR`

Includes:

- `.env`
- `outputs\`
- `temp\`
- `uploads\`

## Required external OCR dependency

You still need **Tesseract OCR** installed on Windows.

In `%LOCALAPPDATA%\PDF_Bengali_OCR\.env` set:

```env
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
TESSDATA_PREFIX=C:\Program Files\Tesseract-OCR\tessdata
OCR_LANG=ben
PDF_RENDERER=auto
```

The app now auto-detects common Windows Tesseract paths, but setting `TESSERACT_CMD` is still the safest option.

If Bangla language data is not detected, also add:

```env
TESSDATA_PREFIX=C:\Program Files\Tesseract-OCR\tessdata
```

`PDF_RENDERER=auto` uses Poppler if available, otherwise PDFium fallback (already bundled via Python package).
