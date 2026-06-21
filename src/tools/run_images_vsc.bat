@echo off
rem UNSEAL プロジェクト初期化（画像入力）+ VS Code 起動
rem
rem 使い方: このファイルを画像フォルダと同じ階層にコピーしてダブルクリック。
rem   → フォルダ内の画像ディレクトリを検出し、unseal init --images を実行する。
rem   → VS Code でプロジェクトを開く（Claude Code が使える状態）。
rem
rem フォルダ構成:
rem   作業フォルダ/
rem   ├── run_images_vsc.bat    ← このファイル
rem   └── my_document/          ← 画像フォルダ（.png / .jpg が入っている）
rem
rem 環境変数 UNSEAL_HOME に UNSEAL のインストール先を設定しておくこと。
rem   set UNSEAL_HOME=D:\UserLink\Sekino\Documents\Training\UNSEAL

setlocal enabledelayedexpansion

rem --- venv を探す ---
set SCRIPT_DIR=%~dp0

set VENV_DIR=%SCRIPT_DIR%..\unseal\.venv
if exist "%VENV_DIR%\Scripts\python.exe" goto :found_venv

if defined UNSEAL_HOME (
    set VENV_DIR=%UNSEAL_HOME%\src\unseal\.venv
    if exist "!VENV_DIR!\Scripts\python.exe" goto :found_venv
)

echo [ERROR] .venv not found.
echo   環境変数 UNSEAL_HOME を設定してください。
echo   例: set UNSEAL_HOME=D:\UserLink\Sekino\Documents\Training\UNSEAL
pause
exit /b 1

:found_venv
set UNSEAL="%VENV_DIR%\Scripts\python.exe" -m unseal

rem --- 画像フォルダを探す（画像ファイルを含むサブフォルダを1つ検出）---
set DIR_COUNT=0
set IMAGE_DIR=
for /d %%d in ("%~dp0*") do (
    set HAS_IMAGES=0
    for %%e in ("%%d\*.png" "%%d\*.jpg" "%%d\*.jpeg" "%%d\*.tif" "%%d\*.tiff") do (
        if exist "%%e" set HAS_IMAGES=1
    )
    if !HAS_IMAGES!==1 (
        set /a DIR_COUNT+=1
        set IMAGE_DIR=%%d
    )
)

if %DIR_COUNT%==0 (
    echo [ERROR] No image folder found in %~dp0
    echo   画像ファイル（.png / .jpg）を含むフォルダを置いてから実行してください。
    pause
    exit /b 1
)

if %DIR_COUNT% gtr 1 (
    echo [ERROR] Multiple image folders found in %~dp0
    echo   画像フォルダは1つだけにしてください。
    pause
    exit /b 1
)

rem --- init ---
echo ==================================================
echo UNSEAL init: %IMAGE_DIR%
echo ==================================================
%UNSEAL% init --images "%IMAGE_DIR%"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] init failed.
    pause
    exit /b 1
)

rem --- プロジェクトフォルダ特定 ---
for %%d in ("%IMAGE_DIR%") do set PROJECT_NAME=%%~nd
set PROJECT_DIR=%~dp0%PROJECT_NAME%

rem --- .code-workspace を生成 ---
set WORKSPACE_FILE=%PROJECT_DIR%\%PROJECT_NAME%.code-workspace
echo {"folders": [{"path": "."}]} > "%WORKSPACE_FILE%"

rem --- VS Code で開く ---
echo.
echo Opening VS Code ...
start "" "%WORKSPACE_FILE%"

echo.
echo ==================================================
echo Done. Project: %PROJECT_DIR%\
echo ==================================================
