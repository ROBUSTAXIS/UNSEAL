@echo off
rem 08_translate の _generate_base.bat で 10_all_steps にコピー済みの環境に対して
rem translate,evaluate を実行する。

rem ※このファイルは直接ダブルクリックせず、各ファイル用バッチから呼び出されます。
setlocal

set SCRIPT_DIR=%~dp0
set PROJECT_ROOT=%SCRIPT_DIR%..\..\..\
set VENV_PYTHON=%PROJECT_ROOT%src\unseal\.venv\Scripts\python.exe
set TEST_SPEC=%PROJECT_ROOT%test_spec
set OUTPUT_DIR=%TEST_SPEC%\tmp_test\10_all_steps

rem 外部からの第1引数（ファイル名）を変数にセット
set INPUT_FILE=%~1

if not exist "%VENV_PYTHON%" (
    echo [ERROR] .venv not found: %VENV_PYTHON%

    exit /b 1
)

if not exist "%OUTPUT_DIR%\%INPUT_FILE%" (
    echo [ERROR] project not found: %OUTPUT_DIR%\%INPUT_FILE%
    echo         Run 08_translate\generate_all.bat first.

    exit /b 1
)

echo [1/2] unseal run --step translate ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step translate
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step translate failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [2/2] unseal run --step evaluate ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step evaluate
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step evaluate failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo --------------------------------------------------
echo Done: %OUTPUT_DIR%\%INPUT_FILE%
echo --------------------------------------------------
