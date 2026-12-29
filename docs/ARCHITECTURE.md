# Architecture Overview

![Watermark Studio Architecture](../assets/architecture.svg)

## 1. Layered Design
The codebase separates the **GUI** (`src/ui/`) from **offline processing engines** (`src/engine/`):

- **`src/app.py`** — Minimal entry point launching `WatermarkRemoverApp`.
- **`src/installer.py`** — Standalone blue-themed Windows installer (`--onefile --windowed --uac-admin`) that extracts the bundled payload to `C:\Program Files\Watermark Studio`, creates Desktop & Start Menu shortcuts, registers the Add/Remove Programs uninstaller, and auto-launches the app.
- **`src/ui/main_window.py`** — Modern blue dark 3-pane studio shell (auto-maximized on launch):
  - **Top Header (`58 px`):** `20 px` bold **WATERMARK STUDIO** title, file pill, `OFFLINE • AI READY` badge, `Open`, `Batch`, `Paste`, `Inspect`, and `EXPORT`.
  - **Left Panel (`MEDIA POOL`, `242 px`):** Mini-thumbnail file list with `+ Add`, `Clear`, and PDF page navigation.
  - **Center (`VIEWER MONITOR`):** Mode switcher (`Processed`, `Split`, `Original`, `Mask`), `Overlay` toggle, `Save Compare`, `−` / `FIT` / `+` zoom, and `◀|` / `01 / 01` / `|▶` page transport.
  - **Right Panel (`INSPECTOR`, `338 px`):** Tabbed cards synced with the bottom dock — **`CLEAN`**, **`MARK`**, **`EDIT`**, and **`PDF`**.
  - **Bottom Dock (`48 px`):** Quick workspace switcher (`MEDIA`, `CLEAN`, `MARK`, `EDIT`, `PDF`, `EXPORT`) + status strip showing live mask coverage %.
- **`src/ui/canvas_view.py`** — Interactive `tk.Canvas`:
  - Rounded clickable Drop Zone with circular `+` badge and format pills (`PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, `PDF`).
  - `8×` cursor-anchored zoom with viewport-slice rendering, Right-click/Middle-click/`Shift+Left` pan, and `FIT` reset.
  - Shape-safe `Original`/`Split` rendering after geometry edits.
  - Translucent blue mask overlay (`#3b82f6` / BGR `(246, 130, 59)`), live brush cursor ring, freehand/box drawing, and draggable split wipe.
- **`src/engine/image_engine.py`** — Stateless CV/AI/editing pipeline:
  - Unicode-safe I/O with `ImageOps.exif_transpose()` orientation handling.
  - `LamaOnnxInpainter` using a **1:1 square local crop** around the mask so untouched pixels stay bit-exact (`max_outside_diff=0`).
  - Model path resolution supports both PyInstaller frozen builds (`_MEIPASS/models/lama_fp32.onnx`) and dev mode (`models/lama_fp32.onnx`).
  - `save_image_unicode` encodes raw pixel arrays directly so foreign `EXIF`, `XMP`, `IPTC`, and PNG text chunks are stripped.
- **`src/engine/watermark_engine.py`** — Custom watermark generator:
  - Supports **Text** (Pillow TrueType with drop shadow & 6 colors) and **Logo** (PNG/JPG/WebP with alpha preservation).
  - Supports **13 placements**: `Full Page (Tiled)`, 9-point anchors, `Top Banner`, `Bottom Banner`, and `Custom X / Y %`.
  - Adjustable opacity, scale, rotation angle (`-90°..+90°`), and tile spacing (`50–250%`).
- **`src/engine/pdf_engine.py`** — PyMuPDF document handler:
  - Vector path: removes annotations/stamps per page (`removed_on_page`) and redacts text with `fill=False` (no opaque white box).
  - Raster path: caches edited/watermarked page arrays and inserts them into a fresh PDF document.
  - Save path: copies into a brand-new `fitz.Document`, applies `doc.scrub(...)`, clears metadata/XMP, and writes with `garbage=4, deflate=True, clean=True, linear=False`.

## 2. Theme Tokens
- **Surfaces:** `#121214` (shell), `#18181b` (panel), `#202126` (card), `#2a2b32` (controls), `#2d2e35` (borders)
- **Accents:** `#3b82f6` (primary blue), `#60a5fa` (hover blue), `#38bdf8` (cyan), `#3fa364` (success green)

## 3. Threading & Safety Model
- Heavy operations (LaMa ONNX inpaint, RapidOCR scan, batch folder processing) run on daemon worker threads and marshal UI updates back via `self.after(0, ...)`.
- Original images and PDFs are kept untouched until the user explicitly exports.

## 4. Packaging Layout
A single standalone **`setup.exe`** is built with PyInstaller (`--onefile --windowed --uac-admin`), wrapping the frozen `WatermarkStudio` directory payload (`payload.zip`), `assets\app_icon.ico`, `customtkinter`, `rapidocr_onnxruntime`, and `models\lama_fp32.onnx`.
