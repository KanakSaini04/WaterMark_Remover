<div align="center">

<img src="assets/app_icon.png" alt="Watermark Studio Icon" width="96" height="96" />

# Watermark Studio

**Remove and create watermarks for images & PDFs — 100% offline.**

`v1.3.0` · `100% Offline` · `Windows 10/11` · `LaMa AI + RapidOCR` · `Custom Watermarks` · `Images + PDFs` · `setup.exe`

A modern, DaVinci Resolve-style Windows desktop app for **removing watermarks**, **adding custom text/logo watermarks**, **editing & redacting**, and **scrubbing hidden metadata** (`EXIF` / `XMP` / `PDF` history) — **zero cloud calls, nothing ever leaves your PC.**

[Screenshot](#screenshot) · [How to Use](#how-to-use) · [Buttons & Controls](#buttons--controls) · [Shortcuts](#keyboard-shortcuts) · [How It Works](#how-it-works) · [Documentation](#documentation) · [Project Structure](#project-structure)

</div>

## Screenshot

<p align="center">
  <img src="assets/screenshot.png" alt="Watermark Studio v1.3 Modern Blue Desktop UI" width="100%" />
</p>

## Highlights in v1.3.0

- **Modern Blue Dark UI:** Big, crisp **WATERMARK STUDIO** header, rounded buttons & cards, wider Inspector (`338 px`), sleek rounded drop zone with circular `+` badge, and clean `Segoe UI` typography.
- **Full-Window Launch:** Automatically opens **maximized** when launched.
- **Custom Watermark Creator (`MARK` Tab):** Add **Text** or **Logo** (PNG/JPG/WebP with transparency) across **13 placements** — `Full Page (Tiled)`, 9-point anchors, `Top Banner`, `Bottom Banner`, or `Custom X / Y %` — with opacity, scale, angle, spacing, 6 colors, drop shadow, live preview, and PDF all-pages support.
- **Zero-Distortion AI Inpainting:** `LamaOnnxInpainter` runs on a square **1:1 local crop** around the mask so untouched pixels stay bit-exact (`0` drift) with zero stretching.
- **Single-File Installer (`setup.exe`):** One clean standalone Windows installer — installs to `C:\Program Files\Watermark Studio`, creates Desktop & Start Menu shortcuts, registers the Add/Remove Programs uninstaller, and launches automatically.

## How to Use

### 1. Install
1. Double-click **`setup.exe`** in the project folder.
2. Click **Yes** when Windows asks for Administrator permission (UAC).
3. Setup installs to `C:\Program Files\Watermark Studio`, creates your **Desktop** and **Start Menu** shortcuts, registers the uninstaller, and **launches Watermark Studio automatically** in full window.

### 2. Load Files
- **Drag & drop** one or more images, PDFs, or an entire **folder** directly onto the viewer drop zone.
- Or click the **Drop Zone**, click **`Open`**, click **`+ Add`** in the Media Pool, or press **`Ctrl+V`** (or **`Paste`**) to load an image from your clipboard.

### 3. Remove Watermarks (`CLEAN` Tab)
1. **Zoom to inspect:** Hover over any corner and **scroll up** (up to **8×**). Pan with **Right-click drag**, **Middle-click drag**, or **Shift + Left-drag**. Click **`FIT`** to reset.
2. **Select the watermark:**
   - **Manual:** Pick `Brush`, `Box`, or `Eraser` and paint over the watermark.
   - **Auto-Detect (CV):** Choose a preset (`Light / White Text`, `Dark Text / Stamps`, `Corner Logo`, or `Diagonal / Repeated Text`) → adjust **Sensitivity** → click **`DETECT MASK (CV)`**.
   - **Offline OCR:** Optionally enter keywords (e.g., `DRAFT, SAMPLE`) → click **`OCR AUTO-TEXT MASK`**.
3. **Choose engine:** `AI Inpaint (LaMa ONNX)` (best quality), `Fast (OpenCV Telea)` (instant), or `Smooth (OpenCV NS)` (smooth gradients).
4. Click **`APPLY REMOVAL`**. With **Auto-save to Downloads after Apply** enabled, the clean file saves straight to `Downloads\<name>_clean.<ext>` without overwriting existing files.

### 4. Add Custom Watermarks (`MARK` Tab)
1. Switch to **`MARK`** in the Inspector or bottom dock.
2. Pick **`Text`** (e.g., `CONFIDENTIAL`, `© Kanak`) or **`Logo`** (`Choose Logo (PNG/JPG)...` with alpha transparency support).
3. Select **Placement & Section**: `Full Page (Tiled)`, 9-point corners/edges/center, `Top Banner`, `Bottom Banner`, or `Custom X / Y %`.
4. Tune **Opacity** (`5–100%`), **Size / Scale** (`4–60%`), **Angle** (`-90°..+90°`), **Tile Spacing** (`50–250%`), **Color** (`White`, `Black`, `Blue`, `Red`, `Gold`, `Gray`), and **Drop Shadow**.
5. Click **`Live Preview`** to inspect (`Clear` to undo preview), then click **`APPLY WATERMARK`** (applies to all PDF pages if **Apply to all PDF pages** is checked).

### 5. Edit, Redact & Clean PDFs (`EDIT` & `PDF` Tabs)
- **`EDIT` Tab:** `Blur Mask`, `Pixelate`, `↺ 90°`, `↻ 90°`, `Flip H`, `Upscale 2×`, `Auto Trim`, and **Color/Tone Grade** (`Exposure`, `Contrast`, `Sharpness` → **`APPLY TONE GRADE`**).
- **`PDF` Tab:** Enter text → **`CLEAN VECTOR TEXT`** (lossless, no white boxes), **`Strip Stamps & Annotations`**, **`Export Current Page → PNG`**, and **`Flatten PDF (Zero Hidden Layers)`**.

### 6. Compare, Inspect & Export
- Toggle **`Processed`**, **`Split`** (interactive wipe divider), **`Original`**, or **`Mask`** in the viewer bar.
- Click **`Save Compare`** to export a side-by-side Before/After image.
- Click **`Inspect`** in the header to verify `EXIF Tags: 0 (Clean)` and empty PDF history.
- Click **`⬇ Download`** for a quick copy in `Downloads\`, or **`EXPORT`** to pick a custom folder and format (`PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, `PDF`).

