@echo off
cd /d "%~dp0"
title LUMIERE Beauty - Full-Stack E-Commerce Server
echo ========================================================
echo   LUMIERE BEAUTY - LUXURY SKINCARE & HAIRCARE ATELIER
echo   Starting Full-Stack Python Flask & SQLite Application
echo ========================================================
echo.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
python app.py
pause
