@echo off
rem 開発環境構築
rem .venv が無ければ作成し、依存パッケージをインストールする。

setlocal

set SCRIPT_DIR=%~dp0
set SRC_DIR=%SCRIPT_DIR%..\
set VENV_DIR=%SRC_DIR%unseal\.venv
set PYTHON=python

%PYTHON% --version >/dev/null 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] python not found. Install Python 3.11+.
    pause
    exit /b 1
)

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating .venv ...
    %PYTHON% -m venv "%VENV_DIR%"
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Failed to create .venv.
        pause
        exit /b 1
    )
)

set PIP=%VENV_DIR%\Scripts\pip.exe
set VENV_PYTHON=%VENV_DIR%\Scripts\python.exe

echo Upgrading pip ...
"%VENV_PYTHON%" -m pip install --upgrade pip

echo Installing PyTorch ...
"%PIP%" install torch torchvision --index-url https://download.pytorch.org/whl/cu128

echo Installing dependencies ...
cd /d "%SRC_DIR%"
"%PIP%" install -e ".[gpu,dev]"

if %ERRORLEVEL% neq 0 (
    echo [ERROR] Package installation failed.
    pause
    exit /b 1
)

echo --------------------------------------------------
echo Done.
echo   .venv: %VENV_DIR%
echo   Run:   %VENV_PYTHON% -m unseal --help
echo --------------------------------------------------
pause
