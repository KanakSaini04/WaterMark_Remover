"""
DaVinci Resolve-style Viewer Canvas.
Supports:
- Deep matte black viewport well (#0a0a0a) with subtle hairline frame
- Freehand Brush / Box / Eraser mask painting
- Translucent amber-red mask overlay (#e05252)
- Split Wipe Compare mode (interactive vertical divider)
- Original / Processed / Split / Mask preview modes
- Scroll wheel zoom & aspect-fit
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
            bg="#0a0a0a",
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
        self.zoom_factor: float = 1.0  # 1.0 = fit to viewport

        self._photo: Optional[ImageTk.PhotoImage] = None
        self._scale: float = 1.0
        self._offset_x: int = 0
        self._offset_y: int = 0
        self._disp_w: int = 0
        self._disp_h: int = 0

        self._drawing: bool = False
        self._dragging_split: bool = False
        self._last_pt: Optional[Tuple[int, int]] = None
        self._box_start: Optional[Tuple[int, int]] = None
        self._box_rect_id: Optional[int] = None

        self.on_mask_change: Optional[Callable[[], None]] = None
        self.on_zoom_change: Optional[Callable[[float], None]] = None

        self.bind("<Configure>", lambda _e: self.refresh())
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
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

    def reset_zoom(self) -> None:
        self.zoom_factor = 1.0
        if self.on_zoom_change:
            self.on_zoom_change(self.zoom_factor)
        self.refresh()

    def step_zoom(self, delta: float) -> None:
        self.zoom_factor = max(0.5, min(3.0, self.zoom_factor + delta))
        if self.on_zoom_change:
            self.on_zoom_change(self.zoom_factor)
        self.refresh()

    def _on_wheel(self, event) -> None:
        if self.current_bgr is None:
            return
        delta = 0.12 if event.delta > 0 else -0.12
        self.step_zoom(delta)

    def _canvas_to_image(self, cx: int, cy: int) -> Optional[Tuple[int, int]]:
        if self.current_bgr is None or self._scale <= 0:
            return None
        h, w = self.current_bgr.shape[:2]
        ix = int((cx - self._offset_x) / self._scale)
        iy = int((cy - self._offset_y) / self._scale)
        ix = max(0, min(w - 1, ix))
        iy = max(0, min(h - 1, iy))
        return (ix, iy)

    def _on_press(self, event) -> None:
        if self.current_bgr is None:
            return

        if self.view_mode == "split" and self._disp_w > 0:
            split_x = self._offset_x + int(self._disp_w * self.split_pos)
            if abs(event.x - split_x) <= 18:
                self._dragging_split = True
                return
            self.split_pos = max(0.05, min(0.95, (event.x - self._offset_x) / max(1, self._disp_w)))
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
                outline="#e07a38", width=2, dash=(6, 3),
            )

    def _on_drag(self, event) -> None:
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

    def refresh(self) -> None:
        self.delete("all")
        cw = max(1, self.winfo_width())
        ch = max(1, self.winfo_height())

        if self.current_bgr is None:
            self.create_rectangle(
                cw // 2 - 200, ch // 2 - 58, cw // 2 + 200, ch // 2 + 58,
                outline="#262626", fill="#111111", width=1,
            )
            self.create_text(
                cw // 2, ch // 2 - 12,
                text="NO MEDIA IN VIEWER",
                fill="#c8c8c8",
                font=("Segoe UI", 12, "bold"),
            )
            self.create_text(
                cw // 2, ch // 2 + 16,
                text="Open an Image or PDF from the header or Media Pool\n100% Offline  •  Zero Cloud Uploads",
                fill="#6e6e6e",
                font=("Segoe UI", 10),
                justify="center",
            )
            return

        h, w = self.current_bgr.shape[:2]
        fit_scale = min((cw - 24) / w, (ch - 24) / h)
        scale = max(0.05, min(fit_scale * self.zoom_factor, 4.0))
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        ox = (cw - nw) // 2
        oy = (ch - nh) // 2

        self._scale = scale
        self._offset_x = ox
        self._offset_y = oy
        self._disp_w = nw
        self._disp_h = nh

        interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR

        if self.view_mode == "original":
            display = cv2.resize(self.original_bgr, (nw, nh), interpolation=interp)
        elif self.view_mode == "mask":
            if self.mask is not None:
                m_small = cv2.resize(self.mask, (nw, nh), interpolation=cv2.INTER_NEAREST)
                display = cv2.cvtColor(m_small, cv2.COLOR_GRAY2BGR)
            else:
                display = np.zeros((nh, nw, 3), dtype=np.uint8)
        elif self.view_mode == "split":
            orig_s = cv2.resize(self.original_bgr, (nw, nh), interpolation=interp)
            curr_s = cv2.resize(self.current_bgr, (nw, nh), interpolation=interp)
            sx = max(1, min(nw - 1, int(nw * self.split_pos)))
            display = curr_s.copy()
            display[:, :sx] = orig_s[:, :sx]
        else:
            display = cv2.resize(self.current_bgr, (nw, nh), interpolation=interp)
            if self.show_mask_overlay and self.mask is not None and self.mask.max() > 0:
                m_small = cv2.resize(self.mask, (nw, nh), interpolation=cv2.INTER_NEAREST)
                m_bool = m_small > 127
                overlay = display.copy()
                overlay[m_bool] = (56, 122, 224)  # Warm Resolve amber overlay (BGR)
                display = cv2.addWeighted(overlay, 0.45, display, 0.55, 0)

        # Subtle matte border around frame
        self.create_rectangle(ox - 1, oy - 1, ox + nw + 1, oy + nh + 1, outline="#2b2b2b", width=1)

        rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        self._photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.create_image(ox, oy, anchor="nw", image=self._photo)

        # Split wipe line & labels
        if self.view_mode == "split":
            split_x = ox + int(nw * self.split_pos)
            self.create_line(split_x, oy, split_x, oy + nh, fill="#e07a38", width=2)
            self.create_oval(split_x - 8, oy + nh // 2 - 8, split_x + 8, oy + nh // 2 + 8, fill="#e07a38", outline="#0a0a0a", width=2)
            self.create_text(ox + 10, oy + 12, anchor="nw", text="BEFORE", fill="#f0f0f0", font=("Segoe UI", 9, "bold"))
            self.create_text(ox + nw - 10, oy + 12, anchor="ne", text="AFTER", fill="#e07a38", font=("Segoe UI", 9, "bold"))
        elif self.view_mode == "original":
            self.create_text(ox + 10, oy + 12, anchor="nw", text="ORIGINAL SOURCE", fill="#f0b429", font=("Segoe UI", 9, "bold"))
        elif self.view_mode == "mask":
            self.create_text(ox + 10, oy + 12, anchor="nw", text="ALPHA MASK VIEW", fill="#4da3d9", font=("Segoe UI", 9, "bold"))
