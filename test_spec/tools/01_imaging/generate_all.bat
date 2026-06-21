@echo off
rem 01_imaging: 全テストドキュメントの前提環境を一括生成
cd /d "%~dp0"
python _generate_all.py
pause
