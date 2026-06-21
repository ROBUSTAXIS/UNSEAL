@echo off
rem 08_translate: 全テストドキュメントの前提環境を一括生成
cd /d "%~dp0"
python _generate_all.py
pause