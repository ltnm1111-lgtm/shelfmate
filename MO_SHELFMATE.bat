@echo off
cd /d "%~dp0"
py cap_nhat.py & py chay_web.py --demo & pause & exit /b
