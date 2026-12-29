import os
import tempfile
import time
import cv2
import numpy as np
import pymupdf as fitz

from engine.image_engine import (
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
    pixelate_masked_region,
    remove_watermark,
    rotate_image,
    save_image_unicode,
    upscale_2x,
)
from engine.pdf_engine import PDFDocumentHandler, detect_repeating_text_candidates

results = []


def check(name, fn):
    t0 = time.time()
    detail = fn()
    ms = int((time.time() - t0) * 1000)
    results.append((name, "PASS", f"{ms}ms" + (f" | {detail}" if detail else "")))


with tempfile.TemporaryDirectory() as td:
    rng = np.random.default_rng(42)
    base = np.full((320, 480, 3), (110, 125, 130), dtype=np.uint8)
    noise = rng.integers(-6, 7, size=base.shape, dtype=np.int16)
    img = np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    cv2.putText(img, "SAMPLE", (90, 175), cv2.FONT_HERSHEY_SIMPLEX, 2.4, (245, 245, 245), 6)

    def test_cv_detect():
        m = detect_watermark_mask(img, "Light / White Text", 0.55)
        assert m.max() == 255
        return f"mask={100.0 * np.count_nonzero(m) / m.size:.1f}%"

    check("CV Auto-Detect", test_cv_detect)

    def test_ocr_detect():
        m, cnt = detect_ocr_text_mask(img, keywords="sample")
        assert cnt >= 1 and m.max() == 255
        return f"boxes={cnt}"

    check("Offline OCR Mask", test_ocr_detect)

    ocr_mask, _ = detect_ocr_text_mask(img, keywords="sample")

    def test_opencv_telea():
        out = remove_watermark(img, ocr_mask, engine="Fast (OpenCV Telea)", match_grain=True)
        assert out.shape == img.shape
        return f"diff={np.abs(out.astype(float) - img.astype(float)).mean():.2f}"

    check("OpenCV Telea + Grain", test_opencv_telea)

    def test_opencv_ns():
        out = remove_watermark(img, ocr_mask, engine="Smooth (OpenCV NS)", match_grain=True)
        assert out.shape == img.shape
        return f"diff={np.abs(out.astype(float) - img.astype(float)).mean():.2f}"

    check("OpenCV NS + Grain", test_opencv_ns)

    def test_lama_ai():
        assert has_lama_model(), "LaMa ONNX missing"
        out = remove_watermark(img, ocr_mask, engine="AI Inpaint (LaMa ONNX)", match_grain=True, prefer_gpu=True)
        assert out.shape == img.shape
        return f"diff={np.abs(out.astype(float) - img.astype(float)).mean():.2f} | cuda={is_cuda_available()}"

    check("LaMa ONNX AI Inpaint", test_lama_ai)

    cleaned = remove_watermark(img, ocr_mask, engine="Fast (OpenCV Telea)", match_grain=True)

    def test_edits():
        assert blur_masked_region(img, ocr_mask).shape == img.shape
        assert pixelate_masked_region(img, ocr_mask).shape == img.shape
        assert rotate_image(img, True).shape == (480, 320, 3)
        assert flip_image(img, True).shape == img.shape
        assert upscale_2x(img).shape == (640, 960, 3)
        assert adjust_grade(img, 10, 1.1, 0.4).shape == img.shape
        border = np.full((120, 160, 3), 255, dtype=np.uint8)
        cv2.rectangle(border, (20, 20), (140, 100), (50, 80, 120), -1)
        t = auto_trim_borders(border)
        assert t.shape[0] < 120 and t.shape[1] < 160
        comp = create_before_after_comparison(img, cleaned, 0.5)
        assert comp.shape == img.shape
        return "8/8 tools"

    check("Edit / Privacy / Compare", test_edits)

    def test_formats_and_meta():
        for ext in (".png", ".jpg", ".webp", ".tif", ".bmp", ".pdf"):
            out = os.path.join(td, "clean" + ext)
            assert save_image_unicode(out, cleaned, strip_metadata=True)
            assert os.path.getsize(out) > 100
        m = inspect_file_metadata(os.path.join(td, "clean.png"))
        assert m.get("EXIF Tags") == "0 (Clean)"
        return "6/6 formats clean"

    check("Multi-Format + EXIF Scrub", test_formats_and_meta)

    def test_pdf_pipeline():
        pin = os.path.join(td, "in.pdf")
        pout = os.path.join(td, "out.pdf")
        doc = fitz.open()
        doc.set_metadata({"author": "SecretAuthor", "keywords": "WMKEY"})
        for _ in range(2):
            pg = doc.new_page()
            pg.insert_text((80, 80), "Keep me clean")
            pg.insert_text((120, 240), "CONFIDENTIAL")
            pg.add_freetext_annot(fitz.Rect(20, 20, 120, 50), "STAMP")
        doc.save(pin)
        doc.close()

        cands = detect_repeating_text_candidates(pin)
        assert "CONFIDENTIAL" in cands
        h = PDFDocumentHandler(pin)
        ntxt = h.remove_vector_text(["CONFIDENTIAL"], apply_all=True)
        nann = h.remove_annotations_and_stamps(apply_all=True)
        h.save_to(pout, strip_metadata=True)
        h.close()

        raw = open(pout, "rb").read()
        chk = fitz.open(pout)
        txt = chk[0].get_text()
        meta = chk.metadata
        chk.close()
        assert ntxt == 2 and nann == 2
        assert "CONFIDENTIAL" not in txt and "Keep me clean" in txt
        assert b"SecretAuthor" not in raw and b"WMKEY" not in raw
        assert not meta.get("author") and not meta.get("keywords")
        return f"text={ntxt} annots={nann} meta_clean=True"

    check("PDF Vector + Scrub", test_pdf_pipeline)

for name, status, info in results:
    print(f"[{status}] {name}: {info}")
print(f"TOTAL: {len(results)}/{len(results)} PASSED")
