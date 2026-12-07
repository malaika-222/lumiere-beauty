@echo off
cd /d "%~dp0"
echo ========================================================
echo   RUNNING LUMIERE BEAUTY AUTOMATED TEST SUITES
echo ========================================================
echo.
echo [1/3] Running Backend API Tests...
python test_backend.py
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Backend tests failed.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [2/3] Running Full-Stack End-to-End Tests...
python test_e2e.py
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] E2E tests failed.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [3/3] Running Live Server & Image Verification...
python verify_live.py
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Live verification failed.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo ========================================================
echo   ALL LUMIERE BEAUTY TEST SUITES PASSED (3/3 OK)
echo ========================================================
pause
