@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul 2>&1

set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "MODE_PY=%SCRIPT_DIR%\antigravity_mode.py"

if not exist "%MODE_PY%" (
    echo [ERROR] Khong tim thay antigravity_mode.py tai "%SCRIPT_DIR%"
    pause
    exit /b 1
)

call :find_python
if not defined PY_RUN (
    echo [ERROR] Khong tim thay Python 3.8+. Cai dat tai https://www.python.org/downloads/
    pause
    exit /b 1
)

if NOT "%~1"=="" (
    %PY_RUN% -B "%MODE_PY%" %*
    goto :cli_done
)

call :find_ide

:menu
cls
echo ====================================================================
echo   ANTIGRAVITY ANTI HELIUM + BYPASS MANAGER (Windows)
echo ====================================================================
echo   Python : %PY_RUN%
if defined IDE_EXE (
    echo   IDE    : %IDE_EXE%
) else (
    echo   IDE    : [Chua tim thay tu dong]
)
echo --------------------------------------------------------------------
%PY_RUN% -B "%MODE_PY%" status
echo --------------------------------------------------------------------
echo   [1] Cai / Dong bo ANTI Helium + Filter-Bypass (backup ban goc)
echo   [2] Restore lai ban goc truoc khi cai
echo   [3] Kiem tra trang thai (Status)
echo   [4] Chay self-test (14 cases + runtime suite)
echo   [5] Mo Antigravity IDE
echo   [6] Mo AGY Runtime panel (F01-F12)
echo   [7] Xem feature flags (F01-F12)
echo   [0] Thoat
echo --------------------------------------------------------------------
echo.
set "CHOICE="
set /p "CHOICE=Chon che do [0-7]: "

if "%CHOICE%"=="1" (
    echo.
    %PY_RUN% -B "%MODE_PY%" install
    echo.
    echo [OK] Khoi dong lai Antigravity IDE de ap dung thay doi neu dang mo.
    pause
    goto :menu
)
if "%CHOICE%"=="2" (
    echo.
    %PY_RUN% -B "%MODE_PY%" restore
    echo.
    echo [OK] Khoi dong lai Antigravity IDE neu dang mo.
    pause
    goto :menu
)
if "%CHOICE%"=="3" (
    echo.
    %PY_RUN% -B "%MODE_PY%" status
    echo.
    pause
    goto :menu
)
if "%CHOICE%"=="4" (
    echo.
    %PY_RUN% -B "%MODE_PY%" test
    echo.
    pause
    goto :menu
)
if "%CHOICE%"=="5" (
    if defined IDE_EXE (
        echo [..] Dang khoi dong: "%IDE_EXE%"
        powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:IDE_EXE"
    ) else (
        echo [!!] Khong tim thay Antigravity IDE tren may nay. Hay mo thu cong.
    )
    timeout /t 2 >nul
    goto :menu
)
if "%CHOICE%"=="6" (
    echo.
    %PY_RUN% -B "%MODE_PY%" runtime
    echo.
    pause
    goto :menu
)
if "%CHOICE%"=="7" (
    echo.
    %PY_RUN% -B "%MODE_PY%" features
    echo.
    pause
    goto :menu
)
if "%CHOICE%"=="0" exit /b 0
goto :menu

:cli_done
exit /b %ERRORLEVEL%

:find_python
set "PY_RUN="
where python >nul 2>&1 && (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1 && set "PY_RUN=python"
)
if defined PY_RUN exit /b 0
where py >nul 2>&1 && (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1 && set "PY_RUN=py -3"
)
if defined PY_RUN exit /b 0
for %%P in (
    "%LocalAppData%\Programs\Python\Python313\python.exe"
    "%LocalAppData%\Programs\Python\Python312\python.exe"
    "%LocalAppData%\Programs\Python\Python311\python.exe"
    "%LocalAppData%\Programs\Python\Python310\python.exe"
    "%ProgramFiles%\Python313\python.exe"
    "%ProgramFiles%\Python312\python.exe"
    "%ProgramFiles%\Python311\python.exe"
) do (
    if not defined PY_RUN if exist "%%~P" set "PY_RUN="%%~P""
)
exit /b 0

:find_ide
set "IDE_EXE="
for %%P in (
    "%LOCALAPPDATA%\Programs\Antigravity IDE\Antigravity IDE.exe"
    "%ProgramFiles%\Antigravity IDE\Antigravity IDE.exe"
    "%ProgramFiles(x86)%\Antigravity IDE\Antigravity IDE.exe"
    "%USERPROFILE%\scoop\apps\antigravity-ide\current\Antigravity IDE.exe"
    "%LOCALAPPDATA%\Programs\antigravity\Antigravity.exe"
    "%ProgramFiles%\Antigravity\Antigravity.exe"
) do (
    if not defined IDE_EXE if exist "%%~P" set "IDE_EXE=%%~P"
)
exit /b 0
