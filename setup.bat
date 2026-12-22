@echo off
rem One-time setup: Python environment + engines. Run from the PDF Manager folder.
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher "py" tidak ditemukan. Pasang Python 3.12+ dari python.org atau:
  echo     winget install Python.Python.3.14
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Membuat lingkungan Python .venv
  py -3 -m venv .venv || exit /b 1
)

echo [2/3] Memasang paket Python
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || exit /b 1

echo [3/3] Mengunduh dan memverifikasi engine (qpdf, Tesseract, jbig2enc)
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\fetch_engines.ps1" %* || exit /b 1

echo.
echo Selesai. Jalankan "PDF Manager.vbs" untuk membuka aplikasi.
echo Opsional: setup.bat -WithGhostscript   (menambah Ghostscript, AGPL-3.0)
endlocal
