@echo off
rem Mo tiep so dang do. Cua so tu thu nho xuong thanh tac vu; dong no la tat app.
cd /d "%~dp0"
if "%1"=="chay" goto chay
start "SHELFMATE DANG CHAY - DUNG DONG CUA SO NAY" /min cmd /c ""%~f0" chay"
exit /b

:chay
title SHELFMATE DANG CHAY - DUNG DONG CUA SO NAY
py chay_web.py --tiep
if errorlevel 1 (
  start "ShelfMate bi loi" cmd /k "echo ShelfMate da dung vi loi. Mo cua so nho ben duoi, chup man hinh gui cho Claude."
  pause
)
