@echo off
rem テスト用中間ファイル生成: glossary テスト前提環境
rem init + imaging + layout + ocr + figure + integrate + markdown を実行し、glossary テストの前提環境を生成する。

rem ※このファイルは直接ダブルクリックせず、各ファイル用バッチから呼び出されます。
setlocal

set SCRIPT_DIR=%~dp0
set PROJECT_ROOT=%SCRIPT_DIR%..\..\..\
set VENV_PYTHON=%PROJECT_ROOT%src\unseal\.venv\Scripts\python.exe
set TEST_SPEC=%PROJECT_ROOT%test_spec
set OUTPUT_DIR=%TEST_SPEC%\tmp_test\07_glossary

rem 外部からの第1引数（ファイル名）を変数にセット
set INPUT_FILE=%~1
set DOC_TYPE=%~2
set DOC_DOMAIN=%~3
set INPUT_PDF=%TEST_SPEC%\%INPUT_FILE%.pdf

if not exist "%VENV_PYTHON%" (
    echo [ERROR] .venv not found: %VENV_PYTHON%

    exit /b 1
)

if not exist "%INPUT_PDF%" (
    echo [ERROR] PDF not found: %INPUT_PDF%

    exit /b 1
)

if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"
if exist "%OUTPUT_DIR%\%INPUT_FILE%" (
    echo Deleting existing output...
    rmdir /s /q "%OUTPUT_DIR%\%INPUT_FILE%"
)

rem オプション文字列の組み立て（引数がある場合のみセット）
set OPT_ARGS=
if not "%DOC_TYPE%"=="" set OPT_ARGS=%OPT_ARGS% --type "%DOC_TYPE%"
if not "%DOC_DOMAIN%"=="" set OPT_ARGS=%OPT_ARGS% --domain "%DOC_DOMAIN%"

echo [1/7] unseal init ...
"%VENV_PYTHON%" -m unseal init "%INPUT_PDF%" -o "%OUTPUT_DIR%" --standalone %OPT_ARGS%
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal init failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [2/7] unseal run --step imaging ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step imaging
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step imaging failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [3/7] unseal run --step layout ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step layout
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step layout failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [4/7] unseal run --step ocr ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step ocr
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step ocr failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [5/7] unseal run --step figure ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step figure
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step figure failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [6/7] unseal run --step integrate ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step integrate
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step integrate failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo [7/7] unseal run --step markdown ...
"%VENV_PYTHON%" -m unseal run "%OUTPUT_DIR%\%INPUT_FILE%" --step markdown
if %ERRORLEVEL% neq 0 (
    echo [ERROR] unseal run --step markdown failed - exit code: %ERRORLEVEL%

    exit /b %ERRORLEVEL%
)

echo --------------------------------------------------
echo Done: %OUTPUT_DIR%\%INPUT_FILE%
echo --------------------------------------------------
