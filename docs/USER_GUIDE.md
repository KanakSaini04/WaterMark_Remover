# User Guide

## 1. Launch the App
- Double-click **`Watermark Studio.lnk`** in the project folder, **or**
- Double-click **`run.bat`**, **or**
- Double-click **`dist\WatermarkStudio\WatermarkStudio.exe`**.

No Python installation or internet connection is required.

## 2. Remove Watermarks from an Image
1. Drag & drop the image onto the window (or click **`Open Image`**).
2. Choose how to select the watermark:
   - **Manual:** Pick `Brush`, `Box`, or `Eraser` in **MASK TOOLS** and paint over the watermark.
   - **Auto-Detect (CV):** Pick a preset (`Light / White Text`, `Dark Text / Stamps`, `Corner Logo`, or `Diagonal / Repeated Text`), adjust **Sensitivity**, and click **`DETECT MASK (CV)`**.
   - **OCR Auto-Text:** Optionally type keywords (e.g., `DRAFT, SAMPLE`) in **OCR filter**, then click **`OCR AUTO-TEXT MASK`**.
3. Pick an engine in **INPAINT ENGINE**:
   - **AI Inpaint (LaMa ONNX):** Best quality for textured photos.
   - **Fast (OpenCV Telea):** Instant for solid backgrounds and small logos.
   - **Smooth (OpenCV NS):** Smooth gradients.
4. Keep **Match local grain** and **Scrub EXIF / XMP / PDF history** checked.
5. Click **`APPLY REMOVAL`**.
6. Drag the vertical line in **`Split`** mode to compare Before/After, then click **`EXPORT`**.

## 3. Remove Watermarks from a PDF
1. Drag & drop the PDF (or click **`Open PDF`**).
2. **If the watermark is real text or a stamp (recommended):**
   - Check the **PDF LOSSLESS VECTOR** box (repeating text is auto-filled when detected).
   - Toggle **Apply to all PDF pages** if needed.
   - Click **`Clean Text`** or **`Strip Stamps`**.
3. **If the PDF is scanned / image-based:**
   - Use **Mask Tools**, **Auto-Detect (CV)**, or **OCR Auto-Text Mask**, then click **`APPLY REMOVAL`**.
4. Optional: click **`Flatten PDF`** to convert all pages to clean flat images with zero hidden layers.
5. Click **`EXPORT`** to save a freshly rebuilt, metadata-scrubbed PDF.

## 4. Extra Tools
- **Blur / Pixelate:** Mask a face, email, or number → click **`Blur Mask`** or **`Pixelate`**.
- **Geometry:** `↺ 90°`, `↻ 90°`, `Flip H`, `Upscale 2×`, `Auto Trim`.
- **Tone / Grade:** Adjust **Exposure**, **Contrast**, **Sharpness** → **`Apply Tone`**.
- **Batch Clean:** Click **`Batch`**, pick a folder → cleaned images save into `cleaned_output/`.
- **Inspect Metadata:** Click **`Inspect`** to verify `EXIF Tags: 0 (Clean)` and empty PDF metadata.
- **Save Compare:** Click **`Save Compare`** in the viewer top bar to export a Before/After image.

## 5. Troubleshooting
- **App doesn't open:** Always launch via `Watermark Studio.lnk` or `run.bat` (which uses the self-contained `.exe`).
- **LaMa AI feels slow:** Switch to `Fast (OpenCV Telea)` for instant cleanup on small marks, or install `onnxruntime-gpu` when running from source on an NVIDIA GPU.
- **Watermark edges remain:** Increase **Brush Size** slightly or paint a slightly wider `Box` over the halo and re-apply.
