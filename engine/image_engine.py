"""
100% Offline Image Watermark Detection & Removal Engine.

Supports:
- Manual mask (brush / box)
- Auto-detection presets:
  * Light / Semi-transparent watermark (white/gray faded text & logos)
  * Dark watermark (dark text/stamps on light backgrounds)
  * Corner logo (high-contrast overlays in image corners)
  * Diagonal / Repeated text (edge-density + morphological text detector)
- Removal backends:
  * OpenCV Telea (fast, instant, 0 MB model)
  * OpenCV Navier-Stokes (smooth gradients)
  * Local LaMa ONNX (optional, loads models/lama_fp32.onnx when present)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
LAMA_ONNX_PATH = MODELS_DIR / "lama_fp32.onnx"


def has_lama_model() -> bool:
    """Return True if a local LaMa ONNX model file exists."""
    return LAMA_ONNX_PATH.is_file() and LAMA_ONNX_PATH.stat().st_size > 1_000_000


class LamaOnnxInpainter:
    """Optional offline LaMa ONNX inpainter (zero network access)."""

    def __init__(self, model_path: Path = LAMA_ONNX_PATH) -> None:
        self.model_path = model_path
        self._session = None

    def _load(self):
        if self._session is not None:
            return self._session
        import onnxruntime as ort

        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        available = ort.get_available_providers()
        selected = [p for p in providers if p in available] or ["CPUExecutionProvider"]
        self._session = ort.InferenceSession(str(self.model_path), providers=selected)
        return self._session

    def inpaint(self, image_bgr: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """Inpaint masked region (mask > 0) using local LaMa ONNX (512x512 tiled/resized)."""
        session = self._load()
        orig_h, orig_w = image_bgr.shape[:2]

        # Ensure binary mask uint8
        bin_mask = (mask > 127).astype(np.uint8) * 255
        if bin_mask.max() == 0:
            return image_bgr.copy()

        # Dilate slightly so edges blend cleanly
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        bin_mask = cv2.dilate(bin_mask, kernel, iterations=1)

        # Resize to 512x512 (standard lama_fp32.onnx input size)
        target = 512
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        img_resized = cv2.resize(rgb, (target, target), interpolation=cv2.INTER_AREA)
        mask_resized = cv2.resize(bin_mask, (target, target), interpolation=cv2.INTER_NEAREST)

        img_tensor = img_resized.astype(np.float32) / 255.0
        img_tensor = np.transpose(img_tensor, (2, 0, 1))[np.newaxis, ...]

        mask_tensor = (mask_resized > 127).astype(np.float32)[np.newaxis, np.newaxis, ...]

        inputs = session.get_inputs()
        feed = {
            inputs[0].name: img_tensor,
            inputs[1].name: mask_tensor,
        }
        outputs = session.run(None, feed)
        result = outputs[0][0]
        result = np.transpose(result, (1, 2, 0))
        if result.max() <= 1.5:
            result = result * 255.0
        result = np.clip(result, 0, 255).astype(np.uint8)
        result_bgr = cv2.cvtColor(result, cv2.COLOR_RGB2BGR)
        result_full = cv2.resize(result_bgr, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)

        # Composite only masked pixels back onto original to preserve untouched areas
        alpha = (bin_mask > 127).astype(np.float32)
        alpha = cv2.GaussianBlur(alpha, (5, 5), 0)[..., np.newaxis]
        blended = result_full.astype(np.float32) * alpha + image_bgr.astype(np.float32) * (1.0 - alpha)
        return np.clip(blended, 0, 255).astype(np.uint8)


_lama_instance: Optional[LamaOnnxInpainter] = None


def detect_watermark_mask(
    image_bgr: np.ndarray,
    preset: str = "Light / White Text",
    sensitivity: float = 0.5,
) -> np.ndarray:
    """
    Generate a uint8 binary mask (0 or 255) for likely watermarks using offline CV.

    sensitivity: 0.0 (strict) to 1.0 (aggressive)
    """
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    mask = np.zeros((h, w), dtype=np.uint8)

    # Clamp sensitivity
    s = float(np.clip(sensitivity, 0.05, 0.95))

    if preset == "Light / White Text":
        # Detect bright low-saturation pixels (typical white/gray semi-transparent watermarks)
        # Local top-hat extracts light text/logos over varying backgrounds
        k_size = max(15, int(min(h, w) * 0.035) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k_size, k_size))
        tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)

        # Adaptive threshold based on sensitivity
        th_val = int(np.interp(s, [0.05, 0.95], [65, 18]))
        _, th_mask = cv2.threshold(tophat, th_val, 255, cv2.THRESH_BINARY)

        # Low saturation filter keeps gray/white overlays and ignores vivid subject colors
        sat_max = int(np.interp(s, [0.05, 0.95], [45, 120]))
        low_sat = (hsv[:, :, 1] < sat_max).astype(np.uint8) * 255

        # Also catch very bright pixels directly
        bright_val = int(np.interp(s, [0.05, 0.95], [242, 195]))
        bright = (gray >= bright_val).astype(np.uint8) * 255

        candidate = cv2.bitwise_and(cv2.bitwise_or(th_mask, bright), low_sat)

        # Clean noise & slightly connect strokes
        open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
        close_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, open_k)
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_CLOSE, close_k)

        # Filter out huge solid white areas (e.g. white sky/paper background)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(candidate, connectivity=8)
        max_area = h * w * 0.08
        min_area = max(8, int((h * w) * 0.00001))
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if min_area <= area <= max_area:
                mask[labels == i] = 255

    elif preset == "Dark Text / Stamps":
        # Black-hat extracts dark text/stamps on lighter backgrounds
        k_size = max(15, int(min(h, w) * 0.035) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k_size, k_size))
        blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)

        th_val = int(np.interp(s, [0.05, 0.95], [80, 25]))
        _, candidate = cv2.threshold(blackhat, th_val, 255, cv2.THRESH_BINARY)

        # Clean tiny specks
        open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, open_k)

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(candidate, connectivity=8)
        max_area = h * w * 0.06
        min_area = max(10, int((h * w) * 0.00001))
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if min_area <= area <= max_area:
                mask[labels == i] = 255

    elif preset == "Corner Logo":
        # Look for high-contrast/bright edge clusters in the 4 corners (18% width/height)
        cw = int(w * 0.22)
        ch = int(h * 0.16)
        corners = [
            (0, 0, cw, ch),
            (w - cw, 0, w, ch),
            (0, h - ch, cw, h),
            (w - cw, h - ch, w, h),
        ]
        edges = cv2.Canny(gray, 80, 180)
        edge_thresh = np.interp(s, [0.05, 0.95], [0.04, 0.008])

        for (x1, y1, x2, y2) in corners:
            roi_edges = edges[y1:y2, x1:x2]
            density = float(np.count_nonzero(roi_edges)) / max(1, roi_edges.size)
            if density >= edge_thresh:
                dil_k = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
                dilated = cv2.dilate(roi_edges, dil_k, iterations=2)
                contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for cnt in contours:
                    area = cv2.contourArea(cnt)
                    if area > 40:
                        bx, by, bw, bh = cv2.boundingRect(cnt)
                        pad = 4
                        cv2.rectangle(
                            mask,
                            (max(0, x1 + bx - pad), max(0, y1 + by - pad)),
                            (min(w, x1 + bx + bw + pad), min(h, y1 + by + bh + pad)),
                            255,
                            thickness=-1,
                        )

    elif preset == "Diagonal / Repeated Text":
        # Use morphological gradient + low-saturation check to find subtle diagonal overlays
        grad_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, grad_k)
        th_val = int(np.interp(s, [0.05, 0.95], [45, 12]))
        _, grad_mask = cv2.threshold(grad, th_val, 255, cv2.THRESH_BINARY)

        # Keep pixels that deviate from local median or have low saturation
        sat_max = int(np.interp(s, [0.05, 0.95], [50, 140]))
        low_sat = (hsv[:, :, 1] < sat_max).astype(np.uint8) * 255
        candidate = cv2.bitwise_and(grad_mask, low_sat)

        # Slight dilation connects watermark characters
        dil_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask = cv2.dilate(candidate, dil_k, iterations=1)

    # Final soft dilation so removal covers anti-aliased watermark halo
    if mask.max() > 0:
        pad_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.dilate(mask, pad_k, iterations=1)

    return mask


def remove_watermark(
    image_bgr: np.ndarray,
    mask: np.ndarray,
    engine: str = "Fast (OpenCV Telea)",
    inpaint_radius: int = 5,
) -> np.ndarray:
    """
    Remove watermark pixels marked in mask (mask > 0).

    engine options:
    - "Fast (OpenCV Telea)"
    - "Smooth (OpenCV NS)"
    - "AI Inpaint (LaMa ONNX)"
    """
    global _lama_instance

    if mask is None or mask.max() == 0:
        return image_bgr.copy()

    bin_mask = (mask > 127).astype(np.uint8) * 255

    if engine == "AI Inpaint (LaMa ONNX)":
        if has_lama_model():
            try:
                if _lama_instance is None:
                    _lama_instance = LamaOnnxInpainter()
                return _lama_instance.inpaint(image_bgr, bin_mask)
            except Exception as exc:
                # Fall back cleanly to OpenCV Telea if ONNX runtime errors
                print(f"[LaMa fallback -> OpenCV Telea] {exc}")

    # OpenCV inpainting (100% offline, instant)
    flag = cv2.INPAINT_NS if "NS" in engine else cv2.INPAINT_TELEA
    radius = max(1, int(inpaint_radius))
    return cv2.inpaint(image_bgr, bin_mask, radius, flag)


def load_image_unicode(path: str | os.PathLike) -> Optional[np.ndarray]:
    """Read image safely on Windows even with Unicode/space paths."""
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def save_image_unicode(path: str | os.PathLike, image_bgr: np.ndarray, quality: int = 95) -> bool:
    """Save image safely on Windows even with Unicode/space paths."""
    ext = Path(path).suffix.lower() or ".png"
    params = []
    if ext in (".jpg", ".jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    elif ext == ".webp":
        params = [cv2.IMWRITE_WEBP_QUALITY, quality]
    ok, buf = cv2.imencode(ext, image_bgr, params)
    if not ok:
        return False
    buf.tofile(str(path))
    return True
