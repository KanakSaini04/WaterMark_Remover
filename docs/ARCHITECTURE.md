# Architecture Overview

![Watermark Studio Architecture](../assets/architecture.svg)

## 1. Layered Design
The codebase uses a strict separation between **GUI** (`src/ui/`) and **offline processing engines** (`src/engine/`):

- **`src/app.py`** — Minimal entry point launching `WatermarkRemoverApp`.
- **`src/ui/main_window.py`** — DaVinci Resolve-style 3-pane shell:
  - **Top Header:** Brand mark, active file pill, offline/AI badge, `Open Image`, `Open PDF`, `Batch`, `Inspect`, `EXPORT`.
  - **Left Panel (`MEDIA POOL`):** Loaded image list or clickable PDF page list with `CLEAN` status markers.
  - **Center (`VIEWER MONITOR`):** Mode switcher (`Processed`, `Split`, `Original`, `Mask`), `Overlay` toggle, `Save Compare`, zoom/page transport bar.
  - **Right Panel (`INSPECTOR`):** Stacked cards (`MASK TOOLS`, `AUTO-DETECT`, `INPAINT ENGINE`, `EDIT & PRIVACY TOOLS`, `TONE / GRADE`, `PDF LOSSLESS VECTOR`).
  - **Bottom Dock:** Quick navigation (`MEDIA`, `CLEAN`, `EDIT`, `PDF`, `EXPORT`) + status strip showing live mask coverage %.
- **`src/ui/canvas_view.py`** — Interactive `tk.Canvas` handling coordinate mapping, zoom, mask overlays, freehand/box drawing, and interactive vertical split wipe.
- **`src/engine/image_engine.py`** — Stateless CV/AI/editing pipeline:
  - Model path resolution supports both PyInstaller frozen builds (`_MEIPASS/models/lama_fp32.onnx`) and dev mode (`models/lama_fp32.onnx`).
  - Background threads in `main_window.py` keep the UI responsive during LaMa ONNX, RapidOCR, and batch runs.
  - `save_image_unicode` encodes raw pixel arrays directly so foreign `EXIF`, `XMP`, `IPTC`, and PNG text chunks are omitted.
- **`src/engine/pdf_engine.py`** — PyMuPDF document handler:
  - Vector path: removes annotations/stamps and redacts text with `fill=False` (no opaque white box).
  - Raster path: caches edited page arrays and inserts them into a fresh PDF document.
  - Save path: copies into a brand-new `fitz.Document`, applies `doc.scrub(...)`, clears metadata/XMP, and writes with `garbage=4, deflate=True, clean=True, linear=False`.

## 2. Threading & Safety Model
- Heavy operations (LaMa ONNX inpaint, RapidOCR scan, batch folder processing) run on daemon worker threads and marshal UI updates back via `self.after(0, ...)`.
- Original images and PDFs are kept untouched in memory/disk until the user explicitly exports.

## 3. Packaging Layout
`build_exe.bat` runs PyInstaller (`--onedir --windowed`) with:
- `--paths src`
- `--icon assets\app_icon.ico`
- `--add-data "assets;assets"`
- `--collect-all customtkinter`
- `--collect-all rapidocr_onnxruntime`
- Copies `models\lama_fp32.onnx` into `dist\WatermarkStudio\_internal\models\`
