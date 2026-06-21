@echo off
rem Ollama 環境構築
rem Ollama のインストール確認 + UNSEAL で使用するモデルを pull する。

setlocal

rem --- Ollama インストール確認 ---
where ollama >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Ollama is not installed.
    echo.
    echo   1. https://ollama.com から OllamaSetup.exe をダウンロード
    echo   2. インストール実行
    echo   3. ターミナルを再起動
    echo   4. このスクリプトを再実行
    echo.
    pause
    exit /b 1
)

echo Ollama found:
ollama --version
echo.

rem --- モデル pull ---
echo [1/2] Pulling gemma3:12b ...
ollama pull gemma3:12b
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to pull gemma3:12b
    pause
    exit /b 1
)

echo [2/2] Pulling translategemma:12b ...
ollama pull translategemma:12b
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to pull translategemma:12b
    pause
    exit /b 1
)

echo ==================================================
echo Done. Installed models:
ollama list
echo ==================================================
pause
