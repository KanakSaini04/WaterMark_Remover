"""
DaVinci Resolve-style Desktop GUI (CustomTkinter).
100% Offline Watermark Studio for Images & PDFs.

Includes:
- 3-Pane NLE layout: Media Pool | Viewer Monitor | Inspector + Bottom Dock
- Viewer modes: Processed / Split Wipe / Original / Mask + Scroll Zoom
- Manual Mask: Brush / Box / Eraser
- Auto-Detect: Light/White Text, Dark Text, Corner Logo, Diagonal/Repeated Text
- Engines: AI Inpaint (LaMa ONNX), OpenCV Telea, OpenCV NS
- Privacy & Edit Tools: Blur, Pixelate, Rotate L/R, Flip H, Upscale 2x, Auto-Trim
- Tone / Grade: Exposure, Contrast, Sharpness sliders
- PDF Tools: Lossless Vector Text Removal, Strip Stamps, Flatten PDF, Export Page PNG
- Metadata Inspector: Verify zero EXIF/XMP/PDF metadata before & after export
- Multi-format Export: PNG, JPG, WebP, BMP, TIFF, PDF
"""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import List, Optional

import customtkinter as ctk
import numpy as np

from engine.image_engine import (
    SUPPORTED_IMAGE_EXTS,
    adjust_grade,
    auto_trim_borders,
    blur_masked_region,
    create_before_after_comparison,
    detect_ocr_text_mask,
    detect_watermark_mask,
    is_cuda_available,
    flip_image,
    has_lama_model,
    inspect_file_metadata,
    load_image_unicode,
    pixelate_masked_region,
    remove_watermark,
    rotate_image,
    save_image_unicode,
    upscale_2x,
)
from engine.pdf_engine import PDFDocumentHandler, detect_repeating_text_candidates
from ui.canvas_view import ResolveViewerCanvas

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

BG_SHELL = "#141414"
BG_PANEL = "#1b1b1b"
BG_CARD = "#222222"
BG_CTRL = "#2b2b2b"
BG_CTRL_HOVER = "#363636"
BORDER = "#2e2e2e"
ACCENT = "#e07a38"
ACCENT_HOVER = "#ee8c4c"
CYAN = "#4da3d9"
TXT = "#e6e6e6"
TXT_MUTED = "#8c8c8c"
TXT_DIM = "#626262"


class WatermarkRemoverApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Watermark Studio — 100% Offline")
        self.geometry("1380x860")
        self.minsize(1080, 700)
        self.configure(fg_color=BG_SHELL)
        self._set_app_icon()

        self.file_path: Optional[Path] = None
        self.is_pdf: bool = False
        self.pdf: Optional[PDFDocumentHandler] = None
        self.current_page_idx: int = 0
        self.image_orig: Optional[np.ndarray] = None
        self.image_curr: Optional[np.ndarray] = None
        self.history: List[np.ndarray] = []
        self.media_items: List[Path] = []
        self.active_dock_tab: str = "CLEAN"

        self._build_ui()
        self.canvas.on_mask_change = self._on_mask_updated
        self.canvas.on_zoom_change = self._on_zoom_updated
        self._refresh_engine_badge()
        self._setup_drag_and_drop()
        self._set_status("READY  •  100% OFFLINE MODE  •  DRAG & DROP ENABLED")

    def _set_app_icon(self) -> None:
        try:
            import sys
            base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
            ico = base / "assets" / "app_icon.ico"
            if ico.is_file():
                self.iconbitmap(str(ico))
        except Exception:
            pass

    # ── UI Construction ──────────────────────────────────────────────
    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, height=44, fg_color="#191919", corner_radius=0)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(header, text="●", font=("Segoe UI", 14, "bold"), text_color=ACCENT).pack(side="left", padx=(14, 6))
        ctk.CTkLabel(header, text="WATERMARK STUDIO", font=("Segoe UI", 12, "bold"), text_color=TXT).pack(side="left", padx=(0, 12))

        self.file_pill = ctk.CTkLabel(
            header, text="No Media Loaded", font=("Segoe UI", 11), text_color=TXT_MUTED,
            fg_color="#232323", corner_radius=4, padx=10, pady=3,
        )
        self.file_pill.pack(side="left", padx=(0, 10))

        self.ai_badge = ctk.CTkLabel(
            header, text="OFFLINE", font=("Segoe UI", 9, "bold"), text_color="#b7f5c4",
            fg_color="#1f4d2b", corner_radius=4, padx=8, pady=3,
        )
        self.ai_badge.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            header, text="EXPORT", width=82, height=26, corner_radius=4,
            font=("Segoe UI", 10, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#111111", command=self.save_file,
        ).pack(side="right", padx=(6, 12))

        ctk.CTkButton(header, text="Inspect", width=64, height=26, corner_radius=4, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.show_metadata_popup).pack(side="right", padx=3)
        ctk.CTkButton(header, text="Batch", width=58, height=26, corner_radius=4, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.batch_clean_folder).pack(side="right", padx=3)
        ctk.CTkButton(header, text="Open PDF", width=74, height=26, corner_radius=4, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.open_pdf).pack(side="right", padx=3)
        ctk.CTkButton(header, text="Open Image", width=84, height=26, corner_radius=4, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.open_image).pack(side="right", padx=3)

        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", side="top")

        # Bottom Status Strip + Dock
        status_strip = ctk.CTkFrame(self, height=22, fg_color="#111111", corner_radius=0)
        status_strip.pack(fill="x", side="bottom")
        status_strip.pack_propagate(False)
        self.status_label = ctk.CTkLabel(status_strip, text="READY", font=("Segoe UI", 10), text_color=TXT_MUTED, anchor="w")
        self.status_label.pack(side="left", padx=12)
        self.mask_stat_label = ctk.CTkLabel(status_strip, text="MASK: 0.0%", font=("Segoe UI", 10), text_color=TXT_DIM, anchor="e")
        self.mask_stat_label.pack(side="right", padx=12)

        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", side="bottom")

        dock = ctk.CTkFrame(self, height=40, fg_color="#181818", corner_radius=0)
        dock.pack(fill="x", side="bottom")
        dock.pack_propagate(False)
        dock_center = ctk.CTkFrame(dock, fg_color="transparent")
        dock_center.pack(expand=True, fill="y")

        self.dock_buttons = {}
        for tab in ("MEDIA", "CLEAN", "EDIT", "PDF", "EXPORT"):
            btn = ctk.CTkButton(
                dock_center, text=tab, width=84, height=30, corner_radius=4,
                font=("Segoe UI", 10, "bold"),
                fg_color=BG_CARD if tab == "CLEAN" else "transparent",
                hover_color="#2a2a2a",
                text_color=ACCENT if tab == "CLEAN" else TXT_MUTED,
                command=lambda t=tab: self._on_dock_tab(t),
            )
            btn.pack(side="left", padx=3, pady=5)
            self.dock_buttons[tab] = btn

        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", side="bottom")

        # Main 3-Pane Workspace
        workspace = ctk.CTkFrame(self, fg_color=BG_SHELL, corner_radius=0)
        workspace.pack(fill="both", expand=True)

        # LEFT: Media Pool
        left_panel = ctk.CTkFrame(workspace, width=215, fg_color=BG_PANEL, corner_radius=0)
        left_panel.pack(side="left", fill="y")
        left_panel.pack_propagate(False)
        mp_hdr = ctk.CTkFrame(left_panel, height=30, fg_color="#161616", corner_radius=0)
        mp_hdr.pack(fill="x")
        mp_hdr.pack_propagate(False)
        ctk.CTkLabel(mp_hdr, text="MEDIA POOL", font=("Segoe UI", 9, "bold"), text_color=TXT_MUTED).pack(side="left", padx=10)
        ctk.CTkLabel(mp_hdr, text="LOCAL", font=("Segoe UI", 8, "bold"), text_color=TXT_DIM).pack(side="right", padx=10)
        self.media_list_frame = ctk.CTkScrollableFrame(left_panel, fg_color=BG_PANEL, corner_radius=0)
        self.media_list_frame.pack(fill="both", expand=True, padx=4, pady=4)
        self._render_media_pool()
        ctk.CTkFrame(workspace, width=1, fg_color=BORDER, corner_radius=0).pack(side="left", fill="y")

        # RIGHT: Inspector
        inspector_outer = ctk.CTkFrame(workspace, width=300, fg_color=BG_PANEL, corner_radius=0)
        inspector_outer.pack(side="right", fill="y")
        inspector_outer.pack_propagate(False)
        insp_hdr = ctk.CTkFrame(inspector_outer, height=30, fg_color="#161616", corner_radius=0)
        insp_hdr.pack(fill="x")
        insp_hdr.pack_propagate(False)
        ctk.CTkLabel(insp_hdr, text="INSPECTOR", font=("Segoe UI", 9, "bold"), text_color=TXT_MUTED).pack(side="left", padx=10)
        inspector = ctk.CTkScrollableFrame(inspector_outer, fg_color=BG_PANEL, corner_radius=0)
        inspector.pack(fill="both", expand=True, padx=6, pady=6)

        # Card 1: Mask Tools
        c_mask = self._card(inspector, "MASK TOOLS")
        self.tool_seg = ctk.CTkSegmentedButton(
            c_mask, values=["Brush", "Box", "Eraser"],
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            unselected_color=BG_CTRL, unselected_hover_color=BG_CTRL_HOVER,
            text_color=TXT, height=28, command=self._on_tool_change,
        )
        self.tool_seg.set("Brush")
        self.tool_seg.pack(fill="x", padx=10, pady=(4, 6))

        row_b = ctk.CTkFrame(c_mask, fg_color="transparent")
        row_b.pack(fill="x", padx=10)
        ctk.CTkLabel(row_b, text="Brush Size", font=("Segoe UI", 11), text_color=TXT_MUTED).pack(side="left")
        self.brush_val = ctk.CTkLabel(row_b, text="26 px", font=("Segoe UI", 11, "bold"), text_color=TXT)
        self.brush_val.pack(side="right")
        self.brush_slider = ctk.CTkSlider(
            c_mask, from_=6, to=140, number_of_steps=67,
            button_color=ACCENT, button_hover_color=ACCENT_HOVER, progress_color=ACCENT,
            command=self._on_brush_size,
        )
        self.brush_slider.set(26)
        self.brush_slider.pack(fill="x", padx=10, pady=(2, 6))

        row_mc = ctk.CTkFrame(c_mask, fg_color="transparent")
        row_mc.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(row_mc, text="Clear Mask", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.clear_mask).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(row_mc, text="Undo", height=26, width=64, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.undo).pack(side="right", padx=(3, 0))

        # Card 2: Auto-Detect
        c_auto = self._card(inspector, "AUTO-DETECT (CV)")
        self.preset_var = ctk.StringVar(value="Light / White Text")
        ctk.CTkOptionMenu(
            c_auto, variable=self.preset_var,
            values=["Light / White Text", "Dark Text / Stamps", "Corner Logo", "Diagonal / Repeated Text"],
            fg_color=BG_CTRL, button_color="#353535", button_hover_color="#444444", height=28,
        ).pack(fill="x", padx=10, pady=(4, 6))
        row_s = ctk.CTkFrame(c_auto, fg_color="transparent")
        row_s.pack(fill="x", padx=10)
        ctk.CTkLabel(row_s, text="Sensitivity", font=("Segoe UI", 11), text_color=TXT_MUTED).pack(side="left")
        self.sens_val = ctk.CTkLabel(row_s, text="50%", font=("Segoe UI", 11, "bold"), text_color=TXT)
        self.sens_val.pack(side="right")
        self.sens_slider = ctk.CTkSlider(
            c_auto, from_=0.1, to=0.9, number_of_steps=16,
            button_color=CYAN, button_hover_color="#6ab8ea", progress_color=CYAN,
            command=self._on_sens_change,
        )
        self.sens_slider.set(0.5)
        self.sens_slider.pack(fill="x", padx=10, pady=(2, 6))
        ctk.CTkButton(
            c_auto, text="DETECT MASK (CV)", height=28, font=("Segoe UI", 10, "bold"),
            fg_color="#2d3b46", hover_color="#3b4f5e", text_color="#d4ecff", command=self.run_auto_detect,
        ).pack(fill="x", padx=10, pady=(0, 5))

        self.ocr_kw_entry = ctk.CTkEntry(
            c_auto, placeholder_text="OCR filter (blank = all text)",
            fg_color="#181818", border_color=BORDER, height=26,
        )
        self.ocr_kw_entry.pack(fill="x", padx=10, pady=(0, 4))

        ctk.CTkButton(
            c_auto, text="OCR AUTO-TEXT MASK", height=26, font=("Segoe UI", 10, "bold"),
            fg_color="#2f3e34", hover_color="#3d5244", text_color="#c7f0d3", command=self.run_ocr_detect,
        ).pack(fill="x", padx=10, pady=(0, 8))

        # Card 3: Inpaint Engine
        c_eng = self._card(inspector, "INPAINT ENGINE")
        self.engine_var = ctk.StringVar(value="Fast (OpenCV Telea)")
        self.engine_menu = ctk.CTkOptionMenu(
            c_eng, variable=self.engine_var, values=self._available_engines(),
            fg_color=BG_CTRL, button_color="#353535", button_hover_color="#444444", height=28,
        )
        self.engine_menu.pack(fill="x", padx=10, pady=(4, 6))

        self.match_grain_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text="Match local grain (natural blend)", variable=self.match_grain_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 4))

        self.strip_meta_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text="Scrub EXIF / XMP / PDF history", variable=self.strip_meta_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=CYAN, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 4))

        gpu_text = "Prefer GPU (CUDA Ready)" if is_cuda_available() else "Prefer GPU (CPU Fallback)"
        self.prefer_gpu_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text=gpu_text, variable=self.prefer_gpu_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 8))

        self.apply_btn = ctk.CTkButton(
            c_eng, text="APPLY REMOVAL", height=34, corner_radius=4,
            font=("Segoe UI", 11, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#111111", command=self.apply_removal,
        )
        self.apply_btn.pack(fill="x", padx=10, pady=(0, 5))
        ctk.CTkButton(c_eng, text="Reset Source", height=24, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, text_color=TXT_MUTED, command=self.reset_current).pack(fill="x", padx=10, pady=(0, 8))

        # Card 4: Edit & Privacy Tools
        c_edit = self._card(inspector, "EDIT & PRIVACY TOOLS")
        r_p = ctk.CTkFrame(c_edit, fg_color="transparent")
        r_p.pack(fill="x", padx=10, pady=(4, 4))
        ctk.CTkButton(r_p, text="Blur Mask", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.apply_blur_mask).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(r_p, text="Pixelate", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.apply_pixelate_mask).pack(side="right", fill="x", expand=True, padx=(3, 0))

        r_t = ctk.CTkFrame(c_edit, fg_color="transparent")
        r_t.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkButton(r_t, text="↺ 90°", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(lambda im: rotate_image(im, False), "ROTATED 90° CCW")).pack(side="left", fill="x", expand=True, padx=(0, 2))
        ctk.CTkButton(r_t, text="↻ 90°", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(lambda im: rotate_image(im, True), "ROTATED 90° CW")).pack(side="left", fill="x", expand=True, padx=2)
        ctk.CTkButton(r_t, text="Flip H", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(lambda im: flip_image(im, True), "FLIPPED HORIZONTAL")).pack(side="right", fill="x", expand=True, padx=(2, 0))

        r_u = ctk.CTkFrame(c_edit, fg_color="transparent")
        r_u.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(r_u, text="Upscale 2×", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(upscale_2x, "UPSCALED 2×")).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(r_u, text="Auto Trim", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(auto_trim_borders, "TRIMMED BORDERS")).pack(side="right", fill="x", expand=True, padx=(3, 0))

        # Card 5: Color / Tone
        c_tone = self._card(inspector, "TONE / GRADE")
        ctk.CTkLabel(c_tone, text="Exposure", font=("Segoe UI", 10), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10)
        self.exp_slider = ctk.CTkSlider(c_tone, from_=-60, to=60, number_of_steps=60, button_color=ACCENT, progress_color=ACCENT)
        self.exp_slider.set(0)
        self.exp_slider.pack(fill="x", padx=10, pady=(0, 4))

        ctk.CTkLabel(c_tone, text="Contrast", font=("Segoe UI", 10), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10)
        self.con_slider = ctk.CTkSlider(c_tone, from_=0.6, to=1.6, number_of_steps=50, button_color=ACCENT, progress_color=ACCENT)
        self.con_slider.set(1.0)
        self.con_slider.pack(fill="x", padx=10, pady=(0, 4))

        ctk.CTkLabel(c_tone, text="Sharpness", font=("Segoe UI", 10), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10)
        self.shp_slider = ctk.CTkSlider(c_tone, from_=0.0, to=1.5, number_of_steps=30, button_color=CYAN, progress_color=CYAN)
        self.shp_slider.set(0.0)
        self.shp_slider.pack(fill="x", padx=10, pady=(0, 6))

        ctk.CTkButton(c_tone, text="Apply Tone", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.apply_tone_grade).pack(fill="x", padx=10, pady=(0, 8))

        # Card 6: PDF Tools
        c_pdf = self._card(inspector, "PDF LOSSLESS VECTOR")
        self.pdf_text_entry = ctk.CTkEntry(c_pdf, placeholder_text="Text to remove (e.g. DRAFT)", fg_color="#181818", border_color=BORDER, height=28)
        self.pdf_text_entry.pack(fill="x", padx=10, pady=(4, 5))
        self.apply_all_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_pdf, text="Apply to all PDF pages", variable=self.apply_all_var,
            font=("Segoe UI", 10), fg_color=ACCENT, hover_color=ACCENT_HOVER, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 6))

        row_pv = ctk.CTkFrame(c_pdf, fg_color="transparent")
        row_pv.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkButton(row_pv, text="Clean Text", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.clean_pdf_text).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(row_pv, text="Strip Stamps", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.clean_pdf_annots).pack(side="right", fill="x", expand=True, padx=(3, 0))

        row_px = ctk.CTkFrame(c_pdf, fg_color="transparent")
        row_px.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(row_px, text="Page → PNG", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.export_page_png).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(row_px, text="Flatten PDF", height=26, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.flatten_pdf).pack(side="right", fill="x", expand=True, padx=(3, 0))

        ctk.CTkFrame(workspace, width=1, fg_color=BORDER, corner_radius=0).pack(side="right", fill="y")

        # CENTER: Viewer Monitor
        viewer_col = ctk.CTkFrame(workspace, fg_color="#0f0f0f", corner_radius=0)
        viewer_col.pack(side="left", fill="both", expand=True)

        v_top = ctk.CTkFrame(viewer_col, height=30, fg_color="#161616", corner_radius=0)
        v_top.pack(fill="x")
        v_top.pack_propagate(False)
        self.view_seg = ctk.CTkSegmentedButton(
            v_top, values=["Processed", "Split", "Original", "Mask"], height=22,
            selected_color="#323232", selected_hover_color="#3e3e3e",
            unselected_color="#1a1a1a", unselected_hover_color="#262626",
            text_color=TXT, font=("Segoe UI", 10), command=self._on_view_mode_change,
        )
        self.view_seg.set("Processed")
        self.view_seg.pack(side="left", padx=8, pady=4)

        self.mask_eye_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            v_top, text="Overlay", variable=self.mask_eye_var, font=("Segoe UI", 10),
            text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=14, checkbox_height=14,
            command=self._on_toggle_overlay,
        ).pack(side="right", padx=10)
        ctk.CTkButton(
            v_top, text="Save Compare", width=86, height=20, corner_radius=3,
            font=("Segoe UI", 9, "bold"), fg_color="#262626", hover_color="#343434",
            text_color=ACCENT, command=self.export_compare_image,
        ).pack(side="right", padx=6, pady=4)
        self.res_label = ctk.CTkLabel(v_top, text="—", font=("Segoe UI", 10), text_color=TXT_DIM)
        self.res_label.pack(side="right", padx=6)

        self.canvas = ResolveViewerCanvas(viewer_col)
        self.canvas.pack(fill="both", expand=True)

        v_bot = ctk.CTkFrame(viewer_col, height=36, fg_color="#161616", corner_radius=0)
        v_bot.pack(fill="x")
        v_bot.pack_propagate(False)
        t_left = ctk.CTkFrame(v_bot, fg_color="transparent")
        t_left.pack(side="left", padx=8)
        ctk.CTkButton(t_left, text="−", width=26, height=22, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self.canvas.step_zoom(-0.2)).pack(side="left", padx=2)
        self.zoom_label = ctk.CTkButton(t_left, text="FIT", width=48, height=22, font=("Segoe UI", 9, "bold"), fg_color="#222222", hover_color=BG_CTRL_HOVER, command=self.canvas.reset_zoom)
        self.zoom_label.pack(side="left", padx=2)
        ctk.CTkButton(t_left, text="+", width=26, height=22, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self.canvas.step_zoom(0.2)).pack(side="left", padx=2)

        t_center = ctk.CTkFrame(v_bot, fg_color="transparent")
        t_center.pack(expand=True)
        ctk.CTkButton(t_center, text="◀|", width=34, height=24, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.prev_page).pack(side="left", padx=3)
        self.page_label = ctk.CTkLabel(t_center, text="01 / 01", font=("Consolas", 12, "bold"), text_color=ACCENT, width=82)
        self.page_label.pack(side="left", padx=6)
        ctk.CTkButton(t_center, text="|▶", width=34, height=24, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.next_page).pack(side="left", padx=3)

    def _card(self, parent, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=6, border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(card, text=title, font=("Segoe UI", 9, "bold"), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10, pady=(7, 2))
        return card

    def _available_engines(self) -> List[str]:
        engines = ["AI Inpaint (LaMa ONNX)"] if has_lama_model() else []
        engines.extend(["Fast (OpenCV Telea)", "Smooth (OpenCV NS)"])
        return engines

    def _refresh_engine_badge(self) -> None:
        self.engine_menu.configure(values=self._available_engines())
        if has_lama_model():
            self.engine_var.set("AI Inpaint (LaMa ONNX)")
            self.ai_badge.configure(text="OFFLINE • AI READY", fg_color="#1f4d2b", text_color="#b7f5c4")
        else:
            self.engine_var.set("Fast (OpenCV Telea)")
            self.ai_badge.configure(text="OFFLINE • FAST CV", fg_color="#2a3441", text_color="#cdd9e5")

    def _set_status(self, msg: str) -> None:
        self.status_label.configure(text=msg)

    def _on_mask_updated(self) -> None:
        pct = self.canvas.mask_coverage_pct()
        self.mask_stat_label.configure(text=f"MASK: {pct:.1f}%", text_color=ACCENT if pct > 0 else TXT_DIM)

    def _on_zoom_updated(self, zoom: float) -> None:
        self.zoom_label.configure(text="FIT" if abs(zoom - 1.0) < 0.05 else f"{int(zoom * 100)}%")

    def _on_dock_tab(self, tab: str) -> None:
        self.active_dock_tab = tab
        for name, btn in self.dock_buttons.items():
            btn.configure(fg_color=BG_CARD if name == tab else "transparent", text_color=ACCENT if name == tab else TXT_MUTED)
        if tab == "MEDIA":
            self.open_image()
        elif tab == "PDF":
            self.open_pdf()
        elif tab == "EXPORT":
            self.save_file()

    def _render_media_pool(self) -> None:
        for child in self.media_list_frame.winfo_children():
            child.destroy()

        if self.is_pdf and self.pdf:
            ctk.CTkLabel(self.media_list_frame, text=f"PDF PAGES ({self.pdf.page_count})", font=("Segoe UI", 9, "bold"), text_color=TXT_DIM, anchor="w").pack(fill="x", padx=6, pady=(4, 4))
            for idx in range(self.pdf.page_count):
                active = idx == self.current_page_idx
                edited = idx in self.pdf.edited_pages
                tag = f"Page {idx + 1:02d}" + ("  •  CLEAN" if edited else "")
                ctk.CTkButton(
                    self.media_list_frame, text=tag, height=28, anchor="w", corner_radius=4,
                    font=("Segoe UI", 11, "bold" if active else "normal"),
                    fg_color="#2e241d" if active else "#202020", hover_color="#332820",
                    text_color=ACCENT if active else TXT,
                    command=lambda i=idx: self._jump_to_pdf_page(i),
                ).pack(fill="x", padx=4, pady=2)
            return

        if not self.media_items:
            ctk.CTkLabel(self.media_list_frame, text="Open Images or PDFs\nfrom the header bar.", font=("Segoe UI", 10), text_color=TXT_DIM, justify="center").pack(pady=40)
            return

        for p in self.media_items:
            active = self.file_path == p
            ctk.CTkButton(
                self.media_list_frame, text=p.name, height=30, anchor="w", corner_radius=4,
                font=("Segoe UI", 10, "bold" if active else "normal"),
                fg_color="#2e241d" if active else "#202020", hover_color="#332820",
                text_color=ACCENT if active else TXT,
                command=lambda path=p: self._load_image_path(path),
            ).pack(fill="x", padx=4, pady=2)

    # ── Controls ─────────────────────────────────────────────────────
    def _on_tool_change(self, val: str) -> None:
        self.canvas.tool = val.lower()

    def _on_view_mode_change(self, val: str) -> None:
        self.canvas.view_mode = val.lower()
        self.canvas.refresh()

    def _on_toggle_overlay(self) -> None:
        self.canvas.show_mask_overlay = bool(self.mask_eye_var.get())
        self.canvas.refresh()

    def _on_brush_size(self, val: float) -> None:
        size = int(val)
        self.canvas.brush_size = size
        self.brush_val.configure(text=f"{size} px")

    def _on_sens_change(self, val: float) -> None:
        self.sens_val.configure(text=f"{int(val * 100)}%")

    # ── Open / Save ──────────────────────────────────────────────────
    def open_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Open Image",
            filetypes=[("Supported Images", SUPPORTED_IMAGE_EXTS), ("All Files", "*.*")],
        )
        if path:
            self._load_image_path(Path(path))

    def _load_image_path(self, p: Path) -> None:
        img = load_image_unicode(p)
        if img is None:
            messagebox.showerror("Error", f"Could not load image:\n{p.name}")
            return
        if self.pdf:
            self.pdf.close()
            self.pdf = None
        self.is_pdf = False
        self.file_path = p
        if p not in self.media_items:
            self.media_items.insert(0, p)
        self.image_orig = img.copy()
        self.image_curr = img.copy()
        self.history.clear()
        self.canvas.set_image(self.image_curr, self.image_orig)
        self.canvas.reset_zoom()
        h, w = img.shape[:2]
        self.file_pill.configure(text=p.name, text_color=TXT)
        self.res_label.configure(text=f"{w}×{h}")
        self.page_label.configure(text="01 / 01")
        self._render_media_pool()
        self._on_mask_updated()
        self._set_status(f"LOADED IMAGE  •  {p.name} ({w}×{h})")

    def open_pdf(self) -> None:
        path = filedialog.askopenfilename(title="Open PDF", filetypes=[("PDF Files", "*.pdf"), ("All Files", "*.*")])
        if not path:
            return
        try:
            if self.pdf:
                self.pdf.close()
            self.pdf = PDFDocumentHandler(path)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not open PDF:\n{exc}")
            return

        self.is_pdf = True
        self.file_path = Path(path)
        self.current_page_idx = 0
        self.history.clear()
        self.file_pill.configure(text=self.file_path.name, text_color=TXT)
        self._render_current_pdf_page()
        self._render_media_pool()

        candidates = detect_repeating_text_candidates(path)
        if candidates:
            if not self.pdf_text_entry.get().strip():
                self.pdf_text_entry.insert(0, candidates[0])
            self._set_status(f"LOADED PDF  •  {self.pdf.page_count} PAGES  •  REPEATING TEXT: {candidates[0]}")
        else:
            self._set_status(f"LOADED PDF  •  {self.pdf.page_count} PAGES")

    def _jump_to_pdf_page(self, idx: int) -> None:
        if self.pdf and 0 <= idx < self.pdf.page_count:
            self.current_page_idx = idx
            self._render_current_pdf_page()
            self._render_media_pool()

    def _render_current_pdf_page(self) -> None:
        if not self.pdf:
            return
        img = self.pdf.render_page(self.current_page_idx, dpi=180)
        self.image_orig = img.copy()
        self.image_curr = img.copy()
        self.canvas.set_image(self.image_curr, self.image_orig)
        h, w = img.shape[:2]
        self.res_label.configure(text=f"{w}×{h} @180dpi")
        self.page_label.configure(text=f"{self.current_page_idx + 1:02d} / {self.pdf.page_count:02d}")
        self._on_mask_updated()

    def prev_page(self) -> None:
        if self.pdf and self.current_page_idx > 0:
            self._jump_to_pdf_page(self.current_page_idx - 1)

    def next_page(self) -> None:
        if self.pdf and self.current_page_idx < self.pdf.page_count - 1:
            self._jump_to_pdf_page(self.current_page_idx + 1)

    def save_file(self) -> None:
        strip_m = bool(self.strip_meta_var.get())
        if self.is_pdf and self.pdf:
            out = filedialog.asksaveasfilename(
                title="Export Clean PDF",
                initialfile=f"{self.file_path.stem}_clean.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
            )
            if not out:
                return
            try:
                self.pdf.save_to(out, strip_metadata=strip_m)
                tag = "  •  METADATA SCRUBBED" if strip_m else ""
                self._set_status(f"EXPORTED CLEAN PDF  •  {Path(out).name}{tag}")
            except Exception as exc:
                messagebox.showerror("Export Error", str(exc))
        elif self.image_curr is not None and self.file_path is not None:
            out = filedialog.asksaveasfilename(
                title="Export Clean File",
                initialfile=f"{self.file_path.stem}_clean{self.file_path.suffix or '.png'}",
                defaultextension=self.file_path.suffix or ".png",
                filetypes=[
                    ("PNG", "*.png"),
                    ("JPEG", "*.jpg"),
                    ("WebP", "*.webp"),
                    ("TIFF", "*.tif"),
                    ("BMP", "*.bmp"),
                    ("PDF (single page)", "*.pdf"),
                ],
            )
            if not out:
                return
            if save_image_unicode(out, self.image_curr, strip_metadata=strip_m):
                tag = "  •  METADATA SCRUBBED" if strip_m else ""
                self._set_status(f"EXPORTED  •  {Path(out).name}{tag}")
            else:
                messagebox.showerror("Export Error", "Failed to save file.")
        else:
            messagebox.showinfo("No Media", "Open an image or PDF first.")

    # ── Editing & Privacy Actions ────────────────────────────────────
    def _apply_edit(self, fn, label: str) -> None:
        if self.image_curr is None:
            messagebox.showinfo("No Media", "Open an image or PDF first.")
            return
        self.history.append(self.image_curr.copy())
        self.image_curr = fn(self.image_curr)
        if self.is_pdf and self.pdf:
            self.pdf.set_edited_page(self.current_page_idx, self.image_curr)
        self.canvas.set_image(self.image_curr, self.image_orig, keep_mask=False)
        h, w = self.image_curr.shape[:2]
        self.res_label.configure(text=f"{w}×{h}")
        self._set_status(f"{label}  •  ({w}×{h})")

    def apply_blur_mask(self) -> None:
        if self.image_curr is None or not self.canvas.has_mask():
            messagebox.showinfo("No Mask", "Draw a Brush/Box mask over the area to blur first.")
            return
        mask = self.canvas.get_mask()
        self._apply_edit(lambda im: blur_masked_region(im, mask, 35), "BLUR APPLIED")

    def apply_pixelate_mask(self) -> None:
        if self.image_curr is None or not self.canvas.has_mask():
            messagebox.showinfo("No Mask", "Draw a Brush/Box mask over the area to pixelate first.")
            return
        mask = self.canvas.get_mask()
        self._apply_edit(lambda im: pixelate_masked_region(im, mask, 16), "PIXELATE APPLIED")

    def apply_tone_grade(self) -> None:
        if self.image_curr is None:
            messagebox.showinfo("No Media", "Open an image or PDF first.")
            return
        exp = float(self.exp_slider.get())
        con = float(self.con_slider.get())
        shp = float(self.shp_slider.get())
        self._apply_edit(lambda im: adjust_grade(im, exp, con, shp), "TONE GRADE APPLIED")
        self.exp_slider.set(0)
        self.con_slider.set(1.0)
        self.shp_slider.set(0.0)

    def clear_mask(self) -> None:
        self.canvas.clear_mask()
        self._set_status("MASK CLEARED")

    def undo(self) -> None:
        if not self.history:
            self._set_status("NOTHING TO UNDO")
            return
        self.image_curr = self.history.pop()
        if self.is_pdf and self.pdf:
            self.pdf.set_edited_page(self.current_page_idx, self.image_curr)
        self.canvas.set_image(self.image_curr, self.image_orig)
        h, w = self.image_curr.shape[:2]
        self.res_label.configure(text=f"{w}×{h}")
        self._set_status("UNDID LAST OPERATION")

    def reset_current(self) -> None:
        if self.image_orig is None:
            return
        if self.is_pdf and self.pdf:
            self.pdf.reset_page(self.current_page_idx)
            self._render_current_pdf_page()
            self._render_media_pool()
        else:
            self.image_curr = self.image_orig.copy()
            self.canvas.set_image(self.image_curr, self.image_orig)
        self.history.clear()
        self._set_status("SOURCE RESET")

    def run_auto_detect(self) -> None:
        if self.image_curr is None:
            messagebox.showinfo("No Media", "Open an image or PDF first.")
            return
        preset = self.preset_var.get()
        sens = float(self.sens_slider.get())
        self._set_status(f"DETECTING  •  {preset.upper()}...")
        self.update_idletasks()
        mask = detect_watermark_mask(self.image_curr, preset=preset, sensitivity=sens)
        self.mask_eye_var.set(True)
        self.canvas.set_mask(mask)
        self._set_status(f"AUTO-DETECTED {self.canvas.mask_coverage_pct():.1f}%  •  REFINE OR APPLY")

    def apply_removal(self) -> None:
        if self.image_curr is None:
            messagebox.showinfo("No Media", "Open an image or PDF first.")
            return
        mask = self.canvas.get_mask()
        if mask is None or mask.max() == 0:
            messagebox.showinfo("No Mask", "Paint a mask, draw a box, or click DETECT MASK first.")
            return

        engine = self.engine_var.get()
        match_grain = bool(self.match_grain_var.get())
        prefer_gpu = bool(self.prefer_gpu_var.get())
        self.apply_btn.configure(state="disabled", text="PROCESSING...")
        self._set_status(f"PROCESSING  •  {engine.upper()}...")

        def worker():
            if self.is_pdf and self.pdf and self.apply_all_var.get():
                for idx in range(self.pdf.page_count):
                    page_img = self.pdf.render_page(idx, dpi=180)
                    cleaned = remove_watermark(page_img, mask, engine=engine, match_grain=match_grain, prefer_gpu=prefer_gpu)
                    self.pdf.set_edited_page(idx, cleaned)
                new_curr = self.pdf.render_page(self.current_page_idx, dpi=180)
                msg = f"CLEANED ALL {self.pdf.page_count} PDF PAGES  •  {engine}"
            else:
                new_curr = remove_watermark(self.image_curr, mask, engine=engine, match_grain=match_grain, prefer_gpu=prefer_gpu)
                if self.is_pdf and self.pdf:
                    self.pdf.set_edited_page(self.current_page_idx, new_curr)
                msg = f"WATERMARK REMOVED  •  {engine}"

            def done():
                self.history.append(self.image_curr.copy())
                self.image_curr = new_curr
                self.canvas.set_image(self.image_curr, self.image_orig, keep_mask=False)
                self.apply_btn.configure(state="normal", text="APPLY REMOVAL")
                if self.is_pdf:
                    self._render_media_pool()
                self._on_mask_updated()
                self._set_status(msg)

            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    # ── PDF Extra Tools ──────────────────────────────────────────────
    def clean_pdf_text(self) -> None:
        if not self.is_pdf or not self.pdf:
            messagebox.showinfo("PDF Only", "Open a PDF first.")
            return
        raw = self.pdf_text_entry.get().strip()
        if not raw:
            messagebox.showinfo("Enter Text", "Type watermark text to remove (comma-separated for multiple).")
            return
        count = self.pdf.remove_vector_text(
            [k.strip() for k in raw.split(",") if k.strip()],
            apply_all=self.apply_all_var.get(),
            page_index=self.current_page_idx,
        )
        self._render_current_pdf_page()
        self._render_media_pool()
        self._set_status(f"REMOVED {count} VECTOR TEXT MATCH(ES) LOSSLESSLY")

    def clean_pdf_annots(self) -> None:
        if not self.is_pdf or not self.pdf:
            messagebox.showinfo("PDF Only", "Open a PDF first.")
            return
        count = self.pdf.remove_annotations_and_stamps(
            apply_all=self.apply_all_var.get(),
            page_index=self.current_page_idx,
        )
        self._render_current_pdf_page()
        self._render_media_pool()
        self._set_status(f"REMOVED {count} STAMP / ANNOTATION(S) LOSSLESSLY")

    def export_page_png(self) -> None:
        if not self.is_pdf or self.image_curr is None:
            messagebox.showinfo("PDF Only", "Open a PDF first.")
            return
        out = filedialog.asksaveasfilename(
            title="Export Current Page as PNG",
            initialfile=f"{self.file_path.stem}_page{self.current_page_idx + 1}.png",
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg")],
        )
        if out and save_image_unicode(out, self.image_curr, strip_metadata=True):
            self._set_status(f"EXPORTED PAGE PNG  •  {Path(out).name}")

    def flatten_pdf(self) -> None:
        if not self.is_pdf or not self.pdf:
            messagebox.showinfo("PDF Only", "Open a PDF first.")
            return
        self._set_status("FLATTENING ALL PDF PAGES...")
        self.update_idletasks()
        for idx in range(self.pdf.page_count):
            img = self.pdf.render_page(idx, dpi=180)
            self.pdf.set_edited_page(idx, img)
        self._render_media_pool()
        self._set_status("FLATTENED ALL PAGES  •  ZERO HIDDEN LAYERS ON EXPORT")

    # ── Metadata Inspector Popup ─────────────────────────────────────
    def show_metadata_popup(self) -> None:
        if self.file_path is None or not self.file_path.exists():
            messagebox.showinfo("No Media", "Open a file first to inspect metadata.")
            return
        info = inspect_file_metadata(self.file_path)
        lines = [f"{k}: {v}" for k, v in info.items()]
        messagebox.showinfo(f"Metadata Inspector — {self.file_path.name}", "\n".join(lines))

    # ── Batch Folder ─────────────────────────────────────────────────
    def batch_clean_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder of Images to Auto-Clean")
        if not folder:
            return
        src = Path(folder)
        out_dir = src / "cleaned_output"
        files = []
        for pattern in SUPPORTED_IMAGE_EXTS:
            files.extend(src.glob(pattern))
        if not files:
            messagebox.showinfo("No Images", "No supported images found in that folder.")
            return
        out_dir.mkdir(exist_ok=True)
        preset = self.preset_var.get()
        sens = float(self.sens_slider.get())
        engine = self.engine_var.get()
        match_grain = bool(self.match_grain_var.get())
        self._set_status(f"BATCH PROCESSING {len(files)} IMAGES...")

        def worker():
            ok_count = 0
            for f in files:
                img = load_image_unicode(f)
                if img is None:
                    continue
                mask = detect_watermark_mask(img, preset=preset, sensitivity=sens)
                cleaned = remove_watermark(img, mask, engine=engine, match_grain=match_grain)
                if save_image_unicode(out_dir / f.name, cleaned, strip_metadata=True):
                    ok_count += 1
            self.after(0, lambda: self._set_status(f"BATCH DONE  •  {ok_count}/{len(files)} CLEANED IN cleaned_output/"))

        threading.Thread(target=worker, daemon=True).start()

    # ── Drag & Drop, OCR Mask & Compare Export ───────────────────────
    def _setup_drag_and_drop(self) -> None:
        try:
            import windnd
            windnd.hook_dropfiles(self, func=self._on_drop_files)
        except Exception:
            pass

    def _on_drop_files(self, files) -> None:
        if not files:
            return
        raw = files[0]
        path_str = raw.decode("utf-8", errors="ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
        p = Path(path_str)
        if not p.is_file():
            return
        if p.suffix.lower() == ".pdf":
            self.after(0, lambda: self._open_pdf_path(p))
        else:
            self.after(0, lambda: self._load_image_path(p))

    def _open_pdf_path(self, p: Path) -> None:
        try:
            if self.pdf:
                self.pdf.close()
            self.pdf = PDFDocumentHandler(p)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not open PDF:\n{exc}")
            return
        self.is_pdf = True
        self.file_path = p
        self.current_page_idx = 0
        self.history.clear()
        self.file_pill.configure(text=p.name, text_color=TXT)
        self._render_current_pdf_page()
        self._render_media_pool()
        self._set_status(f"LOADED PDF  •  {self.pdf.page_count} PAGES")

    def run_ocr_detect(self) -> None:
        if self.image_curr is None:
            messagebox.showinfo("No Media", "Open an image or PDF first.")
            return
        kw = self.ocr_kw_entry.get().strip()
        self._set_status("RUNNING OFFLINE OCR TEXT SCAN...")

        def worker():
            try:
                mask, count = detect_ocr_text_mask(self.image_curr, keywords=kw or None)
            except Exception as exc:
                self.after(0, lambda: messagebox.showerror("OCR Error", str(exc)))
                return

            def done():
                self.mask_eye_var.set(True)
                self.canvas.set_mask(mask)
                self._set_status(f"OCR MASKED {count} TEXT REGION(S) ({self.canvas.mask_coverage_pct():.1f}%)")

            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def export_compare_image(self) -> None:
        if self.image_orig is None or self.image_curr is None:
            messagebox.showinfo("No Media", "Open and clean a file first.")
            return
        default_name = f"{self.file_path.stem}_compare.png" if self.file_path else "compare.png"
        out = filedialog.asksaveasfilename(
            title="Export Before / After Comparison",
            initialfile=default_name,
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg")],
        )
        if not out:
            return
        comp = create_before_after_comparison(self.image_orig, self.image_curr, split_pos=self.canvas.split_pos)
        if save_image_unicode(out, comp, strip_metadata=True):
            self._set_status(f"EXPORTED COMPARE  •  {Path(out).name}")
