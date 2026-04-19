@echo off
setlocal

cd /d "%~dp0"
python build_exe.py

if %ERRORLEVEL% neq 0 (
  echo Build failed.
  exit /b %ERRORLEVEL%
)

echo.
echo Build complete: dist\PDF_Bengali_OCR.exe
endlocal
