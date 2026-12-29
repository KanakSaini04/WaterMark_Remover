"""
DaVinci Resolve-style Interactive Viewer Canvas (v1.1 Polish).
Features:
- Sleek matte black monitor well (#0b0b0c) with subtle corner viewfinder ticks
- Interactive clickable Drop Zone card when empty (drop or click to browse)
- Format pill chips (PNG • JPG • WebP • TIFF • BMP • PDF)
- Brush / Box / Eraser masking with translucent Resolve amber overlay
- Interactive vertical Split Wipe Compare mode
- Scroll-wheel zoom & aspect-fit
- Live brush cursor ring preview when hovering with Brush/Eraser
"""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageTk


class ResolveViewerCanvas(tk.Canvas):
    """Pro NLE-style viewer monitor for image & PDF watermark cleanup."""

    def __init__(self, master, **kwargs) -> None:
        super().__init__(
            master,
            bg="#0b0b0c",
            highlightthickness=0,
            cursor="crosshair",
            **kwargs,
        )
        self.original_bgr: Optional[np.ndarray] = None
        self.current_bgr: Optional[np.ndarray] = None
        self.mask: Optional[np.ndarray] = None

        self.tool: str = "brush"  # "brush" | "box" | "eraser"
        self.brush_size: int = 26
        self.view_mode: str = "processed"  # "processed" | "original" | "split" | "mask"
        self.show_mask_overlay: bool = True
        self.split_pos: float = 0.5
        self.zoom_factor: float = 1.0
        self._pan_x: float = 0.0
        self._pan_y: float = 0.0

        self._photo: Optional[ImageTk.PhotoImage] = None
        self._scale: float = 1.0
        self._offset_x: int = 0
        self._offset_y: int = 0
        self._disp_w: int = 0
        self._disp_h: int = 0

        self._drawing: bool = False
        self._dragging_split: bool = False
        self._panning: bool = False
        self._pan_start: Optional[Tuple[int, int, float, float]] = None
        self._last_pt: Optional[Tuple[int, int]] = None
        self._box_start: Optional[Tuple[int, int]] = None
        self._box_rect_id: Optional[int] = None
        self._hover_pos: Optional[Tuple[int, int]] = None
        self._dropzone_bounds: Optional[Tuple[int, int, int, int]] = None
        self._dropzone_hover: bool = False

        self.on_mask_change: Optional[Callable[[], None]] = None
        self.on_zoom_change: Optional[Callable[[float], None]] = None
        self.on_empty_click: Optional[Callable[[], None]] = None

        self.bind("<Configure>", lambda _e: self.refresh())
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<ButtonPress-2>", self._on_pan_start)
        self.bind("<B2-Motion>", self._on_pan_drag)
        self.bind("<ButtonRelease-2>", self._on_pan_end)
        self.bind("<ButtonPress-3>", self._on_pan_start)
        self.bind("<B3-Motion>", self._on_pan_drag)
        self.bind("<ButtonRelease-3>", self._on_pan_end)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<MouseWheel>", self._on_wheel)

    def set_image(
        self,
        image_bgr: np.ndarray,
        original_bgr: Optional[np.ndarray] = None,
        keep_mask: bool = False,
    ) -> None:
        self.current_bgr = image_bgr.copy()
        self.original_bgr = original_bgr.copy() if original_bgr is not None else image_bgr.copy()
        h, w = image_bgr.shape[:2]
        if not keep_mask or self.mask is None or self.mask.shape != (h, w):
            self.mask = np.zeros((h, w), dtype=np.uint8)
        self._dropzone_bounds = None
        self.refresh()

    def set_mask(self, mask: np.ndarray) -> None:
        if self.current_bgr is None:
            return
        h, w = self.current_bgr.shape[:2]
        if mask.shape != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
        self.mask = (mask > 127).astype(np.uint8) * 255
        self.show_mask_overlay = True
        self.refresh()
        if self.on_mask_change:
            self.on_mask_change()

    def clear_mask(self) -> None:
        if self.current_bgr is None:
            return
        h, w = self.current_bgr.shape[:2]
        self.mask = np.zeros((h, w), dtype=np.uint8)
        self.refresh()
        if self.on_mask_change:
            self.on_mask_change()

    def get_mask(self) -> Optional[np.ndarray]:
        return self.mask.copy() if self.mask is not None else None

    def has_mask(self) -> bool:
        return self.mask is not None and int(np.count_nonzero(self.mask)) > 0

    def mask_coverage_pct(self) -> float:
        if self.mask is None or self.mask.size == 0:
            return 0.0
        return 100.0 * float(np.count_nonzero(self.mask)) / float(self.mask.size)

    def _compute_scale(self, cw: int, ch: int, w: int, h: int, zoom: Optional[float] = None) -> float:
        fit_scale = min((cw - 28) / max(1, w), (ch - 28) / max(1, h))
        z = self.zoom_factor if zoom is None else zoom
        return max(0.05, min(fit_scale * z, 8.0))

    def _clamp_pan(self, cw: int, ch: int, nw: int, nh: int) -> None:
        if nw <= cw - 20:
            self._pan_x = 0.0
        else:
            max_px = (nw - cw) / 2.0 + 40.0
            self._pan_x = max(-max_px, min(max_px, self._pan_x))
        if nh <= ch - 20:
            self._pan_y = 0.0
        else:
            max_py = (nh - ch) / 2.0 + 40.0
            self._pan_y = max(-max_py, min(max_py, self._pan_y))

    def reset_zoom(self) -> None:
        self.zoom_factor = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        if self.on_zoom_change:
            self.on_zoom_change(self.zoom_factor)
        self.refresh()

    def step_zoom(self, delta: float, anchor: Optional[Tuple[int, int]] = None) -> None:
        if self.current_bgr is None:
            self.zoom_factor = max(0.25, min(8.0, self.zoom_factor + delta))
            return
        ratio = 1.18 if delta > 0 else (1.0 / 1.18)
        self._zoom_at(self.zoom_factor * ratio, anchor)

    def _zoom_at(self, new_zoom: float, anchor: Optional[Tuple[int, int]] = None) -> None:
        if self.current_bgr is None:
            return
        new_zoom = max(0.25, min(8.0, new_zoom))
        cw = max(1, self.winfo_width())
        ch = max(1, self.winfo_height())
        h, w = self.current_bgr.shape[:2]
        old_scale = self._compute_scale(cw, ch, w, h, self.zoom_factor)
        new_scale = self._compute_scale(cw, ch, w, h, new_zoom)
        if anchor is None:
            ax, ay = cw / 2.0, ch / 2.0
        else:
            ax, ay = float(anchor[0]), float(anchor[1])
        old_ox = (cw - w * old_scale) / 2.0 + self._pan_x
        old_oy = (ch - h * old_scale) / 2.0 + self._pan_y
        img_x = (ax - old_ox) / max(1e-6, old_scale)
        img_y = (ay - old_oy) / max(1e-6, old_scale)
        self.zoom_factor = new_zoom
        new_ox = ax - img_x * new_scale
        new_oy = ay - img_y * new_scale
        self._pan_x = new_ox - (cw - w * new_scale) / 2.0
        self._pan_y = new_oy - (ch - h * new_scale) / 2.0
        self._clamp_pan(cw, ch, int(w * new_scale), int(h * new_scale))
        if self.on_zoom_change:
            self.on_zoom_change(self.zoom_factor)
        self.refresh()

    def _on_pan_start(self, event) -> None:
        if self.current_bgr is None:
            return
        self._panning = True
        self._pan_start = (event.x, event.y, self._pan_x, self._pan_y)
        self.configure(cursor="fleur")

    def _on_pan_drag(self, event) -> None:
        if not self._panning or self._pan_start is None or self.current_bgr is None:
            return
        sx, sy, px, py = self._pan_start
        self._pan_x = px + (event.x - sx)
        self._pan_y = py + (event.y - sy)
        self.refresh()

    def _on_pan_end(self, _event) -> None:
        self._panning = False
        self._pan_start = None
        self.configure(cursor="sb_h_double_arrow" if self.view_mode == "split" else "crosshair")

    def _on_wheel(self, event) -> None:
        if self.current_bgr is None:
            return
        factor = 1.18 if event.delta > 0 else (1.0 / 1.18)
        self._zoom_at(self.zoom_factor * factor, anchor=(event.x, event.y))

    def _on_leave(self, _event) -> None:
        self._hover_pos = None
        if self._dropzone_hover:
            self._dropzone_hover = False
            self.refresh()
        else:
            self.delete("brush_cursor")

    def _on_motion(self, event) -> None:
        if self.current_bgr is None:
            inside = False
            if self._dropzone_bounds:
                x1, y1, x2, y2 = self._dropzone_bounds
                inside = x1 <= event.x <= x2 and y1 <= event.y <= y2
            self.configure(cursor="hand2" if inside else "arrow")
            if inside != self._dropzone_hover:
                self._dropzone_hover = inside
                self.refresh()
            return

        self.configure(cursor="sb_h_double_arrow" if self.view_mode == "split" else "crosshair")
        self._hover_pos = (event.x, event.y)
        self._draw_brush_cursor()

    def _draw_brush_cursor(self) -> None:
        self.delete("brush_cursor")
        if self.current_bgr is None or self._hover_pos is None:
            return
        if self.view_mode in ("split", "original") or self.tool == "box":
            return
        x, y = self._hover_pos
        r = max(4, int((self.brush_size / 2) * self._scale))
        color = "#3b82f6" if self.tool == "brush" else "#4da3d9"
        self.create_oval(
            x - r, y - r, x + r, y + r,
            outline=color, width=1.5, tags="brush_cursor",
        )

    def _canvas_to_image(self, cx: int, cy: int) -> Optional[Tuple[int, int]]:
        if self.current_bgr is None or self._scale <= 0:
            return None
        h, w = self.current_bgr.shape[:2]
        ix = int((cx - self._offset_x) / self._scale)
        iy = int((cy - self._offset_y) / self._scale)
        return (max(0, min(w - 1, ix)), max(0, min(h - 1, iy)))

    def _on_press(self, event) -> None:
        if self.current_bgr is None:
            if self._dropzone_bounds:
                x1, y1, x2, y2 = self._dropzone_bounds
                if x1 <= event.x <= x2 and y1 <= event.y <= y2 and self.on_empty_click:
                    self.on_empty_click()
            return

        # Shift + Left-drag pans (easy on laptop trackpads)
        if event.state & 0x0001:
            self._on_pan_start(event)
            return

        if self.view_mode == "split" and self._disp_w > 0:
            self.split_pos = max(0.02, min(0.98, (event.x - self._offset_x) / max(1, self._disp_w)))
            self._dragging_split = True
            self.refresh()
            return

        if self.view_mode == "original":
            return

        pt = self._canvas_to_image(event.x, event.y)
        if pt is None:
            return
        self._drawing = True
        if self.tool in ("brush", "eraser"):
            val = 255 if self.tool == "brush" else 0
            cv2.circle(self.mask, pt, max(2, self.brush_size // 2), val, thickness=-1)
            self._last_pt = pt
            self.show_mask_overlay = True
            self.refresh()
        elif self.tool == "box":
            self._box_start = (event.x, event.y)
            if self._box_rect_id is not None:
                self.delete(self._box_rect_id)
            self._box_rect_id = self.create_rectangle(
                event.x, event.y, event.x, event.y,
                outline="#3b82f6", width=2, dash=(6, 3),
            )

    def _on_drag(self, event) -> None:
        self._hover_pos = (event.x, event.y)
        if self._panning:
            self._on_pan_drag(event)
            return
        if self._dragging_split and self._disp_w > 0:
            self.split_pos = max(0.02, min(0.98, (event.x - self._offset_x) / max(1, self._disp_w)))
            self.refresh()
            return

        if not self._drawing or self.current_bgr is None:
            return
        if self.tool in ("brush", "eraser"):
            pt = self._canvas_to_image(event.x, event.y)
            if pt is None:
                return
            val = 255 if self.tool == "brush" else 0
            if self._last_pt is not None:
                cv2.line(self.mask, self._last_pt, pt, val, thickness=max(3, self.brush_size))
            cv2.circle(self.mask, pt, max(2, self.brush_size // 2), val, thickness=-1)
            self._last_pt = pt
            self.refresh()
        elif self.tool == "box" and self._box_start is not None and self._box_rect_id is not None:
            x0, y0 = self._box_start
            self.coords(self._box_rect_id, x0, y0, event.x, event.y)

    def _on_release(self, event) -> None:
        if self._panning:
            self._on_pan_end(event)
            return
        if self._dragging_split:
            self._dragging_split = False
            return
        if not self._drawing or self.current_bgr is None:
            return
        self._drawing = False
        if self.tool == "box" and self._box_start is not None:
            p0 = self._canvas_to_image(*self._box_start)
            p1 = self._canvas_to_image(event.x, event.y)
            if self._box_rect_id is not None:
                self.delete(self._box_rect_id)
                self._box_rect_id = None
            if p0 is not None and p1 is not None:
                x1, y1 = min(p0[0], p1[0]), min(p0[1], p1[1])
                x2, y2 = max(p0[0], p1[0]), max(p0[1], p1[1])
                if x2 - x1 >= 3 and y2 - y1 >= 3:
                    cv2.rectangle(self.mask, (x1, y1), (x2, y2), 255, thickness=-1)
            self._box_start = None
            self.show_mask_overlay = True
            self.refresh()
        self._last_pt = None
        if self.on_mask_change:
            self.on_mask_change()

    def _round_rect(self, x1: int, y1: int, x2: int, y2: int, r: int = 14, **kwargs) -> int:
        r = max(2, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
        pts = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]
        return self.create_polygon(pts, smooth=True, **kwargs)

    def _draw_empty_dropzone(self, cw: int, ch: int) -> None:
        # Subtle viewfinder corner ticks
        m = 26
        t = 20
        tick_col = "#2b2d36"
        self.create_line(m, m + t, m, m, m + t, m, fill=tick_col, width=2)
        self.create_line(cw - m - t, m, cw - m, m, cw - m, m + t, fill=tick_col, width=2)
        self.create_line(m, ch - m - t, m, ch - m, m + t, ch - m, fill=tick_col, width=2)
        self.create_line(cw - m - t, ch - m, cw - m, ch - m, cw - m, ch - m - t, fill=tick_col, width=2)

        bw = min(540, max(320, cw - 90))
        bh = min(300, max(220, ch - 90))
        x1, y1 = (cw - bw) // 2, (ch - bh) // 2
        x2, y2 = x1 + bw, y1 + bh
        self._dropzone_bounds = (x1, y1, x2, y2)

        border_col = "#3b82f6" if self._dropzone_hover else "#32343e"
        fill_col = "#141822" if self._dropzone_hover else "#121215"
        self._round_rect(x1, y1, x2, y2, r=20, fill=fill_col, outline=border_col, width=2)

        cx, cy = cw // 2, ch // 2

        # Upload/drop icon badge circle
        ir = 34
        icon_bg = "#17253d" if self._dropzone_hover else "#191c24"
        icon_fg = "#60a5fa" if self._dropzone_hover else "#3b82f6"
        icon_ring = "#3b82f6" if self._dropzone_hover else "#2a3852"
        self.create_oval(cx - ir - 5, cy - 76 - ir - 5, cx + ir + 5, cy - 76 + ir + 5, fill="", outline="#1e293b", width=1.5)
        self.create_oval(cx - ir, cy - 76 - ir, cx + ir, cy - 76 + ir, fill=icon_bg, outline=icon_ring, width=2)
        self.create_text(cx, cy - 77, text="＋", fill=icon_fg, font=("Segoe UI", 26, "bold"))

        self.create_text(
            cx, cy - 14,
            text="DROP FILES OR FOLDERS HERE",
            fill="#f1f5f9",
            font=("Segoe UI", 16, "bold"),
        )
        self.create_text(
            cx, cy + 16,
            text="Click to browse  •  Paste image with Ctrl+V",
            fill="#9499a6",
            font=("Segoe UI", 11),
        )

        # Format pills
        pills = ["PNG", "JPG", "WebP", "TIFF", "BMP", "PDF"]
        pw, gap = 54, 8
        total_w = len(pills) * pw + (len(pills) - 1) * gap
        px = cx - total_w // 2
        py = cy + 48
        for label in pills:
            col = "#60a5fa" if label == "PDF" else "#cbd5e1"
            pbg = "#17253d" if label == "PDF" else "#1b1d24"
            pout = "#2c4c7e" if label == "PDF" else "#2e313b"
            self._round_rect(px, py, px + pw, py + 26, r=7, fill=pbg, outline=pout, width=1)
            self.create_text(px + pw // 2, py + 13, text=label, fill=col, font=("Segoe UI", 9, "bold"))
            px += pw + gap

        self.create_text(
            cx, y2 - 24,
            text="100% OFFLINE  •  ZERO UPLOADS  •  AI + OCR READY",
            fill="#606573",
            font=("Segoe UI", 9, "bold"),
        )

    def refresh(self) -> None:
        self.delete("all")
        cw = max(1, self.winfo_width())
        ch = max(1, self.winfo_height())

        if self.current_bgr is None:
            self._draw_empty_dropzone(cw, ch)
            return

        h, w = self.current_bgr.shape[:2]
        scale = self._compute_scale(cw, ch, w, h, self.zoom_factor)
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        self._clamp_pan(cw, ch, nw, nh)
        ox = int((cw - nw) / 2.0 + self._pan_x)
        oy = int((ch - nh) / 2.0 + self._pan_y)

        self._scale = scale
        self._offset_x = ox
        self._offset_y = oy
        self._disp_w = nw
        self._disp_h = nh

        # Crop only the visible viewport slice so 8x corner zoom stays fast
        vx1 = max(0, ox)
        vy1 = max(0, oy)
        vx2 = min(cw, ox + nw)
        vy2 = min(ch, oy + nh)
        if vx2 <= vx1 or vy2 <= vy1:
            return

        sx1 = max(0, int(np.floor((vx1 - ox) / scale)))
        sy1 = max(0, int(np.floor((vy1 - oy) / scale)))
        sx2 = min(w, int(np.ceil((vx2 - ox) / scale)))
        sy2 = min(h, int(np.ceil((vy2 - oy) / scale)))
        if sx2 <= sx1 or sy2 <= sy1:
            return

        dw = max(1, int(round((sx2 - sx1) * scale)))
        dh = max(1, int(round((sy2 - sy1) * scale)))
        draw_x = int(round(ox + sx1 * scale))
        draw_y = int(round(oy + sy1 * scale))
        interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR

        if self.view_mode in ("original", "split"):
            if self.original_bgr is None:
                orig_full = self.current_bgr
            elif self.original_bgr.shape[:2] != (h, w):
                orig_full = cv2.resize(self.original_bgr, (w, h), interpolation=cv2.INTER_AREA)
            else:
                orig_full = self.original_bgr

        if self.view_mode == "original":
            crop = orig_full[sy1:sy2, sx1:sx2]
            display = cv2.resize(crop, (dw, dh), interpolation=interp)
        elif self.view_mode == "mask":
            if self.mask is not None:
                m_crop = self.mask[sy1:sy2, sx1:sx2]
                m_small = cv2.resize(m_crop, (dw, dh), interpolation=cv2.INTER_NEAREST)
                display = cv2.cvtColor(m_small, cv2.COLOR_GRAY2BGR)
            else:
                display = np.zeros((dh, dw, 3), dtype=np.uint8)
        elif self.view_mode == "split":
            orig_s = cv2.resize(orig_full[sy1:sy2, sx1:sx2], (dw, dh), interpolation=interp)
            curr_s = cv2.resize(self.current_bgr[sy1:sy2, sx1:sx2], (dw, dh), interpolation=interp)
            split_canvas_x = ox + int(nw * self.split_pos)
            local_sx = max(0, min(dw, split_canvas_x - draw_x))
            display = curr_s.copy()
            if local_sx > 0:
                display[:, :local_sx] = orig_s[:, :local_sx]
        else:
            display = cv2.resize(self.current_bgr[sy1:sy2, sx1:sx2], (dw, dh), interpolation=interp)
            if self.show_mask_overlay and self.mask is not None and self.mask.max() > 0:
                m_crop = self.mask[sy1:sy2, sx1:sx2]
                m_small = cv2.resize(m_crop, (dw, dh), interpolation=cv2.INTER_NEAREST)
                m_bool = m_small > 127
                overlay = display.copy()
                overlay[m_bool] = (246, 130, 59)
                display = cv2.addWeighted(overlay, 0.45, display, 0.55, 0)

        self.create_rectangle(ox - 1, oy - 1, ox + nw + 1, oy + nh + 1, outline="#2c2d33", width=1)
        rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        self._photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.create_image(draw_x, draw_y, anchor="nw", image=self._photo)

        if self.view_mode == "split":
            split_x = ox + int(nw * self.split_pos)
            if 0 <= split_x <= cw:
                self.create_line(split_x, max(0, oy), split_x, min(ch, oy + nh), fill="#3b82f6", width=2)
                self.create_oval(
                    split_x - 9, oy + nh // 2 - 9, split_x + 9, oy + nh // 2 + 9,
                    fill="#3b82f6", outline="#0b0b0c", width=2,
                )
            self.create_text(max(10, ox + 10), max(12, oy + 12), anchor="nw", text="BEFORE", fill="#f0f0f0", font=("Segoe UI", 9, "bold"))
            self.create_text(min(cw - 10, ox + nw - 10), max(12, oy + 12), anchor="ne", text="AFTER", fill="#3b82f6", font=("Segoe UI", 9, "bold"))
        elif self.view_mode == "original":
            self.create_text(max(10, ox + 10), max(12, oy + 12), anchor="nw", text="ORIGINAL SOURCE", fill="#f0b429", font=("Segoe UI", 9, "bold"))
        elif self.view_mode == "mask":
            self.create_text(max(10, ox + 10), max(12, oy + 12), anchor="nw", text="ALPHA MASK VIEW", fill="#4da3d9", font=("Segoe UI", 9, "bold"))

        self._draw_brush_cursor()
