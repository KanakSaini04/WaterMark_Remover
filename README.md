# Offline Watermark Remover

100% offline Windows desktop app for cleaning watermarks from **images** and **PDFs**. Zero cloud calls, zero uploads.

## Run
Double-click `run.bat` (or run `python app.py` with Python 3.12).

## Features
- **Images:** Manual Brush / Box / Eraser mask, Auto-Detect presets (Light Text, Dark Text, Corner Logo, Diagonal Text), Batch Folder clean, Before/After toggle, Undo/Reset.
- **PDFs:** Lossless vector text & stamp/annotation removal (keeps crisp text), plus page-by-page or Apply-to-All raster watermark removal.
- **Engines:** Instant OpenCV Telea & Navier-Stokes built in. Optional local AI: drop `lama_fp32.onnx` into `models/` to unlock offline LaMa ONNX inpainting.