## Buttons & Controls

| Area | Button / Control | Function |
| :--- | :--- | :--- |
| **Header Bar** | **`Open`** | Open image(s) or PDF file(s) into Media Pool |
| | **`Batch`** | Clean an entire folder of images offline into `cleaned_output/` |
| | **`Paste`** | Load an image directly from your Windows clipboard |
| | **`Inspect`** | Open metadata privacy inspector (EXIF/XMP/PDF check) |
| | **`EXPORT`** | Save cleaned/watermarked file with custom path & format |
| **Media Pool** | **`+ Add`** / **`Clear`** | Add more files or clear the current Media Pool list |
| **Viewer Top** | **`Processed \| Split \| Original \| Mask`** | Switch preview mode (`Split` gives draggable divider) |
| | **`Save Compare`** | Export a Before/After comparison image |
| | **`Overlay`** | Show or hide the translucent blue mask overlay |
| **Viewer Bottom** | **`−` / `FIT` / `+`** | Zoom out, reset to fit, or zoom in (up to `8×`) |
| | **`◀\|` / `01 / 01` / `\|▶`** | Navigate PDF pages or Media Pool items |
| **Bottom Dock** | **`MEDIA` / `CLEAN` / `MARK` / `EDIT` / `PDF` / `EXPORT`** | Quick workspace switcher synced with Inspector |
| **`CLEAN` Tab** | `Brush` / `Box` / `Eraser`, `Clear Mask`, `Undo` | Draw, box-select, erase, or clear watermark mask |
| | `DETECT MASK (CV)` / `OCR AUTO-TEXT MASK` | Offline automatic mask detection (4 presets + RapidOCR) |
| | `APPLY REMOVAL` / `⬇ Download` / `Reset` | Run selected inpaint engine, download clean copy, or revert |
| **`MARK` Tab** | `Text` / `Logo`, `Placement`, `X / Y %` | Choose watermark source and page/section position |
| | `Opacity` / `Size` / `Angle` / `Spacing` / `Color` / `Drop Shadow` | Style and density controls |
| | `Live Preview` / `Clear` / `APPLY WATERMARK` | Preview on canvas, clear preview, or bake onto image/PDF |
| **`EDIT` Tab** | `Blur Mask`, `Pixelate`, `↺ 90°`, `↻ 90°`, `Flip H`, `Upscale 2×`, `Auto Trim`, `APPLY TONE GRADE` | Privacy redaction, geometry fixes, and color grading |
| **`PDF` Tab** | `CLEAN VECTOR TEXT`, `Strip Stamps & Annotations`, `Export Current Page → PNG`, `Flatten PDF` | Lossless PDF cleanup and page flattening |

