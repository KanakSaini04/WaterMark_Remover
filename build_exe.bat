@echo off
title Build Watermark Studio EXE
cd /d "%~dp0"
"C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe" -m PyInstaller ^
  --noconfirm --clean --windowed --onedir ^
  --name "WatermarkStudio" ^
  --paths "src" ^
  --icon "assets\app_icon.ico" ^
  --add-data "assets;assets" ^
  --collect-all customtkinter ^
  --collect-all rapidocr_onnxruntime ^
  src\app.py
if exist "models\lama_fp32.onnx" (
  if not exist "dist\WatermarkStudio\_internal\models" mkdir "dist\WatermarkStudio\_internal\models"
  copy /Y "models\lama_fp32.onnx" "dist\WatermarkStudio\_internal\models\lama_fp32.onnx" >nul
)
echo.
echo Build complete: dist\WatermarkStudio\WatermarkStudio.exe
pause
