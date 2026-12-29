"""
100% Offline Image Watermark Detection, Seamless Removal, Editing & Sanitization Engine.

Supports:
- Manual mask (brush / box / eraser)
- Auto-detection presets (Light/White Text, Dark Text/Stamps, Corner Logo, Diagonal/Repeated Text)
- Removal backends: AI Inpaint (LaMa ONNX), OpenCV Telea, OpenCV NS
- Privacy tools: Blur masked area, Pixelate masked area
- Edit tools: Rotate, Flip, Upscale 2x, Auto-Trim borders, Exposure/Contrast/Sharpness
- Clean pixel-only export: PNG, JPG, WebP, BMP, TIFF, PDF (zero EXIF/XMP/IPTC/C2PA)
- Metadata inspector: verify source metadata vs scrubbed output
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Optional

import cv2
import numpy as np
from PIL import Image

import sys

if getattr(sys, "frozen", False):
    MODELS_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)) / "models"
else:
    MODELS_DIR = Path(__file__).resolve().parent.parent.parent / "models"
LAMA_ONNX_PATH = MODELS_DIR / "lama_fp32.onnx"

SUPPORTED_IMAGE_EXTS = ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.bmp", "*.tif", "*.tiff")


def has_lama_model() -> bool:
    return LAMA_ONNX_PATH.is_file() and LAMA_ONNX_PATH.stat().st_size > 1_000_000


def get_available_providers() -> list[str]:
    try:
        import onnxruntime as ort
        return list(ort.get_available_providers())
    except Exception:
        return ["CPUExecutionProvider"]


def is_cuda_available() -> bool:
    return "CUDAExecutionProvider" in get_available_providers()


class LamaOnnxInpainter:
    """Optional offline LaMa ONNX inpainter (zero network access)."""

    def __init__(self, model_path: Path = LAMA_ONNX_PATH, prefer_gpu: bool = True) -> None:
        self.model_path = model_path
        self.prefer_gpu = prefer_gpu
        self._session = None
        self.active_provider: str = "CPUExecutionProvider"

    def set_prefer_gpu(self, prefer_gpu: bool) -> None:
        if self.prefer_gpu != prefer_gpu:
            self.prefer_gpu = prefer_gpu
            self._session = None  # reload session with requested provider

    def _load(self):
        if self._session is not None:
            return self._session
        import onnxruntime as ort

        available = ort.get_available_providers()
        if self.prefer_gpu and "CUDAExecutionProvider" in available:
            selected = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        else:
            selected = ["CPUExecutionProvider"]
        self._session = ort.InferenceSession(str(self.model_path), providers=selected)
        actual = self._session.get_providers()
        self.active_provider = actual[0] if actual else "CPUExecutionProvider"
        return self._session

    def inpaint(self, image_bgr: np.ndarray, mask: np.ndarray) -> np.ndarray:
        session = self._load()
        orig_h, orig_w = image_bgr.shape[:2]

        bin_mask = (mask > 127).astype(np.uint8) * 255
        if bin_mask.max() == 0:
            return image_bgr.copy()

        bin_mask = cv2.dilate(bin_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)), iterations=1)

        target = 512
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        img_resized = cv2.resize(rgb, (target, target), interpolation=cv2.INTER_AREA)
        mask_resized = cv2.resize(bin_mask, (target, target), interpolation=cv2.INTER_NEAREST)

        img_tensor = np.transpose(img_resized.astype(np.float32) / 255.0, (2, 0, 1))[np.newaxis, ...]
        mask_tensor = (mask_resized > 127).astype(np.float32)[np.newaxis, np.newaxis, ...]

        inputs = session.get_inputs()
        outputs = session.run(None, {inputs[0].name: img_tensor, inputs[1].name: mask_tensor})
        result = np.transpose(outputs[0][0], (1, 2, 0))
        if result.max() <= 1.5:
            result = result * 255.0
        result_bgr = cv2.cvtColor(np.clip(result, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
        result_full = cv2.resize(result_bgr, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)

        alpha = cv2.GaussianBlur((bin_mask > 127).astype(np.float32), (7, 7), 0)[..., np.newaxis]
        blended = result_full.astype(np.float32) * alpha + image_bgr.astype(np.float32) * (1.0 - alpha)
        return np.clip(blended, 0, 255).astype(np.uint8)


_lama_instance: Optional[LamaOnnxInpainter] = None
_ocr_instance = None


def detect_ocr_text_mask(
    image_bgr: np.ndarray,
    keywords: Optional[str] = None,
    pad_px: int = 4,
) -> tuple[np.ndarray, int]:
    """
    Use local offline RapidOCR to detect text regions and build a binary mask.
    If keywords (comma-separated) are provided, only masks matching text boxes.
    Returns (mask_uint8, matched_box_count).
    """
    global _ocr_instance
    h, w = image_bgr.shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)

    from rapidocr_onnxruntime import RapidOCR

    if _ocr_instance is None:
        _ocr_instance = RapidOCR()

    result, _ = _ocr_instance(image_bgr)
    if not result:
        return mask, 0

    kw_list = [k.strip().lower() for k in (keywords or "").split(",") if k.strip()]
    count = 0
    for item in result:
        box, text, _score = item[0], str(item[1] or ""), item[2]
        if kw_list and not any(kw in text.lower() for kw in kw_list):
            continue
        pts = np.array(box, dtype=np.int32)
        cv2.fillPoly(mask, [pts], 255)
        count += 1

    if count > 0 and pad_px > 0:
        k = max(3, int(pad_px) * 2 + 1)
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)), iterations=1)
    return mask, count


def create_before_after_comparison(
    original_bgr: np.ndarray,
    cleaned_bgr: np.ndarray,
    split_pos: float = 0.5,
) -> np.ndarray:
    """Create a crisp Resolve-style Before/After split wipe comparison image."""
    h, w = cleaned_bgr.shape[:2]
    orig = cv2.resize(original_bgr, (w, h), interpolation=cv2.INTER_AREA)
    sx = max(2, min(w - 2, int(w * float(split_pos))))
    out = cleaned_bgr.copy()
    out[:, :sx] = orig[:, :sx]
    # Amber divider line
    cv2.line(out, (sx, 0), (sx, h), (56, 122, 224), max(2, w // 400))
    # Subtle corner labels
    font_scale = max(0.5, min(1.4, w / 900.0))
    thick = max(1, int(font_scale * 2))
    cv2.putText(out, "BEFORE", (18, int(36 * font_scale)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), thick + 2, cv2.LINE_AA)
    cv2.putText(out, "BEFORE", (18, int(36 * font_scale)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (240, 240, 240), thick, cv2.LINE_AA)
    tw, _ = cv2.getTextSize("AFTER", cv2.FONT_HERSHEY_SIMPLEX, font_scale, thick)[0]
    cv2.putText(out, "AFTER", (max(10, w - tw - 18), int(36 * font_scale)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), thick + 2, cv2.LINE_AA)
    cv2.putText(out, "AFTER", (max(10, w - tw - 18), int(36 * font_scale)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (56, 122, 224), thick, cv2.LINE_AA)
    return out


def match_local_texture(
    original_bgr: np.ndarray,
    inpainted_bgr: np.ndarray,
    mask: np.ndarray,
) -> np.ndarray:
    bin_mask = (mask > 127).astype(np.uint8)
    if bin_mask.max() == 0:
        return inpainted_bgr

    outer = cv2.dilate(bin_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
    inner = cv2.dilate(bin_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    ring = (outer > 0) & (inner == 0)
    if int(np.count_nonzero(ring)) < 30:
        return inpainted_bgr

    orig_f = original_bgr.astype(np.float32)
    sigma = float(np.std((orig_f - cv2.GaussianBlur(orig_f, (5, 5), 0))[ring]))
    if sigma < 0.8:
        return inpainted_bgr
    sigma = min(sigma * 0.65, 6.0)

    rng = np.random.default_rng()
    grain = rng.normal(0.0, sigma, size=original_bgr.shape).astype(np.float32)
    noisy_fill = np.clip(inpainted_bgr.astype(np.float32) + grain, 0, 255)
    alpha = cv2.GaussianBlur(bin_mask.astype(np.float32), (7, 7), 0)[..., np.newaxis]
    return np.clip(noisy_fill * alpha + inpainted_bgr.astype(np.float32) * (1.0 - alpha), 0, 255).astype(np.uint8)


def detect_watermark_mask(
    image_bgr: np.ndarray,
    preset: str = "Light / White Text",
    sensitivity: float = 0.5,
) -> np.ndarray:
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    mask = np.zeros((h, w), dtype=np.uint8)
    s = float(np.clip(sensitivity, 0.05, 0.95))

    if preset == "Light / White Text":
        k_size = max(15, int(min(h, w) * 0.035) | 1)
        tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (k_size, k_size)))
        _, th_mask = cv2.threshold(tophat, int(np.interp(s, [0.05, 0.95], [65, 18])), 255, cv2.THRESH_BINARY)
        low_sat = (hsv[:, :, 1] < int(np.interp(s, [0.05, 0.95], [45, 120]))).astype(np.uint8) * 255
        bright = (gray >= int(np.interp(s, [0.05, 0.95], [242, 195]))).astype(np.uint8) * 255
        candidate = cv2.bitwise_and(cv2.bitwise_or(th_mask, bright), low_sat)
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2)))
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(candidate, connectivity=8)
        for i in range(1, num_labels):
            if max(8, int((h * w) * 0.00001)) <= stats[i, cv2.CC_STAT_AREA] <= h * w * 0.08:
                mask[labels == i] = 255

    elif preset == "Dark Text / Stamps":
        k_size = max(15, int(min(h, w) * 0.035) | 1)
        blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (k_size, k_size)))
        _, candidate = cv2.threshold(blackhat, int(np.interp(s, [0.05, 0.95], [80, 25])), 255, cv2.THRESH_BINARY)
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2)))
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(candidate, connectivity=8)
        for i in range(1, num_labels):
            if max(10, int((h * w) * 0.00001)) <= stats[i, cv2.CC_STAT_AREA] <= h * w * 0.06:
                mask[labels == i] = 255

    elif preset == "Corner Logo":
        cw, ch = int(w * 0.22), int(h * 0.16)
        edges = cv2.Canny(gray, 80, 180)
        edge_thresh = np.interp(s, [0.05, 0.95], [0.04, 0.008])
        for (x1, y1, x2, y2) in [(0, 0, cw, ch), (w - cw, 0, w, ch), (0, h - ch, cw, h), (w - cw, h - ch, w, h)]:
            roi_edges = edges[y1:y2, x1:x2]
            if float(np.count_nonzero(roi_edges)) / max(1, roi_edges.size) >= edge_thresh:
                dilated = cv2.dilate(roi_edges, cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11)), iterations=2)
                contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for cnt in contours:
                    if cv2.contourArea(cnt) > 40:
                        bx, by, bw, bh = cv2.boundingRect(cnt)
                        cv2.rectangle(
                            mask,
                            (max(0, x1 + bx - 4), max(0, y1 + by - 4)),
                            (min(w, x1 + bx + bw + 4), min(h, y1 + by + bh + 4)),
                            255,
                            thickness=-1,
                        )

    elif preset == "Diagonal / Repeated Text":
        grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        _, grad_mask = cv2.threshold(grad, int(np.interp(s, [0.05, 0.95], [45, 12])), 255, cv2.THRESH_BINARY)
        low_sat = (hsv[:, :, 1] < int(np.interp(s, [0.05, 0.95], [50, 140]))).astype(np.uint8) * 255
        mask = cv2.dilate(cv2.bitwise_and(grad_mask, low_sat), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=1)

    if mask.max() > 0:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1)
    return mask


def remove_watermark(
    image_bgr: np.ndarray,
    mask: np.ndarray,
    engine: str = "Fast (OpenCV Telea)",
    inpaint_radius: int = 5,
    match_grain: bool = True,
    prefer_gpu: bool = True,
) -> np.ndarray:
    global _lama_instance
    if mask is None or mask.max() == 0:
        return image_bgr.copy()

    bin_mask = (mask > 127).astype(np.uint8) * 255
    result: Optional[np.ndarray] = None
    if engine == "AI Inpaint (LaMa ONNX)" and has_lama_model():
        try:
            if _lama_instance is None:
                _lama_instance = LamaOnnxInpainter(prefer_gpu=prefer_gpu)
            else:
                _lama_instance.set_prefer_gpu(prefer_gpu)
            result = _lama_instance.inpaint(image_bgr, bin_mask)
        except Exception as exc:
            print(f"[LaMa fallback -> OpenCV Telea] {exc}")

    if result is None:
        flag = cv2.INPAINT_NS if "NS" in engine else cv2.INPAINT_TELEA
        result = cv2.inpaint(image_bgr, bin_mask, max(1, int(inpaint_radius)), flag)

    return match_local_texture(image_bgr, result, bin_mask) if match_grain else result


# ── Privacy & Edit Tools ─────────────────────────────────────────────
def blur_masked_region(image_bgr: np.ndarray, mask: np.ndarray, strength: int = 35) -> np.ndarray:
    """Apply smooth Gaussian blur only inside masked pixels."""
    if mask is None or mask.max() == 0:
        return image_bgr.copy()
    k = max(5, int(strength) | 1)
    blurred = cv2.GaussianBlur(image_bgr, (k, k), 0)
    alpha = cv2.GaussianBlur((mask > 127).astype(np.float32), (7, 7), 0)[..., np.newaxis]
    return np.clip(blurred.astype(np.float32) * alpha + image_bgr.astype(np.float32) * (1.0 - alpha), 0, 255).astype(np.uint8)


def pixelate_masked_region(image_bgr: np.ndarray, mask: np.ndarray, block: int = 16) -> np.ndarray:
    """Apply mosaic pixelation only inside masked pixels."""
    if mask is None or mask.max() == 0:
        return image_bgr.copy()
    h, w = image_bgr.shape[:2]
    b = max(4, int(block))
    small = cv2.resize(image_bgr, (max(1, w // b), max(1, h // b)), interpolation=cv2.INTER_LINEAR)
    pix = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    out = image_bgr.copy()
    out[mask > 127] = pix[mask > 127]
    return out


def rotate_image(image_bgr: np.ndarray, clockwise: bool = True) -> np.ndarray:
    code = cv2.ROTATE_90_CLOCKWISE if clockwise else cv2.ROTATE_90_COUNTERCLOCKWISE
    return cv2.rotate(image_bgr, code)


def flip_image(image_bgr: np.ndarray, horizontal: bool = True) -> np.ndarray:
    return cv2.flip(image_bgr, 1 if horizontal else 0)


def upscale_2x(image_bgr: np.ndarray) -> np.ndarray:
    """Clean 2x Lanczos upscale with subtle unsharp mask."""
    h, w = image_bgr.shape[:2]
    up = cv2.resize(image_bgr, (w * 2, h * 2), interpolation=cv2.INTER_LANCZOS4)
    blur = cv2.GaussianBlur(up, (0, 0), 1.2)
    return cv2.addWeighted(up, 1.25, blur, -0.25, 0)


def auto_trim_borders(image_bgr: np.ndarray, tol: int = 12) -> np.ndarray:
    """Trim uniform solid white/black/gray outer margins."""
    h, w = image_bgr.shape[:2]
    border_px = image_bgr[0, 0].astype(np.int16)
    diff = np.max(np.abs(image_bgr.astype(np.int16) - border_px), axis=2)
    ys, xs = np.where(diff > tol)
    if ys.size == 0 or xs.size == 0:
        return image_bgr.copy()
    y1, y2 = max(0, int(ys.min()) - 2), min(h, int(ys.max()) + 3)
    x1, x2 = max(0, int(xs.min()) - 2), min(w, int(xs.max()) + 3)
    return image_bgr[y1:y2, x1:x2].copy()


def adjust_grade(
    image_bgr: np.ndarray,
    exposure: float = 0.0,
    contrast: float = 1.0,
    sharpness: float = 0.0,
) -> np.ndarray:
    """Simple Resolve-style exposure/contrast/sharpness adjustment."""
    out = image_bgr.astype(np.float32) * float(contrast) + float(exposure)
    out = np.clip(out, 0, 255).astype(np.uint8)
    if sharpness > 0.02:
        blur = cv2.GaussianBlur(out, (0, 0), 1.5)
        out = cv2.addWeighted(out, 1.0 + float(sharpness), blur, -float(sharpness), 0)
    return out


# ── Metadata Inspector & Multi-Format I/O ────────────────────────────
def inspect_file_metadata(path: str | os.PathLike) -> Dict[str, str]:
    """Read basic metadata/EXIF/PDF tags for verification before/after scrubbing."""
    p = Path(path)
    info: Dict[str, str] = {"File": p.name, "Size": f"{p.stat().st_size / 1024:.1f} KB"}
    ext = p.suffix.lower()
    if ext == ".pdf":
        import pymupdf as fitz

        doc = fitz.open(str(p))
        info["Pages"] = str(len(doc))
        for k, v in (doc.metadata or {}).items():
            if v:
                info[f"PDF:{k}"] = str(v)[:80]
        xmp = doc.get_xml_metadata()
        info["XMP Present"] = "Yes" if xmp else "No (Clean)"
        doc.close()
    else:
        try:
            with Image.open(p) as im:
                info["Format"] = str(im.format)
                info["Mode/Size"] = f"{im.mode} {im.size[0]}x{im.size[1]}"
                exif = im.getexif()
                info["EXIF Tags"] = str(len(exif)) if exif else "0 (Clean)"
                info_keys = [k for k in im.info.keys() if k not in ("dpi", "gamma", "chromaticity")]
                info["Extra Chunks"] = ", ".join(info_keys[:6]) if info_keys else "None (Clean)"
        except Exception as exc:
            info["Error"] = str(exc)
    return info


def load_image_unicode(path: str | os.PathLike) -> Optional[np.ndarray]:
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is not None:
        return img
    # Fallback via Pillow for TIFF/extra formats
    try:
        with Image.open(path) as im:
            rgb = im.convert("RGB")
            return cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def save_image_unicode(
    path: str | os.PathLike,
    image_bgr: np.ndarray,
    quality: int = 95,
    strip_metadata: bool = True,
) -> bool:
    """Save clean pixel-only image to PNG, JPG, WebP, BMP, TIFF, or single-page PDF."""
    _ = strip_metadata
    p = Path(path)
    ext = p.suffix.lower() or ".png"

    if ext == ".pdf":
        import pymupdf as fitz

        ok, buf = cv2.imencode(".png", image_bgr, [cv2.IMWRITE_PNG_COMPRESSION, 6])
        if not ok:
            return False
        h, w = image_bgr.shape[:2]
        doc = fitz.open()
        page = doc.new_page(width=w, height=h)
        page.insert_image(fitz.Rect(0, 0, w, h), stream=buf.tobytes())
        doc.set_metadata({})
        doc.save(str(p), garbage=4, deflate=True, clean=True)
        doc.close()
        return True

    if ext in (".tif", ".tiff"):
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        Image.fromarray(rgb).save(str(p), format="TIFF", compression="tiff_deflate")
        return True

    params = []
    if ext in (".jpg", ".jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    elif ext == ".webp":
        params = [cv2.IMWRITE_WEBP_QUALITY, quality]
    elif ext == ".png":
        params = [cv2.IMWRITE_PNG_COMPRESSION, 6]
    ok, buf = cv2.imencode(ext, image_bgr, params)
    if not ok:
        return False
    buf.tofile(str(p))
    return True
