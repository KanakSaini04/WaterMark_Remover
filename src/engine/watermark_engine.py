"""
100% Offline Custom Watermark Studio Engine (Text + Logo, Single / Tiled / Banner).
Supports PNG/JPG/WebP/TIFF/BMP images and rendered PDF pages.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


WATERMARK_COLORS: dict[str, Tuple[int, int, int]] = {
    "White": (255, 255, 255),
    "Black": (15, 15, 18),
    "Blue": (59, 130, 246),
    "Red": (239, 68, 68),
    "Gold": (245, 190, 60),
    "Gray": (165, 170, 180),
}

PLACEMENT_OPTIONS = [
    "Full Page (Tiled)",
    "Bottom-Right",
    "Bottom-Left",
    "Top-Right",
    "Top-Left",
    "Center",
    "Top-Center",
    "Bottom-Center",
    "Mid-Left",
    "Mid-Right",
    "Bottom Banner",
    "Top Banner",
    "Custom X / Y %",
]


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, max(8, int(size)))
            except Exception:
                continue
    return ImageFont.load_default()


def _make_text_stamp(
    text: str,
    font_size: int,
    color_rgb: Tuple[int, int, int],
    opacity: float,
    angle: float,
    shadow: bool = True,
) -> Image.Image:
    text = text.strip() or "WATERMARK"
    font = _load_font(font_size)
    dummy = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    bbox = d.textbbox((0, 0), text, font=font)
    tw = max(1, bbox[2] - bbox[0])
    th = max(1, bbox[3] - bbox[1])
    pad = max(8, font_size // 4)

    stamp = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(stamp)
    alpha_val = int(max(0.05, min(1.0, opacity)) * 255)
    ox, oy = pad - bbox[0], pad - bbox[1]

    if shadow:
        sh_alpha = int(alpha_val * 0.6)
        sh_rgb = (255, 255, 255) if sum(color_rgb) < 120 else (0, 0, 0)
        off = max(1, font_size // 24)
        draw.text((ox + off, oy + off), text, font=font, fill=(*sh_rgb, sh_alpha))

    draw.text((ox, oy), text, font=font, fill=(*color_rgb, alpha_val))

    if abs(angle) > 0.5:
        stamp = stamp.rotate(angle, expand=True, resample=Image.BICUBIC)
    return stamp


def _make_logo_stamp(
    logo_path: str | Path,
    target_width: int,
    opacity: float,
    angle: float,
) -> Optional[Image.Image]:
    p = Path(logo_path)
    if not p.is_file():
        return None
    try:
        with Image.open(p) as im:
            im = ImageOps.exif_transpose(im).convert("RGBA")
            w, h = im.size
            if w <= 0 or h <= 0:
                return None
            new_w = max(16, int(target_width))
            new_h = max(16, int(round(h * (new_w / w))))
            im = im.resize((new_w, new_h), Image.LANCZOS)

            alpha = np.array(im.getchannel("A"), dtype=np.float32)
            alpha *= float(max(0.05, min(1.0, opacity)))
            im.putalpha(Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8)))

            if abs(angle) > 0.5:
                im = im.rotate(angle, expand=True, resample=Image.BICUBIC)
            return im
    except Exception:
        return None


def _compute_anchor_xy(
    img_w: int,
    img_h: int,
    sw: int,
    sh: int,
    placement: str,
    margin: int,
    custom_x_pct: float = 50.0,
    custom_y_pct: float = 50.0,
) -> Tuple[int, int]:
    if placement == "Top-Left":
        return margin, margin
    if placement == "Top-Center":
        return (img_w - sw) // 2, margin
    if placement == "Top-Right":
        return img_w - sw - margin, margin
    if placement == "Mid-Left":
        return margin, (img_h - sh) // 2
    if placement == "Center":
        return (img_w - sw) // 2, (img_h - sh) // 2
    if placement == "Mid-Right":
        return img_w - sw - margin, (img_h - sh) // 2
    if placement == "Bottom-Left":
        return margin, img_h - sh - margin
    if placement == "Bottom-Center":
        return (img_w - sw) // 2, img_h - sh - margin
    if placement == "Bottom-Right":
        return img_w - sw - margin, img_h - sh - margin
    if placement == "Custom X / Y %":
        cx = int(img_w * (max(0.0, min(100.0, custom_x_pct)) / 100.0))
        cy = int(img_h * (max(0.0, min(100.0, custom_y_pct)) / 100.0))
        return cx - sw // 2, cy - sh // 2
    return (img_w - sw) // 2, (img_h - sh) // 2


def apply_custom_watermark(
    image_bgr: np.ndarray,
    mode: str = "Text",
    text: str = "CONFIDENTIAL",
    logo_path: Optional[str | Path] = None,
    placement: str = "Full Page (Tiled)",
    opacity: float = 0.35,
    scale_pct: float = 12.0,
    angle: float = -30.0,
    spacing_pct: float = 100.0,
    color_name: str = "White",
    shadow: bool = True,
    custom_x_pct: float = 50.0,
    custom_y_pct: float = 50.0,
) -> np.ndarray:
    """
    Apply a custom text or logo watermark to a BGR numpy image.
    - scale_pct: watermark size relative to image width/height (e.g. 5..60%).
    - opacity: 0.05..1.0.
    - spacing_pct: tile density spacing multiplier for 'Full Page (Tiled)'.
    """
    if image_bgr is None:
        return image_bgr

    h, w = image_bgr.shape[:2]
    base_rgba = Image.fromarray(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    min_dim = min(w, h)
    color_rgb = WATERMARK_COLORS.get(color_name, (255, 255, 255))
    scale_frac = max(0.03, min(0.85, float(scale_pct) / 100.0))
    margin = max(12, int(min_dim * 0.03))

    if mode == "Logo" and logo_path:
        target_w = max(24, int(min_dim * scale_frac * 2.2))
        stamp = _make_logo_stamp(logo_path, target_w, opacity=opacity, angle=angle)
        if stamp is None:
            return image_bgr.copy()
    else:
        font_px = max(14, int(min_dim * scale_frac * 0.55))
        stamp = _make_text_stamp(
            text=text,
            font_size=font_px,
            color_rgb=color_rgb,
            opacity=opacity,
            angle=angle,
            shadow=shadow,
        )

    sw, sh = stamp.size

    if placement == "Full Page (Tiled)":
        mult = max(0.45, min(3.0, float(spacing_pct) / 100.0))
        step_x = max(sw + 16, int(sw * 1.35 * mult))
        step_y = max(sh + 16, int(sh * 1.35 * mult))
        diag = int(math.hypot(w, h))
        row_idx = 0
        for y in range(-sh, h + sh + step_y, step_y):
            x_shift = (step_x // 2) if (row_idx % 2 == 1) else 0
            for x in range(-sw - x_shift, w + sw + step_x, step_x):
                overlay.alpha_composite(stamp, (x, y))
            row_idx += 1
        _ = diag
    elif placement in ("Top Banner", "Bottom Banner"):
        bar_h = max(sh + 18, int(h * 0.075))
        bar_y = 0 if placement == "Top Banner" else max(0, h - bar_h)
        bg_alpha = int(max(0.15, min(0.85, opacity * 0.75)) * 255)
        bar_color = (240, 240, 245, bg_alpha) if sum(color_rgb) < 120 else (15, 16, 20, bg_alpha)
        b_draw = ImageDraw.Draw(overlay)
        b_draw.rectangle([0, bar_y, w, bar_y + bar_h], fill=bar_color)
        sx = (w - sw) // 2
        sy = bar_y + (bar_h - sh) // 2
        overlay.alpha_composite(stamp, (sx, sy))
    else:
        sx, sy = _compute_anchor_xy(
            w, h, sw, sh, placement, margin, custom_x_pct=custom_x_pct, custom_y_pct=custom_y_pct
        )
        overlay.alpha_composite(stamp, (sx, sy))

    merged = Image.alpha_composite(base_rgba, overlay).convert("RGB")
    return cv2.cvtColor(np.array(merged), cv2.COLOR_RGB2BGR)
