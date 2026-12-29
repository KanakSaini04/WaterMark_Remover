# User Guide — Watermark Studio v1.3

Complete offline manual for installing, removing watermarks, creating custom watermarks, editing images, and cleaning PDFs.

## 1. Install & Launch
1. Double-click **`setup.exe`** in the project folder.
2. Click **Yes** on the Windows UAC (Administrator) prompt.
3. Setup installs to `C:\Program Files\Watermark Studio`, creates your **Desktop icon** and **Start Menu shortcut**, registers the **Add/Remove Programs** uninstaller, and **opens Watermark Studio maximized automatically**.

No Python installation or internet connection is required.

## 2. Load Files
- **Drag & Drop:** Drop a single file, multiple files, or an entire **folder** onto the center drop zone.
- **Click / Open:** Click anywhere inside the drop zone, click **`Open`** in the header, or click **`+ Add`** in the **Media Pool**.
- **Clipboard Paste:** Copy any screenshot/image and press **`Ctrl+V`** (or click **`Paste`**).

## 3. Viewer Controls (Zoom, Pan & Compare)
- **Zoom to any corner:** Hover your mouse over the corner/detail and **scroll up** (up to **8×**).
- **Pan while zoomed in:** **Right-click drag**, **Middle-click drag**, or **Shift + Left-drag**.
- **Reset zoom:** Click **`FIT`** in the bottom-left viewer bar.
- **View Modes:** Switch between **`Processed`**, **`Split`** (drag the vertical divider line), **`Original`**, and **`Mask`**.
- **Mask Overlay:** Toggle the **`Overlay`** checkbox to show/hide the translucent blue mask.
- **Save Compare:** Click **`Save Compare`** to export a side-by-side Before/After PNG/JPG.

## 4. Remove Watermarks (`CLEAN` Tab)
1. **Select the watermark:**
   - **Manual:** Choose `Brush`, `Box`, or `Eraser` in **MASK TOOLS** (`[` / `]` changes brush size).
   - **Auto-Detect (CV):** Pick `Light / White Text`, `Dark Text / Stamps`, `Corner Logo`, or `Diagonal / Repeated Text`, set **Sensitivity**, and click **`DETECT MASK (CV)`**.
   - **OCR Auto-Text:** Optionally type keywords (e.g., `DRAFT, SAMPLE`) in the filter box and click **`OCR AUTO-TEXT MASK`**.
2. **Choose Inpaint Engine:**
   - **AI Inpaint (LaMa ONNX):** Best quality for textured photos. Uses a **1:1 square local crop** so untouched areas remain pixel-exact with zero stretching.
   - **Fast (OpenCV Telea):** Instant for solid backgrounds and small marks.
   - **Smooth (OpenCV NS):** Best for soft color gradients.
3. **Options:**
   - **Match local grain:** Blends natural noise/texture into the repaired patch.
   - **Scrub EXIF / XMP / PDF history:** Removes hidden metadata on export.
   - **Prefer GPU (CPU Fallback):** Uses CUDA if available, otherwise runs smoothly on CPU.
   - **Auto-save to Downloads after Apply:** Automatically saves `Downloads\<name>_clean.<ext>` (never overwrites; appends `_2`, `_3`, etc.).
4. Click **`APPLY REMOVAL`**, then use **`⬇ Download`** or **`EXPORT`** anytime.

## 5. Add Custom Watermarks (`MARK` Tab)
1. Click **`MARK`** in the top Inspector switcher or bottom dock.
2. **Source (`Text` or `Logo`):**
   - **Text:** Enter your watermark text (e.g., `CONFIDENTIAL`, `© Kanak`).
   - **Logo:** Click **`Choose Logo (PNG/JPG)...`** — PNG/WebP transparency is preserved cleanly.
3. **Placement & Section:** Choose any of 13 modes:
   - `Full Page (Tiled)` (repeating diagonal or grid across the entire image/page)
   - 9-point anchors (`Top Left`, `Top Center`, `Top Right`, `Center Left`, `Center`, `Center Right`, `Bottom Left`, `Bottom Center`, `Bottom Right`)
   - `Top Banner`, `Bottom Banner`
   - `Custom X / Y %` (drag the **X** and **Y** sliders to target any exact section)
4. **Style & Density:** Adjust **Opacity** (`5–100%`), **Size / Scale** (`4–60%`), **Angle** (`-90°..+90°`), **Tile Spacing** (`50–250%`), **Color** (`White`, `Black`, `Blue`, `Red`, `Gold`, `Gray`), and **Drop Shadow**.
5. Click **`Live Preview`** to preview on the canvas (`Clear` removes preview).
6. Click **`APPLY WATERMARK`** to bake it permanently. On PDFs, checking **Apply to all PDF pages** applies it across every page.

## 6. Edit & Privacy Redact (`EDIT` Tab)
- **Privacy Redact:** Paint a mask over faces, emails, phone numbers, or IDs → click **`Blur Mask`** or **`Pixelate`**.
- **Geometry & Upscale:** `↺ 90°`, `↻ 90°`, `Flip H`, `Upscale 2×`, `Auto Trim`.
- **Color / Tone Grade:** Adjust **Exposure**, **Contrast**, **Sharpness** → click **`APPLY TONE GRADE`**.

## 7. PDF Suite (`PDF` Tab)
1. Open or drag & drop any PDF. Use `◀|` / `|▶` (or `←` / `→`) to move between pages.
2. **Lossless Vector Clean (best for digital PDFs):** Enter the watermark text → keep **Apply to all PDF pages** checked if desired → click **`CLEAN VECTOR TEXT`** or **`Strip Stamps & Annotations`**.
3. **Scanned / Image PDFs:** Use the **`CLEAN`** tab mask tools and click **`APPLY REMOVAL`**.
4. **Export / Flatten:** Click **`Export Current Page → PNG`** or **`Flatten PDF (Zero Hidden Layers)`**.
5. Click **`EXPORT`** to save a freshly rebuilt, metadata-scrubbed PDF (`garbage=4, clean=True`).

## 8. Batch Clean & Metadata Inspect
- **Batch Clean:** Click **`Batch`** in the header, select a folder → all images are processed offline into `cleaned_output/`.
- **Inspect:** Click **`Inspect`** in the header to verify `EXIF Tags: 0 (Clean)` and empty PDF history.

## 9. Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+O` | Open image or PDF |
| `Ctrl+V` | Paste image from clipboard |
| `Ctrl+S` | Export / Save As |
| `Ctrl+Z` | Undo last edit |
| `[` / `]` | Decrease / increase brush size |
| `Space` | Toggle Before / After |
| `←` / `→` | Previous / next page or file |

## 10. Troubleshooting
- **Image looks unchanged after removal:** Check that the mask covers the full watermark (toggle **`Overlay`** ON) or switch to `AI Inpaint (LaMa ONNX)`.
- **LaMa AI is slow on CPU:** Use `Fast (OpenCV Telea)` for small solid-background marks, or keep masks tight so the local crop stays fast.
- **Old `setup.exe` cannot be overwritten/deleted:** Close any open Watermark Studio installer window first, then delete the old file.
- **Edges/halos remain:** Increase **Brush Size** slightly (`]`) or paint a slightly wider `Box` and re-apply.
