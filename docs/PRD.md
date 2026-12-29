# Product Requirements Document (PRD)

**Product:** Watermark Studio  
**Version:** `1.3.0`  
**Owner:** Kanak  
**Platform:** Windows 10 / 11 (x64 Desktop)  
**Mode:** 100% Offline, Local-First

---

## 1. Problem Statement
Users frequently need to **remove** watermarks, stamps, and overlays — or **add** their own custom text/logo watermarks — on images and PDFs without uploading sensitive files to cloud websites, paying subscriptions, or leaving hidden metadata/revision traces behind.

## 2. Product Goals
- Remove watermarks from **images** and **PDFs** completely offline with zero distortion.
- Create & apply **custom text and logo watermarks** (full-page tiled, 9-point anchors, banners, or custom X/Y %).
- Provide a modern, **blue-accented dark desktop studio** workspace that opens maximized with interactive zoom, pan, and before/after comparison.
- Strip hidden metadata (`EXIF`, `XMP`, `IPTC`, `PDF` author/producer/history) on export so outputs are fresh, clean local files.
- Ship as a **single standalone Windows installer (`setup.exe`)** requiring zero Python setup.

## 3. Non-Goals (Out of Scope for v1.3.0)
- Cloud processing, user accounts, or online license checks.
- Video watermark removal.
- Cross-platform macOS/Linux builds.
- Circumvention of DRM or password-locked PDFs.

## 4. Target Users
- Creators, students, designers, and office users needing private, fast cleanup or branding of PDFs and images.
- Developers and privacy-conscious users who refuse cloud file uploads.

## 5. Core Features (v1.3.0)
| Area | Feature | Priority |
| :--- | :--- | :--- |
| **Masking** | Freehand Brush, Rectangle Box, Eraser, Undo, Reset, Clear Mask | P0 |
| **Auto-Detect** | 4 CV presets (Light/White Text, Dark Text/Stamps, Corner Logo, Diagonal/Repeated Text) | P0 |
| **Offline OCR** | RapidOCR text-box detection with optional keyword filter | P1 |
| **Inpainting** | Local **1:1 square-crop LaMa ONNX AI** (`208 MB`), OpenCV Telea, OpenCV Navier-Stokes | P0 |
| **Custom Watermark (`MARK`)** | Text & Logo (with alpha), 13 placements, opacity, scale, angle, spacing, 6 colors, drop shadow, live preview, PDF all pages | P0 |
| **Trace-Free Export** | Local grain/texture matching, `fill=False` PDF redaction, `garbage=4` rebuild, metadata scrub | P0 |
| **PDF Suite** | Page navigator, Apply-to-All pages, vector text clean, stamp strip, `Page → PNG`, `Flatten PDF` | P0 |
| **Edit & Privacy** | Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim, Upscale 2×, Tone Grade | P1 |
| **Workflow** | Drag & Drop (files/folders), Clipboard `Ctrl+V`, Batch Folder clean, `8×` zoom-to-cursor + pan, Split Wipe, Auto-save to Downloads, `Save Compare`, `Inspect` metadata popup | P1 |
| **Formats** | Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, `PDF` (image → PDF supported) | P0 |

## 6. Key User Flow
1. Double-click **`setup.exe`** to install and auto-launch Watermark Studio (maximized).
2. Drag & drop files/folders onto the drop zone, click **`Open`**, or press **`Ctrl+V`**.
3. Remove watermarks in **`CLEAN`** / **`PDF`**, or create custom text/logo watermarks in **`MARK`**.
4. Inspect results via **`8×` zoom**, **`Split`** wipe compare, and **`Inspect`** metadata check.
5. Auto-save directly to `Downloads\`, click **`⬇ Download`**, or click **`EXPORT`**.

## 7. Success Criteria
- Zero outbound network requests during app launch, detection, editing, watermarking, or export.
- All automated offline verification checks in `src/run_tests.py` pass (`8/8`), plus custom watermark engine & GUI checks pass.
- Untouched pixels outside LaMa mask stay bit-exact (`max_outside_diff=0`).
- Single standalone `setup.exe` installs cleanly with blue theme, Desktop/Start Menu shortcuts, and Add/Remove Programs uninstaller.
