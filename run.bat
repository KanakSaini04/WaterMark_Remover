@echo off
title Offline Watermark Remover
cd /d "%~dp0"
"C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe" app.py
if errorlevel 1 (
    echo.
    echo App exited with an error. Check packages in Python 3.12.
    pause
)
