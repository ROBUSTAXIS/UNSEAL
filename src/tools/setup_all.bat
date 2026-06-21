@echo off
rem UNSEAL 環境一括構築
rem Python venv + 依存パッケージ + Ollama モデルを一括セットアップする。
rem 完了後、環境変数 UNSEAL_HOME をユーザー環境変数に登録する。

setlocal

set SCRIPT_DIR=%~dp0

echo ==================================================
echo [Step 1/3] Python environment setup
echo ==================================================
call "%SCRIPT_DIR%setup_env.bat"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python environment setup failed.
    pause
    exit /b 1
)

echo.
echo ==================================================
echo [Step 2/3] Ollama model setup
echo ==================================================
call "%SCRIPT_DIR%setup_ollama.bat"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Ollama setup failed.
    pause
    exit /b 1
)

echo.
echo ==================================================
echo [Step 3/3] Setting UNSEAL_HOME
echo ==================================================
rem src\tools\ の2階層上がプロジェクトルート
for %%i in ("%SCRIPT_DIR%..\..\") do set UNSEAL_ROOT=%%~fi
rem 末尾の \ を除去
if "%UNSEAL_ROOT:~-1%"=="\" set UNSEAL_ROOT=%UNSEAL_ROOT:~0,-1%

setx UNSEAL_HOME "%UNSEAL_ROOT%"
if %ERRORLEVEL% neq 0 (
    echo [WARNING] Failed to set UNSEAL_HOME. Set it manually:
    echo   setx UNSEAL_HOME "%UNSEAL_ROOT%"
) else (
    echo UNSEAL_HOME = %UNSEAL_ROOT%
)

echo.
echo ==================================================
echo All setup completed.
echo   unseal --help で動作確認してください。
echo ==================================================
pause
