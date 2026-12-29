"""
Watermark Studio — DaVinci Resolve-style Desktop GUI (v1.1 Polish).
100% Offline Image & PDF Watermark Remover, Editor & Metadata Scrubber.

Upgrades in v1.1:
- Interactive clickable Drop Zone (drop files, multiple files, OR entire folders)
- Paste directly from clipboard (Ctrl+V or Paste button)
- Clean tabbed Inspector synced with bottom dock (CLEAN / EDIT / PDF — zero clutter!)
- Subtle dark Resolve scrollbars (no jarring light-gray bars)
- Mini thumbnails in Media Pool + Quick Clear/Add buttons
- Full keyboard shortcuts: Ctrl+O, Ctrl+S, Ctrl+Z, Ctrl+V, [ / ], Space, Left/Right
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional

import customtkinter as ctk
import cv2
import numpy as np
from PIL import Image, ImageGrab

from engine.image_engine import (
    SUPPORTED_IMAGE_EXTS,
    adjust_grade,
    auto_trim_borders,
    blur_masked_region,
    create_before_after_comparison,
    detect_ocr_text_mask,
    detect_watermark_mask,
    flip_image,
    has_lama_model,
    inspect_file_metadata,
    is_cuda_available,
    load_image_unicode,
    pixelate_masked_region,
    remove_watermark,
    rotate_image,
    save_image_unicode,
    upscale_2x,
)
from engine.pdf_engine import PDFDocumentHandler, detect_repeating_text_candidates
from engine.watermark_engine import (
    PLACEMENT_OPTIONS,
    WATERMARK_COLORS,
    apply_custom_watermark,
)
from ui.canvas_view import ResolveViewerCanvas

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# DaVinci Resolve Matte Theme Tokens
BG_SHELL = "#121214"
BG_PANEL = "#18181b"
BG_CARD = "#202126"
BG_CTRL = "#2a2b32"
BG_CTRL_HOVER = "#363841"
BORDER = "#2d2e35"
SCROLL_BTN = "#2c2d34"
SCROLL_HOVER = "#3d3f49"
ACCENT = "#3b82f6"
ACCENT_HOVER = "#60a5fa"
CYAN = "#38bdf8"
TXT = "#ececef"
TXT_MUTED = "#90929b"
TXT_DIM = "#60626b"

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


class WatermarkRemoverApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Watermark Studio — 100% Offline")
        self.geometry("1380x860")
        self.minsize(1060, 680)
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
        self._thumb_cache: Dict[str, ctk.CTkImage] = {}
        self.active_dock_tab: str = "CLEAN"
        self.wm_logo_path: Optional[Path] = None

        self._build_ui()
        self.canvas.on_mask_change = self._on_mask_updated
        self.canvas.on_zoom_change = self._on_zoom_updated
        self.canvas.on_empty_click = self.open_any_file
        self._refresh_engine_badge()
        self._bind_shortcuts()
        self._setup_drag_and_drop()
        self._switch_inspector_tab("CLEAN")
        self._set_status("READY  •  100% OFFLINE  •  DROP FILES OR CTRL+V TO PASTE")
        self.after(60, self._maximize_window)

    def _maximize_window(self) -> None:
        try:
            self.state("zoomed")
        except Exception:
            pass

    def _set_app_icon(self) -> None:
        try:
            base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent))
            ico = base / "assets" / "app_icon.ico"
            if ico.is_file():
                self.iconbitmap(str(ico))
        except Exception:
            pass

    # ── UI Construction ──────────────────────────────────────────────
    def _build_ui(self) -> None:
        # 1) Top Header Bar
        header = ctk.CTkFrame(self, height=58, fg_color="#17171a", corner_radius=0)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(header, text="●", font=("Segoe UI", 18, "bold"), text_color=ACCENT).pack(side="left", padx=(18, 8))
        ctk.CTkLabel(header, text="WATERMARK STUDIO", font=("Segoe UI", 20, "bold"), text_color=TXT).pack(side="left", padx=(0, 16))

        self.file_pill = ctk.CTkLabel(
            header, text="No Media", font=("Segoe UI", 11, "bold"), text_color=TXT_MUTED,
            fg_color="#23242a", corner_radius=8, padx=12, pady=4,
        )
        self.file_pill.pack(side="left", padx=(0, 8))

        self.ai_badge = ctk.CTkLabel(
            header, text="OFFLINE", font=("Segoe UI", 10, "bold"), text_color="#b7f5c4",
            fg_color="#1c4427", corner_radius=8, padx=10, pady=4,
        )
        self.ai_badge.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            header, text="EXPORT", width=102, height=36, corner_radius=8,
            font=("Segoe UI", 12, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#ffffff", command=self.save_file,
        ).pack(side="right", padx=(8, 16))

        ctk.CTkButton(header, text="Inspect", width=76, height=34, corner_radius=8, font=("Segoe UI", 12), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.show_metadata_popup).pack(side="right", padx=4)
        ctk.CTkButton(header, text="Paste", width=70, height=34, corner_radius=8, font=("Segoe UI", 12), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.paste_from_clipboard).pack(side="right", padx=4)
        ctk.CTkButton(header, text="Batch", width=70, height=34, corner_radius=8, font=("Segoe UI", 12), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.batch_clean_folder).pack(side="right", padx=4)
        ctk.CTkButton(header, text="Open", width=76, height=34, corner_radius=8, font=("Segoe UI", 12, "bold"), fg_color="#263442", hover_color="#314457", text_color="#d6ecff", command=self.open_any_file).pack(side="right", padx=4)

        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", side="top")

        # 2) Bottom Status Strip + Dock
        status_strip = ctk.CTkFrame(self, height=24, fg_color="#0f0f11", corner_radius=0)
        status_strip.pack(fill="x", side="bottom")
        status_strip.pack_propagate(False)
        self.status_label = ctk.CTkLabel(status_strip, text="READY", font=("Segoe UI", 10), text_color=TXT_MUTED, anchor="w")
        self.status_label.pack(side="left", padx=12)
        self.shortcut_hint = ctk.CTkLabel(
            status_strip, text="Ctrl+V Paste  •  [ ] Brush  •  Space Before/After  •  Ctrl+Z Undo",
            font=("Segoe UI", 9), text_color=TXT_DIM,
        )
        self.shortcut_hint.pack(side="left", padx=18)
        self.mask_stat_label = ctk.CTkLabel(status_strip, text="MASK: 0.0%", font=("Segoe UI", 10, "bold"), text_color=TXT_DIM, anchor="e")
        self.mask_stat_label.pack(side="right", padx=12)

        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", side="bottom")

        dock = ctk.CTkFrame(self, height=48, fg_color="#161619", corner_radius=0)
        dock.pack(fill="x", side="bottom")
        dock.pack_propagate(False)
        dock_center = ctk.CTkFrame(dock, fg_color="transparent")
        dock_center.pack(expand=True, fill="y")

        self.dock_buttons = {}
        for tab in ("MEDIA", "CLEAN", "MARK", "EDIT", "PDF", "EXPORT"):
            btn = ctk.CTkButton(
                dock_center, text=tab, width=104, height=34, corner_radius=8,
                font=("Segoe UI", 11, "bold"),
                fg_color=BG_CARD if tab == "CLEAN" else "transparent",
                hover_color="#25262d",
                text_color=ACCENT_HOVER if tab == "CLEAN" else TXT_MUTED,
                command=lambda t=tab: self._on_dock_tab(t),
            )
            btn.pack(side="left", padx=5, pady=7)
            self.dock_buttons[tab] = btn

        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", side="bottom")

        # 3) Main 3-Pane Workspace
        workspace = ctk.CTkFrame(self, fg_color=BG_SHELL, corner_radius=0)
        workspace.pack(fill="both", expand=True)

        # LEFT: Media Pool
        left_panel = ctk.CTkFrame(workspace, width=242, fg_color=BG_PANEL, corner_radius=0)
        left_panel.pack(side="left", fill="y")
        left_panel.pack_propagate(False)
        mp_hdr = ctk.CTkFrame(left_panel, height=38, fg_color="#141417", corner_radius=0)
        mp_hdr.pack(fill="x")
        mp_hdr.pack_propagate(False)
        ctk.CTkLabel(mp_hdr, text="MEDIA POOL", font=("Segoe UI", 11, "bold"), text_color=TXT_MUTED).pack(side="left", padx=12)
        ctk.CTkButton(mp_hdr, text="Clear", width=46, height=24, corner_radius=6, font=("Segoe UI", 10), fg_color="transparent", hover_color=BG_CTRL, text_color=TXT_DIM, command=self.clear_media_pool).pack(side="right", padx=(0, 8))
        ctk.CTkButton(mp_hdr, text="+ Add", width=54, height=24, corner_radius=6, font=("Segoe UI", 10, "bold"), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, text_color=TXT, command=self.open_any_file).pack(side="right", padx=3)

        self.media_list_frame = ctk.CTkScrollableFrame(
            left_panel, fg_color=BG_PANEL, corner_radius=0,
            scrollbar_button_color=SCROLL_BTN, scrollbar_button_hover_color=SCROLL_HOVER,
            scrollbar_fg_color=BG_PANEL,
        )
        self.media_list_frame.pack(fill="both", expand=True, padx=4, pady=4)
        self._render_media_pool()
        ctk.CTkFrame(workspace, width=1, fg_color=BORDER, corner_radius=0).pack(side="left", fill="y")

        # RIGHT: Inspector (tabbed frames — zero messy scrolling!)
        inspector_outer = ctk.CTkFrame(workspace, width=338, fg_color=BG_PANEL, corner_radius=0)
        inspector_outer.pack(side="right", fill="y")
        inspector_outer.pack_propagate(False)

        insp_hdr = ctk.CTkFrame(inspector_outer, height=38, fg_color="#141417", corner_radius=0)
        insp_hdr.pack(fill="x")
        insp_hdr.pack_propagate(False)
        ctk.CTkLabel(insp_hdr, text="INSPECTOR", font=("Segoe UI", 11, "bold"), text_color=TXT_MUTED).pack(side="left", padx=12)
        self.insp_seg = ctk.CTkSegmentedButton(
            insp_hdr, values=["CLEAN", "MARK", "EDIT", "PDF"], height=26, corner_radius=7,
            selected_color=BG_CTRL_HOVER, unselected_color="#1a1a1f",
            text_color=TXT, font=("Segoe UI", 10, "bold"),
            command=self._switch_inspector_tab,
        )
        self.insp_seg.set("CLEAN")
        self.insp_seg.pack(side="right", padx=8, pady=6)

        self.inspector_body = ctk.CTkFrame(inspector_outer, fg_color=BG_PANEL, corner_radius=0)
        self.inspector_body.pack(fill="both", expand=True, padx=10, pady=8)

        # Build 4 clean Inspector tabs
        self.tab_clean = ctk.CTkFrame(self.inspector_body, fg_color="transparent")
        self.tab_mark = ctk.CTkScrollableFrame(
            self.inspector_body, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=SCROLL_BTN, scrollbar_button_hover_color=SCROLL_HOVER,
            scrollbar_fg_color=BG_PANEL,
        )
        self.tab_edit = ctk.CTkFrame(self.inspector_body, fg_color="transparent")
        self.tab_pdf = ctk.CTkFrame(self.inspector_body, fg_color="transparent")

        self._build_clean_tab(self.tab_clean)
        self._build_mark_tab(self.tab_mark)
        self._build_edit_tab(self.tab_edit)
        self._build_pdf_tab(self.tab_pdf)

        ctk.CTkFrame(workspace, width=1, fg_color=BORDER, corner_radius=0).pack(side="right", fill="y")

        # CENTER: Viewer Monitor
        viewer_col = ctk.CTkFrame(workspace, fg_color="#0e0e10", corner_radius=0)
        viewer_col.pack(side="left", fill="both", expand=True)

        v_top = ctk.CTkFrame(viewer_col, height=40, fg_color="#151518", corner_radius=0)
        v_top.pack(fill="x")
        v_top.pack_propagate(False)
        self.view_seg = ctk.CTkSegmentedButton(
            v_top, values=["Processed", "Split", "Original", "Mask"], height=28, corner_radius=7,
            selected_color="#2f3038", selected_hover_color="#3b3d47",
            unselected_color="#1a1a1f", unselected_hover_color="#24252c",
            text_color=TXT, font=("Segoe UI", 11), command=self._on_view_mode_change,
        )
        self.view_seg.set("Processed")
        self.view_seg.pack(side="left", padx=10, pady=6)

        self.mask_eye_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            v_top, text="Overlay", variable=self.mask_eye_var, font=("Segoe UI", 11),
            text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=16, checkbox_height=16, corner_radius=4,
            command=self._on_toggle_overlay,
        ).pack(side="right", padx=12)
        ctk.CTkButton(
            v_top, text="Save Compare", width=106, height=26, corner_radius=7,
            font=("Segoe UI", 10, "bold"), fg_color="#25262d", hover_color="#33353e",
            text_color=ACCENT_HOVER, command=self.export_compare_image,
        ).pack(side="right", padx=6, pady=7)
        self.res_label = ctk.CTkLabel(v_top, text="", font=("Segoe UI", 10), text_color=TXT_DIM)
        self.res_label.pack(side="right", padx=6)

        self.canvas = ResolveViewerCanvas(viewer_col)
        self.canvas.pack(fill="both", expand=True)

        v_bot = ctk.CTkFrame(viewer_col, height=42, fg_color="#151518", corner_radius=0)
        v_bot.pack(fill="x")
        v_bot.pack_propagate(False)
        t_left = ctk.CTkFrame(v_bot, fg_color="transparent")
        t_left.pack(side="left", padx=10)
        ctk.CTkButton(t_left, text="−", width=30, height=28, corner_radius=7, font=("Segoe UI", 13, "bold"), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self.canvas.step_zoom(-0.2)).pack(side="left", padx=2)
        self.zoom_label = ctk.CTkButton(t_left, text="FIT", width=54, height=28, corner_radius=7, font=("Segoe UI", 10, "bold"), fg_color="#222329", hover_color=BG_CTRL_HOVER, command=self.canvas.reset_zoom)
        self.zoom_label.pack(side="left", padx=2)
        ctk.CTkButton(t_left, text="+", width=30, height=28, corner_radius=7, font=("Segoe UI", 13, "bold"), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self.canvas.step_zoom(0.2)).pack(side="left", padx=2)

        t_center = ctk.CTkFrame(v_bot, fg_color="transparent")
        t_center.pack(expand=True)
        ctk.CTkButton(t_center, text="◀|", width=38, height=28, corner_radius=7, font=("Segoe UI", 11), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.prev_page).pack(side="left", padx=3)
        self.page_label = ctk.CTkLabel(t_center, text="01 / 01", font=("Consolas", 13, "bold"), text_color=ACCENT_HOVER, width=88)
        self.page_label.pack(side="left", padx=8)
        ctk.CTkButton(t_center, text="|▶", width=38, height=28, corner_radius=7, font=("Segoe UI", 11), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.next_page).pack(side="left", padx=3)

    def _build_clean_tab(self, parent) -> None:
        c_mask = self._card(parent, "MASK TOOLS")
        self.tool_seg = ctk.CTkSegmentedButton(
            c_mask, values=["Brush", "Box", "Eraser"], corner_radius=8,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            unselected_color=BG_CTRL, unselected_hover_color=BG_CTRL_HOVER,
            text_color=TXT, height=32, font=("Segoe UI", 11, "bold"), command=self._on_tool_change,
        )
        self.tool_seg.set("Brush")
        self.tool_seg.pack(fill="x", padx=10, pady=(4, 8))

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
        self.brush_slider.pack(fill="x", padx=10, pady=(2, 8))

        row_mc = ctk.CTkFrame(c_mask, fg_color="transparent")
        row_mc.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkButton(row_mc, text="Clear Mask", height=30, corner_radius=8, font=("Segoe UI", 11), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.clear_mask).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(row_mc, text="Undo", height=30, corner_radius=8, width=74, font=("Segoe UI", 11), fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.undo).pack(side="right", padx=(3, 0))

        c_auto = self._card(parent, "AUTO-DETECT")
        self.preset_var = ctk.StringVar(value="Light / White Text")
        ctk.CTkOptionMenu(
            c_auto, variable=self.preset_var,
            values=["Light / White Text", "Dark Text / Stamps", "Corner Logo", "Diagonal / Repeated Text"],
            fg_color=BG_CTRL, button_color="#35363f", button_hover_color="#444652", height=30,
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
        self.sens_slider.pack(fill="x", padx=10, pady=(2, 8))
        ctk.CTkButton(
            c_auto, text="DETECT MASK (CV)", height=32, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#293845", hover_color="#35495a", text_color="#d4ecff", command=self.run_auto_detect,
        ).pack(fill="x", padx=10, pady=(0, 6))

        self.ocr_kw_entry = ctk.CTkEntry(
            c_auto, placeholder_text="OCR keyword filter (optional)", corner_radius=8,
            fg_color="#16161a", border_color=BORDER, height=30, font=("Segoe UI", 11),
        )
        self.ocr_kw_entry.pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkButton(
            c_auto, text="OCR AUTO-TEXT MASK", height=32, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#243a2c", hover_color="#2f4d3a", text_color="#c6f5d4", command=self.run_ocr_detect,
        ).pack(fill="x", padx=10, pady=(0, 8))

        c_eng = self._card(parent, "INPAINT ENGINE")
        self.engine_var = ctk.StringVar(value="Fast (OpenCV Telea)")
        self.engine_menu = ctk.CTkOptionMenu(
            c_eng, variable=self.engine_var, values=self._available_engines(),
            fg_color=BG_CTRL, button_color="#35363f", button_hover_color="#444652", height=30,
        )
        self.engine_menu.pack(fill="x", padx=10, pady=(4, 8))

        self.match_grain_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text="Match local grain (natural blend)", variable=self.match_grain_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 5))

        self.strip_meta_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text="Scrub EXIF / XMP / PDF history", variable=self.strip_meta_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=CYAN, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 5))

        gpu_text = "Prefer GPU (CUDA Ready)" if is_cuda_available() else "Prefer GPU (CPU Fallback)"
        self.prefer_gpu_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text=gpu_text, variable=self.prefer_gpu_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 5))

        self.auto_download_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_eng, text="Auto-save to Downloads after Apply", variable=self.auto_download_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color="#3fa364", checkbox_width=14, checkbox_height=14,
        ).pack(anchor="w", padx=10, pady=(0, 10))

        self.apply_btn = ctk.CTkButton(
            c_eng, text="APPLY REMOVAL", height=40, corner_radius=8,
            font=("Segoe UI", 12, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#ffffff", command=self.apply_removal,
        )
        self.apply_btn.pack(fill="x", padx=10, pady=(0, 6))

        row_after = ctk.CTkFrame(c_eng, fg_color="transparent")
        row_after.pack(fill="x", padx=10, pady=(0, 10))
        self.download_btn = ctk.CTkButton(
            row_after, text="⬇ Download", height=30, corner_radius=8,
            font=("Segoe UI", 11, "bold"), fg_color="#243a2c", hover_color="#2f4d3a",
            text_color="#c6f5d4", command=self.download_current,
        )
        self.download_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(
            row_after, text="Reset", width=68, height=28, corner_radius=8,
            fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, text_color=TXT_MUTED,
            command=self.reset_current,
        ).pack(side="right", padx=(4, 0))

    def _build_edit_tab(self, parent) -> None:
        c_priv = self._card(parent, "PRIVACY REDACT (USE MASK)")
        r_p = ctk.CTkFrame(c_priv, fg_color="transparent")
        r_p.pack(fill="x", padx=10, pady=(6, 10))
        ctk.CTkButton(r_p, text="Blur Mask", height=32, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.apply_blur_mask).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(r_p, text="Pixelate", height=32, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.apply_pixelate_mask).pack(side="right", fill="x", expand=True, padx=(4, 0))

        c_geo = self._card(parent, "GEOMETRY & UPSCALE")
        r_t = ctk.CTkFrame(c_geo, fg_color="transparent")
        r_t.pack(fill="x", padx=10, pady=(6, 6))
        ctk.CTkButton(r_t, text="↺ 90°", height=30, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(lambda im: rotate_image(im, False), "ROTATED 90° CCW")).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ctk.CTkButton(r_t, text="↻ 90°", height=30, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(lambda im: rotate_image(im, True), "ROTATED 90° CW")).pack(side="left", fill="x", expand=True, padx=3)
        ctk.CTkButton(r_t, text="Flip H", height=30, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(lambda im: flip_image(im, True), "FLIPPED HORIZONTAL")).pack(side="right", fill="x", expand=True, padx=(3, 0))

        r_u = ctk.CTkFrame(c_geo, fg_color="transparent")
        r_u.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkButton(r_u, text="Upscale 2×", height=30, corner_radius=8, fg_color="#293845", hover_color="#35495a", text_color="#d4ecff", command=lambda: self._apply_edit(upscale_2x, "UPSCALED 2×")).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(r_u, text="Auto Trim", height=30, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=lambda: self._apply_edit(auto_trim_borders, "TRIMMED BORDERS")).pack(side="right", fill="x", expand=True, padx=(4, 0))

        c_tone = self._card(parent, "COLOR / TONE GRADE")
        ctk.CTkLabel(c_tone, text="Exposure", font=("Segoe UI", 11), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10, pady=(4, 0))
        self.exp_slider = ctk.CTkSlider(c_tone, from_=-60, to=60, number_of_steps=60, button_color=ACCENT, progress_color=ACCENT)
        self.exp_slider.set(0)
        self.exp_slider.pack(fill="x", padx=10, pady=(2, 8))

        ctk.CTkLabel(c_tone, text="Contrast", font=("Segoe UI", 11), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10)
        self.con_slider = ctk.CTkSlider(c_tone, from_=0.6, to=1.6, number_of_steps=50, button_color=ACCENT, progress_color=ACCENT)
        self.con_slider.set(1.0)
        self.con_slider.pack(fill="x", padx=10, pady=(2, 8))

        ctk.CTkLabel(c_tone, text="Sharpness", font=("Segoe UI", 11), text_color=TXT_MUTED, anchor="w").pack(fill="x", padx=10)
        self.shp_slider = ctk.CTkSlider(c_tone, from_=0.0, to=1.5, number_of_steps=30, button_color=CYAN, progress_color=CYAN)
        self.shp_slider.set(0.0)
        self.shp_slider.pack(fill="x", padx=10, pady=(2, 10))

        ctk.CTkButton(c_tone, text="APPLY TONE GRADE", height=38, corner_radius=8, font=("Segoe UI", 11, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#ffffff", command=self.apply_tone_grade).pack(fill="x", padx=10, pady=(0, 10))

    def _build_pdf_tab(self, parent) -> None:
        c_pdf = self._card(parent, "LOSSLESS VECTOR CLEAN")
        ctk.CTkLabel(
            c_pdf, text="Removes real PDF text glyphs cleanly\nwithout painting white boxes.",
            font=("Segoe UI", 10), text_color=TXT_DIM, justify="left", anchor="w",
        ).pack(fill="x", padx=10, pady=(2, 6))

        self.pdf_text_entry = ctk.CTkEntry(c_pdf, placeholder_text="Watermark text (e.g. DRAFT)", fg_color="#16161a", border_color=BORDER, height=32)
        self.pdf_text_entry.pack(fill="x", padx=10, pady=(2, 8))

        self.apply_all_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            c_pdf, text="Apply to all PDF pages", variable=self.apply_all_var,
            font=("Segoe UI", 11), fg_color=ACCENT, hover_color=ACCENT_HOVER, checkbox_width=15, checkbox_height=15,
        ).pack(anchor="w", padx=10, pady=(0, 10))

        ctk.CTkButton(c_pdf, text="CLEAN VECTOR TEXT", height=38, corner_radius=8, font=("Segoe UI", 11, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#ffffff", command=self.clean_pdf_text).pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkButton(c_pdf, text="Strip Stamps & Annotations", height=30, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.clean_pdf_annots).pack(fill="x", padx=10, pady=(0, 10))

        c_exp = self._card(parent, "PDF PAGE & FLATTEN TOOLS")
        ctk.CTkButton(c_exp, text="Export Current Page → PNG", height=32, corner_radius=8, fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.export_page_png).pack(fill="x", padx=10, pady=(6, 6))
        ctk.CTkButton(c_exp, text="Flatten PDF (Zero Hidden Layers)", height=32, corner_radius=8, fg_color="#293845", hover_color="#35495a", text_color="#d4ecff", command=self.flatten_pdf).pack(fill="x", padx=10, pady=(0, 10))

    def _build_mark_tab(self, parent) -> None:
        c_src = self._card(parent, "ADD CUSTOM WATERMARK")
        self.wm_mode_seg = ctk.CTkSegmentedButton(
            c_src, values=["Text", "Logo"], height=28,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            unselected_color=BG_CTRL, text_color=TXT,
            command=self._on_wm_mode_change,
        )
        self.wm_mode_seg.set("Text")
        self.wm_mode_seg.pack(fill="x", padx=10, pady=(4, 8))

        self.wm_text_entry = ctk.CTkEntry(
            c_src, placeholder_text="Watermark text (e.g. © Kanak)",
            fg_color="#16161a", border_color=BORDER, height=30,
        )
        self.wm_text_entry.insert(0, "CONFIDENTIAL")
        self.wm_text_entry.pack(fill="x", padx=10, pady=(0, 8))

        self.wm_logo_row = ctk.CTkFrame(c_src, fg_color="transparent")
        self.wm_logo_btn = ctk.CTkButton(
            self.wm_logo_row, text="Choose Logo (PNG/JPG)...", height=28, corner_radius=8,
            fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, command=self.choose_watermark_logo,
        )
        self.wm_logo_btn.pack(fill="x")
        self.wm_logo_label = ctk.CTkLabel(
            self.wm_logo_row, text="No logo selected", font=("Segoe UI", 9),
            text_color=TXT_DIM, anchor="w",
        )
        self.wm_logo_label.pack(fill="x", pady=(2, 0))

        c_pos = self._card(parent, "PLACEMENT & SECTION")
        self.wm_place_var = ctk.StringVar(value="Full Page (Tiled)")
        ctk.CTkOptionMenu(
            c_pos, variable=self.wm_place_var, values=PLACEMENT_OPTIONS,
            fg_color=BG_CTRL, button_color=BG_CTRL_HOVER, dropdown_fg_color=BG_CARD,
            height=28, command=lambda _v: self.preview_custom_watermark(),
        ).pack(fill="x", padx=10, pady=(4, 8))

        ctk.CTkLabel(c_pos, text="Custom X / Y %  (for Custom mode)", font=("Segoe UI", 9), text_color=TXT_DIM, anchor="w").pack(fill="x", padx=10)
        row_xy = ctk.CTkFrame(c_pos, fg_color="transparent")
        row_xy.pack(fill="x", padx=10, pady=(2, 8))
        self.wm_x_slider = ctk.CTkSlider(row_xy, from_=0, to=100, button_color=ACCENT, progress_color=ACCENT)
        self.wm_x_slider.set(50)
        self.wm_x_slider.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.wm_y_slider = ctk.CTkSlider(row_xy, from_=0, to=100, button_color=CYAN, progress_color=CYAN)
        self.wm_y_slider.set(50)
        self.wm_y_slider.pack(side="right", fill="x", expand=True, padx=(4, 0))

        c_sty = self._card(parent, "STYLE & DENSITY")
        r_op = ctk.CTkFrame(c_sty, fg_color="transparent")
        r_op.pack(fill="x", padx=10)
        ctk.CTkLabel(r_op, text="Opacity", font=("Segoe UI", 10), text_color=TXT_MUTED).pack(side="left")
        self.wm_op_val = ctk.CTkLabel(r_op, text="35%", font=("Segoe UI", 10, "bold"), text_color=TXT)
        self.wm_op_val.pack(side="right")
        self.wm_op_slider = ctk.CTkSlider(c_sty, from_=5, to=100, button_color=ACCENT, progress_color=ACCENT, command=lambda v: self.wm_op_val.configure(text=f"{int(v)}%"))
        self.wm_op_slider.set(35)
        self.wm_op_slider.pack(fill="x", padx=10, pady=(2, 6))

        r_sz = ctk.CTkFrame(c_sty, fg_color="transparent")
        r_sz.pack(fill="x", padx=10)
        ctk.CTkLabel(r_sz, text="Size / Scale", font=("Segoe UI", 10), text_color=TXT_MUTED).pack(side="left")
        self.wm_sz_val = ctk.CTkLabel(r_sz, text="14%", font=("Segoe UI", 10, "bold"), text_color=TXT)
        self.wm_sz_val.pack(side="right")
        self.wm_sz_slider = ctk.CTkSlider(c_sty, from_=4, to=60, button_color=ACCENT, progress_color=ACCENT, command=lambda v: self.wm_sz_val.configure(text=f"{int(v)}%"))
        self.wm_sz_slider.set(14)
        self.wm_sz_slider.pack(fill="x", padx=10, pady=(2, 6))

        r_ang = ctk.CTkFrame(c_sty, fg_color="transparent")
        r_ang.pack(fill="x", padx=10)
        ctk.CTkLabel(r_ang, text="Angle", font=("Segoe UI", 10), text_color=TXT_MUTED).pack(side="left")
        self.wm_ang_val = ctk.CTkLabel(r_ang, text="-30°", font=("Segoe UI", 10, "bold"), text_color=TXT)
        self.wm_ang_val.pack(side="right")
        self.wm_ang_slider = ctk.CTkSlider(c_sty, from_=-90, to=90, button_color=CYAN, progress_color=CYAN, command=lambda v: self.wm_ang_val.configure(text=f"{int(v)}°"))
        self.wm_ang_slider.set(-30)
        self.wm_ang_slider.pack(fill="x", padx=10, pady=(2, 6))

        r_sp = ctk.CTkFrame(c_sty, fg_color="transparent")
        r_sp.pack(fill="x", padx=10)
        ctk.CTkLabel(r_sp, text="Tile Spacing", font=("Segoe UI", 10), text_color=TXT_MUTED).pack(side="left")
        self.wm_sp_val = ctk.CTkLabel(r_sp, text="100%", font=("Segoe UI", 10, "bold"), text_color=TXT)
        self.wm_sp_val.pack(side="right")
        self.wm_sp_slider = ctk.CTkSlider(c_sty, from_=50, to=250, button_color=CYAN, progress_color=CYAN, command=lambda v: self.wm_sp_val.configure(text=f"{int(v)}%"))
        self.wm_sp_slider.set(100)
        self.wm_sp_slider.pack(fill="x", padx=10, pady=(2, 8))

        r_col = ctk.CTkFrame(c_sty, fg_color="transparent")
        r_col.pack(fill="x", padx=10, pady=(0, 8))
        self.wm_color_var = ctk.StringVar(value="White")
        ctk.CTkOptionMenu(
            r_col, variable=self.wm_color_var, values=list(WATERMARK_COLORS.keys()),
            width=110, height=26, fg_color=BG_CTRL, button_color=BG_CTRL_HOVER, dropdown_fg_color=BG_CARD,
        ).pack(side="left")
        self.wm_shadow_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            r_col, text="Drop Shadow", variable=self.wm_shadow_var,
            font=("Segoe UI", 10), text_color=TXT_MUTED, fg_color=ACCENT, checkbox_width=14, checkbox_height=14,
        ).pack(side="right")

        r_act = ctk.CTkFrame(c_sty, fg_color="transparent")
        r_act.pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkButton(
            r_act, text="Live Preview", height=30, corner_radius=8,
            fg_color="#1e3250", hover_color="#27426b", text_color="#dbeafe",
            command=self.preview_custom_watermark,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(
            r_act, text="Clear", width=62, height=30, corner_radius=8,
            fg_color=BG_CTRL, hover_color=BG_CTRL_HOVER, text_color=TXT_MUTED,
            command=self.clear_watermark_preview,
        ).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            c_sty, text="APPLY WATERMARK", height=36, corner_radius=6,
            font=("Segoe UI", 11, "bold"), fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#ffffff", command=self.commit_custom_watermark,
        ).pack(fill="x", padx=10, pady=(0, 10))

    def _on_wm_mode_change(self, mode: str) -> None:
        if mode == "Logo":
            self.wm_text_entry.pack_forget()
            self.wm_logo_row.pack(fill="x", padx=10, pady=(0, 8))
        else:
            self.wm_logo_row.pack_forget()
            self.wm_text_entry.pack(fill="x", padx=10, pady=(0, 8))

    def choose_watermark_logo(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose Watermark Logo Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff")],
        )
        if not path:
            return
        self.wm_logo_path = Path(path)
        self.wm_logo_label.configure(text=self.wm_logo_path.name, text_color=CYAN)
        self.preview_custom_watermark()

    def _watermark_params(self) -> dict:
        return dict(
            mode=self.wm_mode_seg.get(),
            text=self.wm_text_entry.get().strip() or "CONFIDENTIAL",
            logo_path=self.wm_logo_path,
            placement=self.wm_place_var.get(),
            opacity=float(self.wm_op_slider.get()) / 100.0,
            scale_pct=float(self.wm_sz_slider.get()),
            angle=float(self.wm_ang_slider.get()),
            spacing_pct=float(self.wm_sp_slider.get()),
            color_name=self.wm_color_var.get(),
            shadow=bool(self.wm_shadow_var.get()),
            custom_x_pct=float(self.wm_x_slider.get()),
            custom_y_pct=float(self.wm_y_slider.get()),
        )

    def preview_custom_watermark(self) -> None:
        if self.image_curr is None:
            return
        params = self._watermark_params()
        if params["mode"] == "Logo" and not params["logo_path"]:
            self._set_status("CHOOSE A LOGO IMAGE FIRST")
            return
        preview = apply_custom_watermark(self.image_curr, **params)
        self.canvas.set_image(preview, self.image_orig, keep_mask=True)
        self._set_status(f"PREVIEW WATERMARK  ?  {params['placement']}  ({int(params['opacity']*100)}%)")

    def clear_watermark_preview(self) -> None:
        if self.image_curr is None:
            return
        self.canvas.set_image(self.image_curr, self.image_orig, keep_mask=True)
        self._set_status("CLEARED WATERMARK PREVIEW")

    def commit_custom_watermark(self) -> None:
        if self.image_curr is None:
            messagebox.showinfo("No Media", "Open, drop, or paste an image or PDF first.")
            return
        params = self._watermark_params()
        if params["mode"] == "Logo" and not params["logo_path"]:
            messagebox.showinfo("No Logo", "Choose a PNG/JPG/WebP logo file first.")
            return
        self.history.append(self.image_curr.copy())
        if self.is_pdf and self.pdf and self.apply_all_var.get():
            for idx in range(self.pdf.page_count):
                p_img = self.pdf.render_page(idx, dpi=180)
                self.pdf.set_edited_page(idx, apply_custom_watermark(p_img, **params))
            self.image_curr = self.pdf.render_page(self.current_page_idx, dpi=180)
            self._render_media_pool()
            msg = f"WATERMARKED ALL {self.pdf.page_count} PDF PAGES"
        else:
            self.image_curr = apply_custom_watermark(self.image_curr, **params)
            if self.is_pdf and self.pdf:
                self.pdf.set_edited_page(self.current_page_idx, self.image_curr)
                self._render_media_pool()
            msg = f"WATERMARK APPLIED  ?  {params['placement']}"
        self.canvas.set_image(self.image_curr, self.image_orig, keep_mask=False)
        if self.auto_download_var.get():
            saved = self.download_current(auto=True)
            self._set_status(f"{msg}  ?  SAVED: {saved.name}" if saved else msg)
        else:
            self._set_status(msg)

    def _switch_inspector_tab(self, tab: str) -> None:
        self.insp_seg.set(tab)
        for frame in (self.tab_clean, self.tab_mark, self.tab_edit, self.tab_pdf):
            frame.pack_forget()
        target = {"CLEAN": self.tab_clean, "MARK": self.tab_mark, "EDIT": self.tab_edit, "PDF": self.tab_pdf}[tab]
        target.pack(fill="both", expand=True)
        for name, btn in self.dock_buttons.items():
            btn.configure(fg_color=BG_CARD if name == tab else "transparent", text_color=ACCENT_HOVER if name == tab else TXT_MUTED)

    def _card(self, parent, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(card, text=title, font=("Segoe UI", 10, "bold"), text_color="#b4b8c4", anchor="w").pack(fill="x", padx=12, pady=(8, 4))
        return card

    def _available_engines(self) -> List[str]:
        engines = ["AI Inpaint (LaMa ONNX)"] if has_lama_model() else []
        engines.extend(["Fast (OpenCV Telea)", "Smooth (OpenCV NS)"])
        return engines

    def _refresh_engine_badge(self) -> None:
        self.engine_menu.configure(values=self._available_engines())
        if has_lama_model():
            self.engine_var.set("AI Inpaint (LaMa ONNX)")
            self.ai_badge.configure(text="OFFLINE • AI READY", fg_color="#1c4427", text_color="#b7f5c4")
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
        if tab == "MEDIA":
            self.open_any_file()
        elif tab == "EXPORT":
            self.save_file()
        else:
            self._switch_inspector_tab(tab)

    # ── Keyboard Shortcuts ───────────────────────────────────────────
    def _bind_shortcuts(self) -> None:
        self.bind("<Control-o>", lambda _e: self.open_any_file())
        self.bind("<Control-s>", lambda _e: self.save_file())
        self.bind("<Control-z>", lambda _e: self.undo())
        self.bind("<Control-v>", lambda _e: self.paste_from_clipboard())
        self.bind("[", lambda _e: self._nudge_brush(-6))
        self.bind("]", lambda _e: self._nudge_brush(6))
        self.bind("<space>", self._toggle_space_compare)
        self.bind("<Left>", lambda _e: self.prev_page())
        self.bind("<Right>", lambda _e: self.next_page())

    def _nudge_brush(self, delta: int) -> None:
        new_val = max(6, min(140, int(self.brush_slider.get()) + delta))
        self.brush_slider.set(new_val)
        self._on_brush_size(new_val)

    def _toggle_space_compare(self, _event) -> None:
        if self.image_curr is None:
            return
        if self.focus_get() and isinstance(self.focus_get(), (ctk.CTkEntry,)):
            return
        nxt = "Original" if self.canvas.view_mode != "original" else "Processed"
        self.view_seg.set(nxt)
        self._on_view_mode_change(nxt)

    # ── Media Pool with Thumbnails ───────────────────────────────────
    def _make_thumb(self, path: Path) -> Optional[ctk.CTkImage]:
        key = str(path)
        if key in self._thumb_cache:
            return self._thumb_cache[key]
        img = load_image_unicode(path)
        if img is None:
            return None
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil = Image.fromarray(rgb)
        pil.thumbnail((36, 36), Image.Resampling.LANCZOS)
        ctk_img = ctk.CTkImage(light_image=pil, dark_image=pil, size=pil.size)
        self._thumb_cache[key] = ctk_img
        return ctk_img

    def clear_media_pool(self) -> None:
        self.media_items.clear()
        self._thumb_cache.clear()
        if self.pdf:
            self.pdf.close()
            self.pdf = None
        self.is_pdf = False
        self.file_path = None
        self.image_orig = None
        self.image_curr = None
        self.history.clear()
        self.canvas.current_bgr = None
        self.canvas.original_bgr = None
        self.canvas.mask = None
        self.canvas.refresh()
        self.file_pill.configure(text="No Media", text_color=TXT_MUTED)
        self.res_label.configure(text="")
        self.page_label.configure(text="01 / 01")
        self._on_mask_updated()
        self._render_media_pool()
        self._set_status("MEDIA POOL CLEARED")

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
                    self.media_list_frame, text=tag, height=30, anchor="w", corner_radius=8,
                    font=("Segoe UI", 11, "bold" if active else "normal"),
                    fg_color="#2e231b" if active else "#1e1f24", hover_color="#382a20",
                    text_color=ACCENT if active else TXT,
                    command=lambda i=idx: self._jump_to_pdf_page(i),
                ).pack(fill="x", padx=3, pady=2)
            return

        if not self.media_items:
            ctk.CTkLabel(
                self.media_list_frame,
                text="Drop images, PDFs,\nor entire folders here.",
                font=("Segoe UI", 10), text_color=TXT_DIM, justify="center",
            ).pack(pady=48)
            return

        for p in self.media_items:
            active = self.file_path == p
            thumb = self._make_thumb(p)
            ctk.CTkButton(
                self.media_list_frame,
                text=p.name if len(p.name) <= 22 else p.name[:19] + "...",
                image=thumb,
                compound="left",
                height=44,
                anchor="w",
                corner_radius=6,
                font=("Segoe UI", 10, "bold" if active else "normal"),
                fg_color="#2e231b" if active else "#1e1f24",
                hover_color="#382a20",
                text_color=ACCENT if active else TXT,
                command=lambda path=p: self._load_image_path(path),
            ).pack(fill="x", padx=3, pady=3)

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
        self.canvas._draw_brush_cursor()

    def _on_sens_change(self, val: float) -> None:
        self.sens_val.configure(text=f"{int(val * 100)}%")

    # ── Open / Paste / Drop ──────────────────────────────────────────
    def open_any_file(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Open Image(s) or PDF",
            filetypes=[
                ("Images & PDF", (*SUPPORTED_IMAGE_EXTS, "*.pdf")),
                ("Supported Images", SUPPORTED_IMAGE_EXTS),
                ("PDF Files", "*.pdf"),
                ("All Files", "*.*"),
            ],
        )
        if not paths:
            return
        self._ingest_paths([Path(p) for p in paths])

    def open_image(self) -> None:
        self.open_any_file()

    def open_pdf(self) -> None:
        path = filedialog.askopenfilename(title="Open PDF", filetypes=[("PDF Files", "*.pdf"), ("All Files", "*.*")])
        if path:
            self._open_pdf_path(Path(path))

    def _ingest_paths(self, paths: List[Path]) -> None:
        first_pdf: Optional[Path] = None
        added_imgs: List[Path] = []
        for p in paths:
            if p.is_dir():
                for ext in SUPPORTED_IMAGE_EXTS:
                    for fp in sorted(p.glob(ext)):
                        if fp not in self.media_items:
                            self.media_items.append(fp)
                        added_imgs.append(fp)
            elif p.is_file():
                if p.suffix.lower() == ".pdf":
                    if first_pdf is None:
                        first_pdf = p
                elif p.suffix.lower() in IMAGE_SUFFIXES:
                    if p not in self.media_items:
                        self.media_items.insert(0, p)
                    added_imgs.append(p)

        if first_pdf is not None:
            self._open_pdf_path(first_pdf)
        elif added_imgs:
            self._load_image_path(added_imgs[0])
            if len(added_imgs) > 1:
                self._set_status(f"ADDED {len(added_imgs)} IMAGES TO MEDIA POOL")

    def paste_from_clipboard(self) -> None:
        try:
            data = ImageGrab.grabclipboard()
        except Exception as exc:
            messagebox.showerror("Clipboard Error", str(exc))
            return
        if isinstance(data, list):
            self._ingest_paths([Path(p) for p in data])
            return
        if isinstance(data, Image.Image):
            rgb = data.convert("RGB")
            bgr = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
            if self.pdf:
                self.pdf.close()
                self.pdf = None
            self.is_pdf = False
            self.file_path = Path("clipboard_image.png")
            self.image_orig = bgr.copy()
            self.image_curr = bgr.copy()
            self.history.clear()
            self.canvas.set_image(self.image_curr, self.image_orig)
            self.canvas.reset_zoom()
            h, w = bgr.shape[:2]
            self.file_pill.configure(text="Clipboard Image", text_color=TXT)
            self.res_label.configure(text=f"{w}×{h}")
            self._on_mask_updated()
            self._switch_inspector_tab("CLEAN")
            self._set_status(f"PASTED FROM CLIPBOARD  •  ({w}×{h})")
        else:
            self._set_status("NO IMAGE FOUND IN CLIPBOARD")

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
        self._set_status(f"LOADED  •  {p.name} ({w}×{h})")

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
        self._switch_inspector_tab("PDF")
        candidates = detect_repeating_text_candidates(p)
        if candidates and not self.pdf_text_entry.get().strip():
            self.pdf_text_entry.insert(0, candidates[0])
            self._set_status(f"LOADED PDF ({self.pdf.page_count}p)  •  FOUND REPEATING: {candidates[0]}")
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
        if self.is_pdf and self.pdf and self.current_page_idx > 0:
            self._jump_to_pdf_page(self.current_page_idx - 1)
        elif not self.is_pdf and self.media_items and self.file_path in self.media_items:
            idx = self.media_items.index(self.file_path)
            if idx > 0:
                self._load_image_path(self.media_items[idx - 1])

    def next_page(self) -> None:
        if self.is_pdf and self.pdf and self.current_page_idx < self.pdf.page_count - 1:
            self._jump_to_pdf_page(self.current_page_idx + 1)
        elif not self.is_pdf and self.media_items and self.file_path in self.media_items:
            idx = self.media_items.index(self.file_path)
            if idx < len(self.media_items) - 1:
                self._load_image_path(self.media_items[idx + 1])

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
            messagebox.showinfo("No Media", "Open, drop, or paste an image or PDF first.")

    def _unique_download_path(self, stem: str, suffix: str) -> Path:
        downloads = Path.home() / "Downloads"
        downloads.mkdir(parents=True, exist_ok=True)
        ext = suffix if suffix else ".png"
        candidate = downloads / f"{stem}_clean{ext}"
        n = 2
        while candidate.exists():
            candidate = downloads / f"{stem}_clean_{n}{ext}"
            n += 1
        return candidate

    def download_current(self, auto: bool = False) -> Optional[Path]:
        strip_m = bool(self.strip_meta_var.get())
        if self.is_pdf and self.pdf:
            stem = self.file_path.stem if self.file_path else "document"
            out = self._unique_download_path(stem, ".pdf")
            try:
                self.pdf.save_to(out, strip_metadata=strip_m)
                prefix = "AUTO-SAVED" if auto else "DOWNLOADED"
                self._set_status(f"{prefix} TO DOWNLOADS  •  {out.name}")
                return out
            except Exception as exc:
                if not auto:
                    messagebox.showerror("Download Error", str(exc))
                return None
        elif self.image_curr is not None:
            stem = self.file_path.stem if self.file_path else "image"
            ext = self.file_path.suffix if (self.file_path and self.file_path.suffix) else ".png"
            out = self._unique_download_path(stem, ext)
            if save_image_unicode(out, self.image_curr, strip_metadata=strip_m):
                prefix = "AUTO-SAVED" if auto else "DOWNLOADED"
                self._set_status(f"{prefix} TO DOWNLOADS  •  {out.name}")
                return out
            if not auto:
                messagebox.showerror("Download Error", "Failed to save file.")
            return None
        if not auto:
            messagebox.showinfo("No Media", "Open, drop, or paste an image or PDF first.")
        return None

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
        exp, con, shp = float(self.exp_slider.get()), float(self.con_slider.get()), float(self.shp_slider.get())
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
                if self.auto_download_var.get():
                    saved = self.download_current(auto=True)
                    if saved:
                        self._set_status(f"{msg}  •  SAVED: {saved.name}")
                    else:
                        self._set_status(msg)
                else:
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

    # ── Metadata Inspector & Compare ─────────────────────────────────
    def show_metadata_popup(self) -> None:
        if self.file_path is None or not self.file_path.exists():
            messagebox.showinfo("No Media", "Open a saved file first to inspect metadata.")
            return
        info = inspect_file_metadata(self.file_path)
        messagebox.showinfo(f"Metadata Inspector — {self.file_path.name}", "\n".join(f"{k}: {v}" for k, v in info.items()))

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

    # ── Drag & Drop (Multi-file + Folders) ───────────────────────────
    def _setup_drag_and_drop(self) -> None:
        try:
            import windnd
            windnd.hook_dropfiles(self, func=self._on_drop_files)
        except Exception:
            pass

    def _on_drop_files(self, files) -> None:
        if not files:
            return
        paths = [
            Path(f.decode("utf-8", errors="ignore") if isinstance(f, (bytes, bytearray)) else str(f))
            for f in files
        ]
        self.after(0, lambda: self._ingest_paths(paths))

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
        preset, sens = self.preset_var.get(), float(self.sens_slider.get())
        engine, match_grain = self.engine_var.get(), bool(self.match_grain_var.get())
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
