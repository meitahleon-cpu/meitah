@echo off
echo.
echo  =============================================
echo   MEITAH CAMPSITE - Starting Server
echo  =============================================
echo.

REM Check Python
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo ERROR: Python not found. Download from https://python.org
    pause
    exit /b 1
)

REM Install Flask if needed
echo Checking Flask...
python -c "import flask" >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo Installing Flask...
    pip install flask
)

REM Start server
cd backend
echo.
echo  Website : http://localhost:5000
echo  Admin   : http://localhost:5000/admin
echo  Login   : admin / meitah@admin2025
echo.
python app.py
pause
