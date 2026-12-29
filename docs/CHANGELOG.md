# Changelog

All notable changes to **Watermark Studio** are documented in this file.

## [1.3.0] - 2026-12-29
### Added
- **Custom Watermark Studio (`MARK` Tab):** New `src/engine/watermark_engine.py` supporting **Text** and **Logo** (PNG/JPG/WebP with alpha transparency), **13 placements** (`Full Page (Tiled)`, 9-point anchors, `Top Banner`, `Bottom Banner`, `Custom X / Y %`), opacity (`5–100%`), scale (`4–60%`), rotation (`-90°..+90°`), tile spacing (`50–250%`), 6 colors (`White`, `Black`, `Blue`, `Red`, `Gold`, `Gray`), drop shadow, live preview, clear preview, and PDF all-pages support.
- **Modern Blue Dark UI:** Replaced all orange accents with crisp blue (`#3b82f6` / `#60a5fa` / `#17253d`), enlarged the **WATERMARK STUDIO** header title (`20px` bold), rounded buttons/cards/drop zone (`8–20px`), added circular `+` drop badge, widened Inspector (`338px`), and upgraded button/checkbox typography.
- **Full-Window Launch:** App automatically opens maximized (`state("zoomed")`) on startup.
- **Direct Download Workflow:** Added `Auto-save to Downloads after Apply` checkbox (default ON, never overwrites `_2`, `_3`) and `⬇ Download` button.
- **8× Zoom-to-Cursor & Pan:** Cursor-anchored scroll zoom with viewport-slice rendering, Right-click/Middle-click/`Shift+Left` pan, and `FIT` reset.

### Fixed
- **Zero-Distortion AI Inpainting:** Rewrote `LamaOnnxInpainter` to operate on a **1:1 square local crop** around the mask instead of squishing the entire image to `512×512` (eliminates distortion; `max_outside_diff=0`).
- **Original / Split Shape Mismatch:** Fixed viewer crash when switching to `Original` or `Split` after geometry edits (`Rotate`, `Upscale 2×`, `Auto Trim`).
- **EXIF Orientation:** Added `ImageOps.exif_transpose()` in `load_image_unicode` so rotated smartphone photos load upright.
- **Auto-Detect Cluster Cap:** Added `num_labels <= 6` cap for corner/logo clustering.
- **PDF Per-Page Annotation Flag:** Fixed `removed_on_page` tracking in `remove_annotations_and_stamps`.
- **UI Typos:** Fixed stray `?` characters in `MARK` tab (`© Kanak`, `-30°`).

### Changed
- **Single Installer Packaging:** Consolidated to a single standalone **`setup.exe`** (`--onefile --windowed --uac-admin`, installs to `C:\Program Files\Watermark Studio`, Desktop & Start Menu shortcuts, Add/Remove Programs uninstaller, auto-launch). Removed redundant `run.bat`, `build_exe.bat`, `Watermark Studio.lnk`, and old `dist*` folders.
- **Docs Structure:** Kept only `README.md` at project root and moved all documentation into `docs/`.

## [1.0.0] - 2026-12-29
### Added
- **Desktop Studio UI:** DaVinci Resolve-style dark 3-pane interface (`Media Pool`, `Viewer Monitor`, `Inspector`) with bottom navigation dock, split-wipe comparison, scroll zoom, and custom embedded icon (`assets/app_icon.ico`).
- **Offline Image Engines:** Manual `Brush` / `Box` / `Eraser` masking, 4 OpenCV auto-detect presets, bundled **RapidOCR** auto-text masking with keyword filter, **LaMa ONNX** local AI inpainting (`208 MB`), OpenCV Telea & Navier-Stokes.
- **Offline PDF Suite:** Repeating text detection, lossless vector text redaction (`fill=False`), stamp/annotation stripping, page navigation, `Apply to all PDF pages`, `Page → PNG`, and `Flatten PDF`.
- **Trace-Free Export & Privacy:** Local grain/texture matching, fresh pixel-only image encoding (`EXIF`/`XMP`/`IPTC`/comment scrub), deep PDF rebuild (`garbage=4, clean=True`, XMP/metadata purge), and built-in `Inspect` metadata verifier.
- **Edit & Workflow Tools:** Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim borders, Upscale 2×, Exposure/Contrast/Sharpness grade, Drag & Drop, Batch Folder cleaning, and `Save Compare` split-image export.
- **Multi-Format Support:** Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, and `PDF` (image → PDF supported).
