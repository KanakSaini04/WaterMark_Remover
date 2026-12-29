"""
100% Offline PDF Watermark Removal & Deep Sanitization Engine (PyMuPDF).

Features:
- Lossless Vector Mode:
  * Removes Watermark / Stamp / FreeText / Ink annotations
  * Removes matching watermark text glyphs cleanly (fill=False so background stays intact)
- Visual / Raster Mode:
  * Renders pages to BGR numpy arrays for manual/auto-detect inpainting
- Deep Sanitization on Save:
  * Rebuilds/purges deleted objects with garbage=4, clean=True, deflate=True, linear=False
  * Strips old XMP, Producer, Creator, Keywords, History, Embedded metadata when enabled
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List

import cv2
import numpy as np
import pymupdf as fitz


class PDFDocumentHandler:
    """Manages loading, rendering, cleaning, sanitizing, and saving PDFs offline."""

    def __init__(self, file_path: str | os.PathLike) -> None:
        self.file_path = Path(file_path)
        self.doc = fitz.open(str(self.file_path))
        self.page_count = len(self.doc)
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
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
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
        """Remove Watermark, Stamp, FreeText, Ink annotations losslessly."""
        removed = 0
        indices = range(self.page_count) if apply_all else [page_index]
        for idx in indices:
            page = self.doc.load_page(idx)
            removed_on_page = 0
            for annot in list(page.annots() or []):
                atype = annot.type[1].lower() if annot.type else ""
                if atype in ("stamp", "watermark", "freetext", "ink"):
                    page.delete_annot(annot)
                    removed_on_page += 1
                    removed += 1
            if idx in self.edited_pages and removed_on_page > 0:
                self.edited_pages.pop(idx, None)
        return removed

    def remove_vector_text(
        self,
        keywords: List[str],
        apply_all: bool = True,
        page_index: int = 0,
    ) -> int:
        """
        True lossless removal of matching watermark text glyphs from the content stream.
        Uses fill=False so no visible white box is left behind over backgrounds.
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
                    page.add_redact_annot(r, fill=False)
                    removed += 1
                    found_any = True
            if found_any:
                page.apply_redactions(
                    images=fitz.PDF_REDACT_IMAGE_NONE,
                    graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                )
                self.edited_pages.pop(idx, None)

        return removed

    def _scrub_doc(self, doc: fitz.Document) -> None:
        """Strip all document metadata, XMP XML, and leftover revision info."""
        doc.set_metadata({})
        try:
            doc.del_xml_metadata()
        except Exception:
            pass
        try:
            doc.scrub(
                attached_files=False,
                clean_pages=True,
                embedded_files=False,
                hidden_text=True,
                javascript=True,
                metadata=True,
                redactions=True,
                remove_links=False,
                reset_fields=False,
                reset_responses=False,
                thumbnails=True,
                xml_metadata=True,
            )
        except Exception:
            pass

    def save_to(self, output_path: str | os.PathLike, strip_metadata: bool = True) -> None:
        """
        Save a brand-new, freshly built PDF with deleted objects physically purged
        (no incremental revision history, no leftover XMP/metadata when strip_metadata=True).
        """
        out_path = str(output_path)

        if not self.edited_pages:
            # Copy into a fresh document so zero incremental history survives
            fresh = fitz.open()
            fresh.insert_pdf(self.doc)
            if strip_metadata:
                self._scrub_doc(fresh)
            fresh.save(out_path, garbage=4, deflate=True, clean=True, linear=False)
            fresh.close()
            return

        new_doc = fitz.open()
        for idx in range(self.page_count):
            src_page = self.doc.load_page(idx)
            rect = src_page.rect
            if idx in self.edited_pages:
                ok, buf = cv2.imencode(".png", self.edited_pages[idx], [cv2.IMWRITE_PNG_COMPRESSION, 6])
                if not ok:
                    raise RuntimeError(f"Failed to encode cleaned page {idx + 1}")
                new_page = new_doc.new_page(width=rect.width, height=rect.height)
                new_page.insert_image(rect, stream=buf.tobytes())
            else:
                new_doc.insert_pdf(self.doc, from_page=idx, to_page=idx)

        if strip_metadata:
            self._scrub_doc(new_doc)
        new_doc.save(out_path, garbage=4, deflate=True, clean=True, linear=False)
        new_doc.close()


def detect_repeating_text_candidates(doc_path: str | os.PathLike, max_pages: int = 8) -> List[str]:
    """Scan first few pages for short text lines repeating across pages."""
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
