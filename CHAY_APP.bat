@echo off
REM Nhap dup de chay VNGISDash. Lan dau tu cai thu vien vao .venv (can Internet, 2-5 phut).
cd /d "%~dp0"
title VNGISDash

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo [LOI] May chua co Python. Cai Python 3.12 tai https://www.python.org/downloads/
  echo       nho tich o "Add python.exe to PATH", roi nhap dup lai tep nay.
  start "" https://www.python.org/downloads/
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Lan chay dau: dang cai thu vien, vui long doi 2-5 phut...
  %PY% -m venv .venv
  if errorlevel 1 goto loi
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
  if errorlevel 1 goto loi
)

echo Dang mo ung dung. Trinh duyet se tu mo http://localhost:8000
echo Tat ung dung: dong cua so nay hoac bam Ctrl+C.
".venv\Scripts\python.exe" chay_app.py --mo-trinh-duyet
pause
exit /b 0

:loi
echo.
echo [LOI] Cai dat that bai. Kiem tra ket noi Internet roi nhap dup lai.
echo       Neu van loi: xoa thu muc .venv trong dashboard roi thu lai.
rmdir /s /q .venv 2>nul
pause
exit /b 1
