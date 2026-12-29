# Software Requirements Specification (SRS)

**Project:** Watermark Studio  
**Version:** `1.0.0`  
**Standard:** Simplified IEEE 830 / Industry Desktop Spec

---

## 1. System Overview
Watermark Studio is a standalone, offline Windows desktop application built in Python 3.12 with CustomTkinter, OpenCV, PyMuPDF, ONNX Runtime (LaMa), and RapidOCR. All computation executes locally on CPU (with optional CUDA execution provider when `onnxruntime-gpu` is installed).

## 2. Functional Requirements

| ID | Requirement | Module |
| :--- | :--- | :--- |
| **FR-01** | Open images (`PNG`, `JPG/JPEG`, `WebP`, `TIFF/TIF`, `BMP`) including Unicode/space Windows paths. | `engine/image_engine.py` |
| **FR-02** | Open multi-page PDF documents, render preview pages, navigate pages, and detect repeating header/footer/watermark text candidates. | `engine/pdf_engine.py` |
| **FR-03** | Support drag-and-drop file loading onto the main desktop window via `windnd`. | `ui/main_window.py` |
| **FR-04** | Provide manual mask creation with adjustable Brush, Rectangle Box, Eraser, and Undo/Reset controls. | `ui/canvas_view.py` |
| **FR-05** | Generate automatic binary watermark masks using 4 offline OpenCV presets with tunable sensitivity. | `engine/image_engine.py` |
| **FR-06** | Generate automatic text masks using offline RapidOCR with optional comma-separated keyword filtering. | `engine/image_engine.py` |
| **FR-07** | Remove masked regions using local LaMa ONNX (`512×512`), OpenCV Telea, or OpenCV Navier-Stokes, with optional local grain matching. | `engine/image_engine.py` |
| **FR-08** | Remove PDF annotations/stamps (`stamp`, `watermark`, `freetext`, `ink`) and vector text (`fill=False`) on the current page or all pages. | `engine/pdf_engine.py` |
| **FR-09** | Provide privacy & image edit tools: Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim borders, Upscale 2×, and Exposure/Contrast/Sharpness controls. | `engine/image_engine.py` |
| **FR-10** | Support batch auto-cleaning of all supported images in a selected folder into `cleaned_output/`. | `ui/main_window.py` |
| **FR-11** | Provide viewer comparison modes (`Processed`, `Split`, `Original`, `Mask`), scroll-wheel zoom, and `Save Compare` split-image export. | `ui/canvas_view.py` |
| **FR-12** | Inspect file metadata (`EXIF`, chunks, PDF metadata, XMP presence) and export clean, freshly encoded files with metadata and PDF revision history purged. | `engine/image_engine.py`, `engine/pdf_engine.py` |

## 3. Non-Functional Requirements

| ID | Category | Specification |
| :--- | :--- | :--- |
| **NFR-01** | Privacy / Offline | Zero cloud APIs, zero telemetry, zero outbound network access at runtime. |
| **NFR-02** | Performance | CV Auto-Detect & OpenCV inpaint complete in `< 200 ms` on typical previews; LaMa ONNX CPU runs in a background thread so the UI stays responsive. |
| **NFR-03** | Reliability | Fallback from LaMa ONNX to OpenCV Telea on runtime error; graceful fallback from CUDA to CPU when GPU runtime is unavailable. |
| **NFR-04** | Usability | Flat dark DaVinci Resolve-style 3-pane layout with minimum window size `1080×700` and custom taskbar/EXE icon (`16–256 px`). |
| **NFR-05** | Portability | Packaged as a self-contained `--onedir` PyInstaller Windows build requiring no external Python install. |
| **NFR-06** | File Safety | Unicode-safe I/O via `np.fromfile` / `cv2.imencode().tofile()`; original source files are never overwritten unless the user explicitly selects the same path on export. |

## 4. Runtime & Hardware Environment
- **OS:** Windows 10 / 11 (64-bit)
- **RAM:** 8 GB minimum (16 GB recommended for multi-page high-DPI PDFs & LaMa ONNX)
- **Storage:** ~400 MB free (including bundled ONNX Runtime & `208 MB` LaMa model)
- **GPU (Optional):** NVIDIA GPU with CUDA-enabled `onnxruntime-gpu` for accelerated LaMa inference; CPU fallback works out of the box.

## 5. Verification Baseline
All functional areas are validated by `src/run_tests.py` (`8/8 PASS` baseline on Python 3.12.10, Windows 11).
