<div align="center">

<img src="assets/app_icon.png" alt="Watermark Studio Icon" width="96" height="96" />

# Watermark Studio

**Remove watermarks from images and PDFs. 100% offline.**

`v1.0.0` · `100% Offline` · `Windows 10/11` · `LaMa AI + RapidOCR` · `Images + PDFs` · `Standalone EXE`

A DaVinci Resolve-style Windows desktop app for removing watermarks, editing images, scrubbing hidden metadata (EXIF/XMP/PDF history), and exporting fresh local files — **zero cloud calls, nothing leaves your PC.**

[Quick Start](#quick-start) · [How It Works](#how-it-works) · [Tools & Formats](#tools--formats) · [Docs](docs/PRD.md) · [Project Structure](#project-structure) · [Rebuild EXE](#rebuild-watermarkstudioexe-optional)

</div>

---

## Documentation

- [PRD](docs/PRD.md) — Product goals, scope, features & user flow
- [SRS](docs/SRS.md) — Functional (`FR-01..12`) & non-functional (`NFR-01..06`) specs
- [Architecture](docs/ARCHITECTURE.md) — UI, engines, threading, sanitization & packaging
- [User Guide](docs/USER_GUIDE.md) — Step-by-step usage & troubleshooting
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT License](LICENSE)

---

## How It Works

![Watermark Studio Architecture](assets/architecture.svg)

---

## Quick Start

1. Double-click **`dist\WatermarkStudio\WatermarkStudio.exe`** (or run **`run.bat`** from the project folder).
2. **Drag & drop** any image or PDF onto the window — or use **Open Image / Open PDF / Batch** in the top bar.
3. Choose a removal method in the **Inspector**:
   - **Manual:** `Brush`, `Box`, or `Eraser` directly on the viewer.
   - **Auto-Detect (CV):** `Light / White Text`, `Dark Text / Stamps`, `Corner Logo`, or `Diagonal / Repeated Text`.
   - **Offline OCR:** Click **`OCR AUTO-TEXT MASK`** (optional keyword filter like `DRAFT, SAMPLE`).
   - **PDF Vector:** Enter watermark text → **`Clean Text`** or **`Strip Stamps`** (lossless, keeps crisp text).
4. Click **`APPLY REMOVAL`**, compare using **`Split`** wipe mode, then click **`EXPORT`**.
5. Optional: Click **`Inspect`** in the header to verify zero EXIF, XMP, or PDF metadata remains.

---

## Tools & Formats

| Category | Features |
| :--- | :--- |
| **Masking** | Freehand Brush, Rectangle Box, Eraser, Undo, Reset, Clear Mask |
| **Auto-Detect** | 4 offline OpenCV presets + bundled RapidOCR text detection |
| **Inpaint Engines** | Local **LaMa ONNX AI** (`208 MB`), OpenCV Telea (fast), OpenCV NS (smooth) |
| **Clean & Trace-Free** | Local grain matching, `fill=False` PDF redaction, `garbage=4` rebuild, EXIF/XMP/PDF metadata scrub |
| **Edit & Privacy** | Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim borders, Upscale 2× |
| **Tone / Grade** | Exposure, Contrast, and Sharpness sliders |
| **PDF Suite** | Page navigator, Apply to All Pages, Clean Vector Text, Strip Stamps, `Page → PNG`, `Flatten PDF` |
| **Viewer & Export** | DaVinci Resolve-style dark UI, Split Wipe compare, Scroll Zoom, `Save Compare`, Batch Folder clean |
| **Formats** | Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, and `PDF` (image → PDF supported) |

---

## Project Structure

```text
WaterMark_Remover\
├── Watermark Studio.lnk        # Shortcut with custom app icon (launches EXE)
├── run.bat                     # Quick launcher (runs standalone EXE)
├── build_exe.bat               # One-click PyInstaller standalone build
├── README.md                   # Project documentation
├── .gitignore                  # Excludes build/, dist/, *.spec & large model weights
├── assets\
│   ├── app_icon.ico            # Custom multi-size Windows icon (16–256 px)
│   ├── app_icon.png            # README logo (1024×1024)
│   └── architecture.svg        # Pipeline diagram for README
├── src\
│   ├── app.py                  # App entry point
│   ├── run_tests.py            # 8/8 offline end-to-end verification tests
│   ├── requirements.txt        # Python dependencies
│   ├── engine\
│   │   ├── image_engine.py     # LaMa ONNX, RapidOCR, OpenCV, edits & EXIF scrub
│   │   └── pdf_engine.py       # PyMuPDF lossless vector clean, flatten & deep scrub
│   └── ui\
│       ├── main_window.py      # DaVinci Resolve-style 3-pane desktop GUI
│       └── canvas_view.py      # Interactive viewer, split wipe, mask overlay & zoom
└── models\
    └── lama_fp32.onnx          # Local AI model (208 MB, Apache 2.0, gitignored)
```

---

## Rebuild `WatermarkStudio.exe` (Optional)

Run **`build_exe.bat`** or execute:

```powershell
python -m PyInstaller --noconfirm --clean --windowed --onedir `
  --name "WatermarkStudio" `
  --icon "assets\app_icon.ico" `
  --add-data "assets;assets" `
  --collect-all customtkinter `
  --collect-all rapidocr_onnxruntime `
  app.py
```

The standalone build outputs to `dist\WatermarkStudio\WatermarkStudio.exe`. Copy `models\lama_fp32.onnx` into `dist\WatermarkStudio\_internal\models\` for bundled offline AI inpainting (`build_exe.bat` does this automatically).

---

## Verify Offline

```powershell
python run_tests.py
```

Checks CV Auto-Detect, RapidOCR, OpenCV Telea/NS, LaMa ONNX AI inpainting, edit/privacy tools, multi-format EXIF scrubbing, and PDF vector/metadata purging.
