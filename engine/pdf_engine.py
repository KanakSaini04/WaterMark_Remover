"""
100% Offline PDF Watermark Removal Engine (PyMuPDF).

Supports two clean workflows:
1. Lossless Vector Mode:
   - Removes PDF Watermark / Stamp annotations
   - Removes matching watermark text strings (case-insensitive) via redaction
   - Keeps remaining text crisp, vector, and searchable
2. Visual / Raster Mode:
   - Renders pages at high DPI to BGR numpy arrays
   - Works with manual brush/box masks or auto-detect from image_engine
   - Rebuilds a clean PDF file
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import pymupdf as fitz


class PDFDocumentHandler:
    """Manages loading, rendering, cleaning, and saving PDFs offline."""

    def __init__(self, file_path: str | os.PathLike) -> None:
        self.file_path = Path(file_path)
        self.doc = fitz.open(str(self.file_path))
        self.page_count = len(self.doc)
        # Edited raster pages cached as {page_index: bgr_ndarray}
        self.edited_pages: Dict[int, np.ndarray] = {}

    def close(self) -> None:
        if self.doc is not None and not self.doc.is_closed:
            self.doc.close()

    def render_page(self, page_index: int, dpi: int = 180) -> np.ndarray:
        """Render a PDF page to BGR numpy array (returns cached edit if present)."""
        if page_index in self.edited_pages:
            return self.edited_pages[page_index].copy()

        page = self.doc.load_page(page_index)
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            return cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
        return cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    def set_edited_page(self, page_index: int, image_bgr: np.ndarray) -> None:
        self.edited_pages[page_index] = image_bgr.copy()

    def reset_page(self, page_index: int) -> None:
        self.edited_pages.pop(page_index, None)

    def reset_all_edits(self) -> None:
        self.edited_pages.clear()

    def remove_annotations_and_stamps(self, apply_all: bool = True, page_index: int = 0) -> int:
        """
        Remove Watermark, Stamp, FreeText watermark annotations losslessly.
        Returns total removed count.
        """
        removed = 0
        indices = range(self.page_count) if apply_all else [page_index]
        for idx in indices:
            page = self.doc.load_page(idx)
            annots = list(page.annots() or [])
            for annot in annots:
                atype = annot.type[1].lower() if annot.type else ""
                if atype in ("stamp", "watermark", "freetext", "ink"):
                    page.delete_annot(annot)
                    removed += 1
            if idx in self.edited_pages and removed > 0:
                self.edited_pages.pop(idx, None)
        return removed

    def remove_vector_text(
        self,
        keywords: List[str],
        apply_all: bool = True,
        page_index: int = 0,
    ) -> int:
        """
        Losslessly redact specific watermark text strings (e.g. 'CONFIDENTIAL', 'DRAFT').
        Returns number of matched text instances removed.
        """
        cleaned = [k.strip() for k in keywords if k.strip()]
        if not cleaned:
            return 0

        removed = 0
        indices = range(self.page_count) if apply_all else [page_index]

        for idx in indices:
            page = self.doc.load_page(idx)
            found_any = False
            for word in cleaned:
                rects = page.search_for(word, flags=fitz.TEXT_PRESERVE_WHITESPACE)
                for r in rects:
                    # Use transparent/no-fill redaction when possible, white fallback
                    page.add_redact_annot(r, fill=(1, 1, 1))
                    removed += 1
                    found_any = True
            if found_any:
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
                self.edited_pages.pop(idx, None)

        return removed

    def save_to(self, output_path: str | os.PathLike, dpi: int = 180) -> None:
        """
        Save cleaned PDF.
        - If no raster edits exist, saves losslessly (keeps vector text!).
        - For pages with raster edits, replaces those pages cleanly with the cleaned image.
        """
        out_path = str(output_path)

        if not self.edited_pages:
            self.doc.save(out_path, garbage=4, deflate=True)
            return

        new_doc = fitz.open()
        for idx in range(self.page_count):
            src_page = self.doc.load_page(idx)
            rect = src_page.rect
            if idx in self.edited_pages:
                bgr = self.edited_pages[idx]
                ok, buf = cv2.imencode(".png", bgr)
                if not ok:
                    raise RuntimeError(f"Failed to encode cleaned page {idx + 1}")
                new_page = new_doc.new_page(width=rect.width, height=rect.height)
                new_page.insert_image(rect, stream=buf.tobytes())
            else:
                new_doc.insert_pdf(self.doc, from_page=idx, to_page=idx)

        new_doc.save(out_path, garbage=4, deflate=True)
        new_doc.close()


def detect_repeating_text_candidates(doc_path: str | os.PathLike, max_pages: int = 8) -> List[str]:
    """
    Scan first few pages for short text lines that repeat across most pages
    (common header/footer/diagonal PDF watermarks).
    """
    doc = fitz.open(str(doc_path))
    n = min(len(doc), max_pages)
    if n < 2:
        doc.close()
        return []

    page_lines: List[set] = []
    for i in range(n):
        text = doc.load_page(i).get_text("text")
        lines = {ln.strip() for ln in text.splitlines() if 3 <= len(ln.strip()) <= 60}
        page_lines.append(lines)
    doc.close()

    common = set.intersection(*page_lines) if page_lines else set()
    return sorted(common)[:10]
