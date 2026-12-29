# Product Requirements Document (PRD)

**Product:** Watermark Studio  
**Version:** `1.0.0`  
**Owner:** Kanak  
**Platform:** Windows 10 / 11 (x64 Desktop)  
**Mode:** 100% Offline, Local-First

---

## 1. Problem Statement
Users frequently need to clean watermarks, stamps, and unwanted overlays from images and PDF documents without uploading sensitive personal or business files to cloud websites, paying subscriptions, or leaving hidden metadata/revision traces behind.

## 2. Product Goals
- Remove watermarks from **images** and **PDFs** completely offline.
- Support both **manual precision** (brush, box, eraser) and **automated detection** (CV presets + offline OCR).
- Provide a clean, **DaVinci Resolve-style** dark desktop workspace with interactive before/after comparison.
- Strip hidden metadata (`EXIF`, `XMP`, `IPTC`, `PDF` author/producer/history) on export so outputs are fresh, clean local files.
- Ship as a standalone Windows `.exe` requiring zero Python setup.

## 3. Non-Goals (Out of Scope for v1.0.0)
- Cloud processing, user accounts, or online license checks.
- Video watermark removal (planned for a future major version if needed).
- Cross-platform macOS/Linux builds in v1.0.0.
- Automatic circumvention of DRM or encrypted PDFs requiring passwords.

## 4. Target Users
- Creators, students, designers, and office users needing private, fast cleanup of PDFs and images.
- Developers and privacy-conscious users who refuse cloud file uploads.

## 5. Core Features (v1.0.0)
| Area | Feature | Priority |
| :--- | :--- | :--- |
| **Masking** | Freehand Brush, Rectangle Box, Eraser, Undo, Reset, Clear Mask | P0 |
| **Auto-Detect** | 4 CV presets (Light/White Text, Dark Text/Stamps, Corner Logo, Diagonal/Repeated Text) | P0 |
| **Offline OCR** | RapidOCR text-box detection with optional keyword filter | P1 |
| **Inpainting** | Local LaMa ONNX AI (`208 MB`), OpenCV Telea, OpenCV Navier-Stokes | P0 |
| **Trace-Free Export** | Local grain/texture matching, `fill=False` PDF redaction, `garbage=4` rebuild, metadata scrub | P0 |
| **PDF Suite** | Page navigator, Apply-to-All pages, vector text clean, stamp strip, `Page → PNG`, `Flatten PDF` | P0 |
| **Edit & Privacy** | Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim, Upscale 2× | P1 |
| **Tone / Grade** | Exposure, Contrast, Sharpness sliders | P2 |
| **Workflow** | Drag & Drop, Batch Folder clean, Split Wipe compare viewer, `Save Compare`, `Inspect` metadata popup | P1 |
| **Formats** | Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, `PDF` (image → PDF supported) | P0 |

## 6. Key User Flow
1. Launch `Watermark Studio.lnk`, `run.bat`, or `dist\WatermarkStudio\WatermarkStudio.exe`.
2. Drag & drop (or open) an image, PDF, or batch folder.
3. Mark watermark via Brush/Box, CV Auto-Detect, OCR Auto-Text Mask, or PDF Vector keyword input.
4. Click `APPLY REMOVAL` (or `Clean Text` / `Strip Stamps`).
5. Inspect result via `Split` wipe compare and optional `Inspect` metadata check.
6. Export clean file with metadata scrubbed.

## 7. Success Criteria
- Zero outbound network requests during app launch, detection, editing, or export.
- All automated offline verification checks in `src/run_tests.py` pass (`8/8`).
- Removed PDF vector text and old metadata keys do not appear in extracted text or raw PDF bytes.
- Standalone `.exe` launches cleanly with embedded custom icon and bundled AI/OCR models.
