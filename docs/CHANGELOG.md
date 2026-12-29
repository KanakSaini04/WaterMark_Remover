# Changelog

All notable changes to **Watermark Studio** are documented in this file.

## [1.0.0] - 2026-12-29
### Added
- **Desktop Studio UI:** DaVinci Resolve-style dark 3-pane interface (`Media Pool`, `Viewer Monitor`, `Inspector`) with bottom navigation dock, split-wipe comparison, scroll zoom, and custom embedded icon (`assets/app_icon.ico`).
- **Offline Image Engines:** Manual `Brush` / `Box` / `Eraser` masking, 4 OpenCV auto-detect presets, bundled **RapidOCR** auto-text masking with keyword filter, **LaMa ONNX** local AI inpainting (`208 MB`), OpenCV Telea & Navier-Stokes.
- **Offline PDF Suite:** Repeating text detection, lossless vector text redaction (`fill=False`), stamp/annotation stripping, page navigation, `Apply to all PDF pages`, `Page → PNG`, and `Flatten PDF`.
- **Trace-Free Export & Privacy:** Local grain/texture matching, fresh pixel-only image encoding (`EXIF`/`XMP`/`IPTC`/comment scrub), deep PDF rebuild (`garbage=4, clean=True`, XMP/metadata purge), and built-in `Inspect` metadata verifier.
- **Edit & Workflow Tools:** Blur mask, Pixelate mask, Rotate 90° L/R, Flip H, Auto-Trim borders, Upscale 2×, Exposure/Contrast/Sharpness grade, Drag & Drop, Batch Folder cleaning, and `Save Compare` split-image export.
- **Multi-Format Support:** Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, and `PDF` (image → PDF supported).
- **Packaging & Verification:** Standalone PyInstaller `--onedir` build (`build_exe.bat`), root launcher (`Watermark Studio.lnk`, `run.bat`), `8/8` offline test suite (`src/run_tests.py`), and complete docs (`docs/`).