## Keyboard Shortcuts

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

## Supported Formats & Engines

| Category | Details |
| :--- | :--- |
| **Formats** | Open & export `PNG`, `JPG`, `WebP`, `TIFF`, `BMP`, and `PDF` (image → PDF supported) |
| **Inpaint Engines** | Local **LaMa ONNX AI** (`208 MB` Apache 2.0, square local crop), OpenCV Telea (fast), OpenCV NS (smooth) |
| **Text Detection** | Offline **RapidOCR** with optional keyword filter + 4 OpenCV CV presets |
| **Watermark Creator** | Custom Text & Logo (with alpha), 13 placements, tiled/section/banner/custom X-Y, PDF multi-page |
| **Privacy Scrub** | Local grain match, `fill=False` PDF redaction, `garbage=4` rebuild, zero EXIF/XMP/IPTC residue |

## Documentation

All detailed manuals and technical specs live inside `docs/`:

- [User Guide](docs/USER_GUIDE.md) — Complete step-by-step manual, buttons & troubleshooting
- [PRD](docs/PRD.md) — Product goals, scope, features & user flow
- [SRS](docs/SRS.md) — Functional (`FR-01..13`) & non-functional (`NFR-01..06`) specs
- [Architecture](docs/ARCHITECTURE.md) — UI, engines, local-crop AI, threading & packaging
- [Changelog](docs/CHANGELOG.md) — Full version history (`v1.0.0` → `v1.3.0`)
- [Contributing](docs/CONTRIBUTING.md) · [Security](docs/SECURITY.md) · [MIT License](LICENSE)

## Project Structure

```text
WaterMark_Remover\
├── setup.exe                   # Single standalone Windows installer (UAC + Desktop icon + auto-launch)
├── README.md                   # Project overview, screenshot, how to use & button guide
├── LICENSE                     # MIT License
├── .gitignore                  # Excludes builds, EXEs, caches & large model weights
├── assets\
│   ├── app_icon.ico            # Multi-size Windows icon (16–256 px)
│   ├── app_icon.png            # README logo (1024×1024)
│   ├── architecture.svg        # Offline pipeline diagram
│   └── screenshot.png          # Live v1.3 modern blue UI screenshot
├── docs\
│   ├── USER_GUIDE.md           # Full step-by-step user manual
│   ├── PRD.md                  # Product Requirements Document
│   ├── SRS.md                  # Software Requirements Specification
│   ├── ARCHITECTURE.md         # Technical architecture
│   ├── CHANGELOG.md            # Version history
│   ├── CONTRIBUTING.md         # Contribution guidelines
│   └── SECURITY.md             # Privacy & security policy
├── src\
│   ├── app.py                  # Desktop app entry point
│   ├── installer.py            # Windows Setup.exe installer source
│   ├── run_tests.py            # Offline end-to-end verification tests
│   ├── requirements.txt        # Python dependencies
│   ├── engine\
│   │   ├── image_engine.py     # LaMa ONNX local-crop, RapidOCR, OpenCV, edits & EXIF scrub
│   │   ├── pdf_engine.py       # PyMuPDF lossless vector clean, flatten & deep scrub
│   │   └── watermark_engine.py # Custom Text/Logo watermark engine (13 placements & styles)
│   └── ui\
│       ├── main_window.py      # Modern blue 3-pane tabbed studio GUI
│       └── canvas_view.py      # Rounded drop zone, 8× zoom-to-cursor, pan & split wipe
└── models\
    └── lama_fp32.onnx          # Local AI model (208 MB, Apache 2.0, gitignored)
```

## Verify Offline

```powershell
python src\run_tests.py
```

---

<div align="center">
  <sub>Built by <b>Kanak</b> · 100% Offline · MIT License</sub>
</div>
