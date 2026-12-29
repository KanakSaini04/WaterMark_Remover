@echo off
title Watermark Studio
cd /d "%~dp0"
if exist "dist\WatermarkStudio\WatermarkStudio.exe" (
    start "" "dist\WatermarkStudio\WatermarkStudio.exe"
    exit /b 0
)
"C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe" src\app.py
if errorlevel 1 (
    echo.
    echo App exited with an error.
    pause
)
