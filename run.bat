@echo off
setlocal

rem True-To-Cost local launcher
rem Starts the backend first, then the Vite frontend, and opens the app.

set "ROOT=%~dp0"
set "PYTHON=%ROOT%.venv\Scripts\python.exe"
set "VITE_API_PROXY_TARGET=http://127.0.0.1:3801"

if not exist "%PYTHON%" (
    echo [ERROR] Python virtual environment not found:
    echo         %PYTHON%
    echo Create the root .venv and install backend requirements first.
    pause
    exit /b 1
)

if not exist "%ROOT%frontend\node_modules" (
    echo [ERROR] Frontend dependencies not found:
    echo         %ROOT%frontend\node_modules
    echo Run "npm install" inside the frontend folder first.
    pause
    exit /b 1
)

netstat -ano | findstr /R /C:":3801 .*LISTENING" >nul
if errorlevel 1 (
    echo Starting True-To-Cost backend on http://127.0.0.1:3801 ...
    start "True-To-Cost Backend" /b /D "%ROOT%" "%PYTHON%" -m uvicorn app.main:app --app-dir "%ROOT%backend" --host 127.0.0.1 --port 3801 > backend-startup.log 2>&1
) else (
    echo Backend already running on port 3801.
)

set "BACKEND_READY=0"
for /L %%I in (1,1,20) do (
    netstat -ano | findstr /R /C:":3801 .*LISTENING" >nul
    if not errorlevel 1 (
        set "BACKEND_READY=1"
        goto :backend_ready
    )
    ping 127.0.0.1 -n 2 >nul
)
:backend_ready
if "%BACKEND_READY%"=="0" (
    echo [ERROR] Backend did not become ready on port 3801.
    echo Check the backend process for its startup error.
    exit /b 1
)

netstat -ano | findstr /R /C:":6289 .*LISTENING" >nul
if errorlevel 1 (
    echo Starting True-To-Cost frontend on http://127.0.0.1:6289 ...
    start "True-To-Cost Frontend" /b /D "%ROOT%frontend" cmd.exe /d /c "npm.cmd run dev -- --host 127.0.0.1 --port 6289 > frontend-startup.log 2>&1"
) else (
    echo Frontend already running on port 6289.
)

set "FRONTEND_READY=0"
for /L %%I in (1,1,20) do (
    netstat -ano | findstr /R /C:":6289 .*LISTENING" >nul
    if not errorlevel 1 (
        set "FRONTEND_READY=1"
        goto :frontend_ready
    )
    ping 127.0.0.1 -n 2 >nul
)
:frontend_ready
if "%FRONTEND_READY%"=="0" (
    echo [ERROR] Frontend did not become ready on port 6289.
    echo Check the frontend process for its startup error.
    exit /b 1
)
start "" "http://127.0.0.1:6289/"

echo.
echo True-To-Cost is starting.
echo Frontend: http://127.0.0.1:6289/
echo Backend:  http://127.0.0.1:3801/api/health
echo Keep the two server windows open while using the app.

endlocal
