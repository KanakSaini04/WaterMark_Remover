<div align="center">

<img src="assets/app_icon.png" alt="Watermark Studio Icon" width="96" height="96" />

# Watermark Studio

**Remove watermarks from images and PDFs. 100% offline.**

`v1.2.0` · `100% Offline` · `Windows 10/11` · `LaMa AI + RapidOCR` · `Images + PDFs` · `setup.exe`

A DaVinci Resolve-style Windows desktop app for removing watermarks, editing images, scrubbing hidden metadata (EXIF/XMP/PDF history), and exporting clean files — **zero cloud calls, nothing leaves your PC.**

[Screenshot](#screenshot) · [How to Use](#how-to-use) · [How It Works](#how-it-works) · [Tools & Formats](#tools--formats) · [Docs](#documentation) · [Project Structure](#project-structure)

</div>

## Screenshot

<p align="center">
  <img src="assets/screenshot.png" alt="Watermark Studio v1.2 Desktop UI" width="100%" />
</p>

## How to Use

### 1. Install
1. Double-click **`setup.exe`** in the project folder.
2. Click **Yes** when Windows asks for Admin permission (UAC).
3. Setup installs to `C:\Program Files\Watermark Studio`, creates your **Desktop icon** and **Start Menu shortcut**, adds an **Uninstall** entry, and **launches the app automatically**.

### 2. Load a File
- **Drag & drop** one or more images, PDFs, or an entire **folder** directly onto the viewer.
- Or click the **Drop Zone**, click **Open**, or press **`Ctrl+V`** (or **Paste**) to load an image from your clipboard.

### 3. Zoom & Select the Watermark
- **Zoom to any corner:** Hover your mouse over that corner and **scroll up** (up to **8×**).
- **Pan around when zoomed in:** **Right-click drag**, **Middle-click drag**, or **Shift + Left-drag**. Click **FIT** to reset.
- Choose a mask method in the **CLEAN** tab:
  - **Manual:** `Brush`, `Box`, or `Eraser` directly on the image.
  - **Auto-Detect (CV):** Pick a preset (`Light / White Text`, `Dark Text / Stamps`, `Corner Logo`, or `Diagonal / Repeated Text`) → **`DETECT MASK (CV)`**.
  - **Offline OCR:** Click **`OCR AUTO-TEXT MASK`** (optional keyword filter like `DRAFT, SAMPLE`).
  - **PDF Vector (PDF tab):** Enter watermark text → **`CLEAN VECTOR TEXT`** or **`Strip Stamps & Annotations`** (lossless).

### 4. Remove & Download
- Click **`APPLY REMOVAL`** — with **Auto-save to Downloads after Apply** enabled, the cleaned file saves straight to `Downloads\<name>_clean.<ext>` automatically (never overwrites).
- Need another copy? Click **`⬇ Download`** anytime, or click **`EXPORT`** to pick a custom location/format.
- Compare results using **`Split`** wipe mode, or click **`Inspect`** in the header to verify zero hidden EXIF/XMP/PDF metadata remains.

### Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+O` | Open image or PDF |
| `Ctrl+V` | Paste image from clipboard |
| `Ctrl+S` | Export / Save As |
| `Ctrl+Z` | Undo last edit |
| `[` / `]` | Decrease / increase brush size |
| `Space` | Toggle Before / After |
| `←` / `→` | Previous / next page or file |

## How It Works

![Watermark Studio Architecture](assets/architecture.svg)

## Tools & Formats

| Category | Features |
| :--- | :--- |
| **Masking** | Freehand Brush (with live cursor ring), Box, Eraser, Undo, Reset, Clear Mask |
| **Auto-Detect** | 4 offline OpenCV presets + bundled RapidOCR text detection |
| **Inpaint Engines** | Local **LaMa ONNX AI** (`208 MB`), OpenCV Telea (fast), OpenCV NS (smooth) |
| **Clean & Trace-Free** | Local grain matching, `fill=False` PDF redaction, `garbage=4` rebuild, EXIF/XMP/PDF metadata scrub |
| **Edit & Privacy** | Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim borders, Upscale 2×, Exposure/Contrast/Sharpness |
| **PDF Suite** | Page navigator, Apply to All Pages, Clean Vector Text, Strip Stamps, `Page → PNG`, `Flatten PDF` |
| **Viewer & Export** | 8× zoom-to-cursor + pan, Split Wipe compare, Auto-save to Downloads, `Save Compare`, Batch Folder clean |
| **Formats** | Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, and `PDF` (image → PDF supported) |

## Documentation

All project docs are organized inside `docs/`:

- [PRD](docs/PRD.md) — Product goals, scope, features & user flow
- [SRS](docs/SRS.md) — Functional (`FR-01..12`) & non-functional (`NFR-01..06`) specs
- [Architecture](docs/ARCHITECTURE.md) — UI, engines, threading, sanitization & packaging
- [User Guide](docs/USER_GUIDE.md) — Detailed usage & troubleshooting
- [Changelog](docs/CHANGELOG.md) · [Contributing](docs/CONTRIBUTING.md) · [Security](docs/SECURITY.md) · [MIT License](LICENSE)

## Project Structure

```text
WaterMark_Remover\
├── setup.exe                   # Standalone Windows installer (UAC + Desktop icon + auto-launch)
├── run.bat                     # Quick launcher (runs standalone EXE)
├── build_exe.bat               # One-click PyInstaller standalone build
├── Watermark Studio.lnk        # Local shortcut with custom app icon
├── README.md                   # Project overview, screenshot & how to use
├── LICENSE                     # MIT License
├── .gitignore                  # Excludes builds, EXEs, caches & large model weights
├── assets\
│   ├── app_icon.ico            # Custom multi-size Windows icon (16–256 px)
│   ├── app_icon.png            # README logo (1024×1024)
│   ├── architecture.svg        # Pipeline diagram for README
│   └── screenshot.png          # Live desktop UI screenshot
├── docs\
│   ├── PRD.md                  # Product Requirements Document
│   ├── SRS.md                  # Software Requirements Specification
│   ├── ARCHITECTURE.md         # Technical architecture
│   ├── USER_GUIDE.md           # Step-by-step user manual
│   ├── CHANGELOG.md            # Version history
│   ├── CONTRIBUTING.md         # Contribution guidelines
│   └── SECURITY.md             # Privacy & security policy
├── src\
│   ├── app.py                  # Desktop app entry point
│   ├── installer.py            # Windows Setup.exe installer source
│   ├── run_tests.py            # Offline end-to-end verification tests
│   ├── requirements.txt        # Python dependencies
│   ├── engine\
│   │   ├── image_engine.py     # LaMa ONNX, RapidOCR, OpenCV, edits & EXIF scrub
│   │   └── pdf_engine.py       # PyMuPDF lossless vector clean, flatten & deep scrub
│   └── ui\
│       ├── main_window.py      # DaVinci Resolve-style 3-pane tabbed GUI
│       └── canvas_view.py      # Drop zone, 8× zoom-to-cursor, pan & split wipe
└── models\
    └── lama_fp32.onnx          # Local AI model (208 MB, Apache 2.0, gitignored)
```

## Rebuild (Optional)

Run **`build_exe.bat`** or execute:

```powershell
python -m PyInstaller --noconfirm --clean --windowed --onedir `
  --name "WatermarkStudio" `
  --paths "src" `
  --icon "assets\app_icon.ico" `
  --add-data "assets;assets" `
  --collect-all customtkinter `
  --collect-all rapidocr_onnxruntime `
  src\app.py
```

Copy `models\lama_fp32.onnx` into `dist\WatermarkStudio\_internal\models\` for bundled offline AI inpainting (`build_exe.bat` does this automatically).

## Verify Offline

```powershell
python src\run_tests.py
```
