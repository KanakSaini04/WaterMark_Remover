# Software Requirements Specification (SRS)

**Project:** Watermark Studio  
**Version:** `1.3.0`  
**Standard:** Simplified IEEE 830 / Desktop Application Spec

---

## 1. System Overview
Watermark Studio is a standalone, offline Windows desktop application built in Python 3.12 with CustomTkinter, OpenCV, Pillow, PyMuPDF, ONNX Runtime (LaMa), and RapidOCR. All computation executes locally on CPU (with optional CUDA execution provider when `onnxruntime-gpu` is installed).

## 2. Functional Requirements

| ID | Requirement | Module |
| :--- | :--- | :--- |
| **FR-01** | Open images (`PNG`, `JPG/JPEG`, `WebP`, `TIFF/TIF`, `BMP`) with Unicode/space Windows paths and automatic EXIF orientation transpose. | `engine/image_engine.py` |
| **FR-02** | Open multi-page PDF documents, render preview pages, navigate pages, and detect repeating watermark text candidates. | `engine/pdf_engine.py` |
| **FR-03** | Support drag-and-drop (files, multiple files, folders) via `windnd` and clipboard image paste via `Ctrl+V`. | `ui/main_window.py` |
| **FR-04** | Provide manual mask creation with adjustable Brush, Rectangle Box, Eraser, Undo, and Reset controls. | `ui/canvas_view.py` |
| **FR-05** | Generate automatic binary watermark masks using 4 offline OpenCV presets with tunable sensitivity and `num_labels <= 6` cluster cap. | `engine/image_engine.py` |
| **FR-06** | Generate automatic text masks using offline RapidOCR with optional comma-separated keyword filtering. | `engine/image_engine.py` |
| **FR-07** | Remove masked regions using **1:1 square local-crop LaMa ONNX** (`512×512`), OpenCV Telea, or OpenCV Navier-Stokes, with optional local grain matching. | `engine/image_engine.py` |
| **FR-08** | Remove PDF annotations/stamps (`stamp`, `watermark`, `freetext`, `ink`) per page and redact vector text (`fill=False`) on current or all pages. | `engine/pdf_engine.py` |
| **FR-09** | Provide privacy & image edit tools: Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim borders, Upscale 2×, and Exposure/Contrast/Sharpness controls. | `engine/image_engine.py` |
| **FR-10** | Support batch auto-cleaning of all supported images in a selected folder into `cleaned_output/`. | `ui/main_window.py` |
| **FR-11** | Provide viewer comparison modes (`Processed`, `Split`, `Original`, `Mask`), shape-safe rendering after geometry edits, `8×` cursor-anchored zoom with pan, and `Save Compare` export. | `ui/canvas_view.py` |
| **FR-12** | Inspect file metadata (`EXIF`, chunks, PDF metadata, XMP presence) and export clean, freshly encoded files with metadata and PDF revision history purged. | `engine/image_engine.py`, `engine/pdf_engine.py` |
| **FR-13** | Create & apply custom **Text** or **Logo** (alpha-preserving) watermarks across 13 placements (`Full Page (Tiled)`, 9-point anchors, `Top/Bottom Banner`, `Custom X / Y %`) with opacity, scale, angle, spacing, 6 colors, drop shadow, live preview, and PDF all-pages support. | `engine/watermark_engine.py` |

## 3. Non-Functional Requirements

| ID | Category | Specification |
| :--- | :--- | :--- |
| **NFR-01** | Privacy / Offline | Zero cloud APIs, zero telemetry, zero outbound network access at runtime. |
| **NFR-02** | Performance | CV Auto-Detect & OpenCV inpaint complete in `< 200 ms`; viewport-slice rendering keeps `8×` zoom responsive; LaMa ONNX runs on a background thread. |
| **NFR-03** | Reliability | Local-crop LaMa preserves untouched pixels (`max_outside_diff=0`); graceful fallback to OpenCV Telea and CPU execution. |
| **NFR-04** | Usability | Modern blue-accented dark matte 3-pane layout (`#3b82f6` / `#60a5fa`), rounded cards/buttons, `20px` header title, and automatic maximized launch. |
| **NFR-05** | Portability | Packaged as a single standalone PyInstaller **`setup.exe`** (`--onefile --windowed --uac-admin`) installing to `C:\Program Files\Watermark Studio` with shortcuts and uninstaller. |
| **NFR-06** | File Safety | Unicode-safe I/O; auto-save to `Downloads\` appends `_2`, `_3` and never overwrites source files. |

## 4. Runtime & Hardware Environment
- **OS:** Windows 10 / 11 (64-bit)
- **RAM:** 8 GB minimum (16 GB recommended for multi-page high-DPI PDFs & LaMa ONNX)
- **Storage:** ~400 MB free (including bundled ONNX Runtime & `208 MB` LaMa model)
- **GPU (Optional):** NVIDIA GPU with CUDA-enabled `onnxruntime-gpu` for accelerated LaMa inference; CPU fallback works out of the box.

## 5. Verification Baseline
- `src/run_tests.py`: `8/8 PASS`
- Custom watermark engine & GUI: `WM_ENGINE_ALL_MODES_OK`, `GUI_MARK_TAB_OK`
- UI modernization check: `GUI_MODERN_OK`
