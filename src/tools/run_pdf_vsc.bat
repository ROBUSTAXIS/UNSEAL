@echo off
rem UNSEAL プロジェクト初期化 + VS Code 起動
rem
rem 使い方: このファイルを PDF と同じフォルダにコピーしてダブルクリック。
rem   → フォルダ内の PDF を検出し、unseal init を実行する。
rem   → VS Code でプロジェクトを開く（Claude Code が使える状態）。
rem
rem 環境変数 UNSEAL_HOME に UNSEAL のインストール先を設定しておくこと。
rem   set UNSEAL_HOME=D:\UserLink\Sekino\Documents\Training\UNSEAL

setlocal enabledelayedexpansion

rem --- venv を探す ---
set SCRIPT_DIR=%~dp0

rem src\tools\ から実行した場合
set VENV_DIR=%SCRIPT_DIR%..\unseal\.venv
if exist "%VENV_DIR%\Scripts\python.exe" goto :found_venv

rem コピー先から実行した場合（UNSEAL_HOME を参照）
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

rem --- PDF を探す ---
set PDF_COUNT=0
set PDF_FILE=
for %%f in ("%~dp0*.pdf") do (
    set /a PDF_COUNT+=1
    set PDF_FILE=%%f
)

if %PDF_COUNT%==0 (
    echo [ERROR] PDF not found in %~dp0
    echo   このフォルダに PDF を置いてから実行してください。
    pause
    exit /b 1
)

if %PDF_COUNT% gtr 1 (
    echo [ERROR] Multiple PDFs found in %~dp0
    echo   PDF は1つだけにしてください。
    pause
    exit /b 1
)

rem --- init ---
echo ==================================================
echo UNSEAL init: %PDF_FILE%
echo ==================================================
%UNSEAL% init "%PDF_FILE%"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] init failed.
    pause
    exit /b 1
)

rem --- プロジェクトフォルダ特定 ---
for %%f in ("%PDF_FILE%") do set PROJECT_NAME=%%~nf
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
