@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM ============================================================
REM DineIQ  Restaurant Growth Intelligence Platform Launcher
REM Portable Windows launcher (no hardcoded project paths)
REM ============================================================

cd /d "%~dp0"
set "PROJECT_DIR=%CD%"
set "PORT=8501"
set "PY_EXE="

echo.
echo ============================================================
echo   DineIQ -- Restaurant Growth Intelligence Platform
echo   Discover Patterns. Measure Potential. Drive Growth.
echo ============================================================
echo.

REM 1. Locate Python environment (prefer dedicated 'dineiq' conda env, then .venv)
where conda >nul 2>nul
if %ERRORLEVEL%==0 (
    for /f "delims=" %%i in ('conda info --base 2^>nul') do set "CONDA_BASE=%%i"
    if exist "!CONDA_BASE!\envs\dineiq\python.exe" set "PY_EXE=!CONDA_BASE!\envs\dineiq\python.exe"
)

if not defined PY_EXE (
    for %%p in (
        "C:\Dev\envs\conda\dineiq\python.exe"
        "%USERPROFILE%\miniconda3\envs\dineiq\python.exe"
        "%USERPROFILE%\anaconda3\envs\dineiq\python.exe"
        "%USERPROFILE%\.conda\envs\dineiq\python.exe"
        "%PROJECT_DIR%\.venv\Scripts\python.exe"
    ) do (
        if not defined PY_EXE if exist %%~p set "PY_EXE=%%~p"
    )
)

if not defined PY_EXE (
    where python >nul 2>nul
    if %ERRORLEVEL%==0 (
        for /f "delims=" %%i in ('where python') do (
            if not defined PY_EXE set "PY_EXE=%%i"
        )
    )
)

if not defined PY_EXE (
    echo [ERROR] No suitable Python interpreter found.
    echo Create the dedicated environment first:
    echo   conda create -n dineiq python=3.12 -y
    echo   conda activate dineiq
    echo   python -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

echo [INFO] Using Python: "%PY_EXE%"

REM 2. Verify required dependencies (no installs on launch)
"%PY_EXE%" -c "import streamlit, pandas, numpy, plotly, sklearn, scipy, pyarrow" >nul 2>nul
if not %ERRORLEVEL%==0 (
    echo [ERROR] One or more required packages are missing in:
    echo         "%PY_EXE%"
    echo Install dependencies once with:
    echo   "%PY_EXE%" -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

REM 3. Verify processed run exists (never silently fall back to demo data)
if not exist "artifacts\current_run.json" (
    echo [WARNING] No verified analytical run found at artifacts\current_run.json.
    echo.
    echo To build from your supplied dataset:
    echo   "%PY_EXE%" -m src.pipelines.build --input "data\raw\restaurants.csv" --policy policy.json
    echo.
    echo To build the clearly labelled synthetic demo fixture explicitly:
    echo   "%PY_EXE%" -m src.pipelines.build --input "data\demo\synthetic_restaurants_demo.csv" --policy policy.json --mode demo
    echo.
    pause
    exit /b 1
)

REM 4. Handle port conflicts gracefully (find first free port between 8501 and 8510)
set "CHOSEN_PORT="
for /L %%P in (8501,1,8510) do (
    if not defined CHOSEN_PORT (
        netstat -ano | findstr ":%%P " | findstr "LISTENING" >nul 2>nul
        if not !ERRORLEVEL!==0 set "CHOSEN_PORT=%%P"
    )
)

if not defined CHOSEN_PORT (
    echo [ERROR] Ports 8501-8510 are all in use. Close an existing server and retry.
    pause
    exit /b 1
)

set "PORT=%CHOSEN_PORT%"
if not "%PORT%"=="8501" (
    echo [INFO] Port 8501 is busy; launching DineIQ on port %PORT%.
)

echo [INFO] Starting DineIQ at http://localhost:%PORT%
echo [INFO] Press Ctrl+C in this window to stop the server.
echo.

REM 5. Launch Streamlit and open browser
start "" "http://localhost:%PORT%"
"%PY_EXE%" -m streamlit run app.py --server.port %PORT% --server.headless true --browser.gatherUsageStats false
if not %ERRORLEVEL%==0 (
    echo.
    echo [ERROR] Streamlit exited with error code %ERRORLEVEL%.
    pause
    exit /b %ERRORLEVEL%
)

endlocal
