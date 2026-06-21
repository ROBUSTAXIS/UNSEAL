@echo off
rem Clean and rebuild all test data
rem Delete tmp_test entirely and regenerate test data from scratch.

setlocal
set SCRIPT_DIR=%~dp0
set TMP_TEST=%SCRIPT_DIR%..\tmp_test
set VENV_PYTHON=%SCRIPT_DIR%..\..\src\unseal\.venv\Scripts\python.exe

if not exist "%VENV_PYTHON%" (
    echo [ERROR] .venv not found: %VENV_PYTHON%
    pause
    exit /b 1
)

echo ==================================================
echo  UNSEAL Test Data Clean and Rebuild
echo ==================================================

rem --- Delete tmp_test ---
if exist "%TMP_TEST%" (
    echo Deleting: %TMP_TEST%
    rmdir /s /q "%TMP_TEST%"
    if exist "%TMP_TEST%" (
        echo [ERROR] Failed to delete tmp_test. Files may be locked.
        pause
        exit /b 1
    )
    echo Deleted.
) else (
    echo tmp_test not found - skip delete.
)

echo.

rem --- Generate test data for each step ---
for %%S in (01_imaging 02_layout 03_ocr 04_figure 05_integrate 06_markdown 07_glossary 08_translate 09_evaluate 10_all_steps) do (
    echo ==================================================
    echo  %%S: generating...
    echo ==================================================
    cd /d "%SCRIPT_DIR%%%S"
    "%VENV_PYTHON%" _generate_all.py
    if errorlevel 1 (
        echo [ERROR] %%S failed.
        pause
        exit /b 1
    )
    echo.
)

echo ==================================================
echo  ALL DONE
echo ==================================================
pause
