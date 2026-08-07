"""
app/services/ocr_service.py — Phase 12
──────────────────────────────────────
Fully local Optical Character Recognition (OCR) fallback.
Uses easyocr and PyMuPDF's image rendering.
"""

from __future__ import annotations

import logging
import threading

import fitz  # PyMuPDF
import numpy as np

logger = logging.getLogger(__name__)

# Lazy loading of EasyOCR reader to avoid slow startup and memory waste if OCR is not used.
_reader = None
_reader_lock = threading.Lock()

def get_reader():
    global _reader
    with _reader_lock:
        if _reader is None:
            try:
                import easyocr
                logger.info("Initializing EasyOCR reader (this may take a moment on first run)...")
                # Disable verbose output and force CPU if no GPU
                _reader = easyocr.Reader(['en', 'hi'], gpu=False, verbose=False)
                logger.info("EasyOCR reader initialized.")
            except ImportError:
                logger.warning("easyocr is not installed. OCR fallback disabled.")
                _reader = False
    return _reader


def extract_page_ocr(page: fitz.Page) -> str:
    """
    Render a PyMuPDF page to an image and run OCR on it.
    
    Parameters
    ----------
    page : fitz.Page
        The PyMuPDF page object to process.
        
    Returns
    -------
    str : Extracted text, or empty string if OCR fails/is unavailable.
    """
    reader = get_reader()
    if not reader:
        return ""
        
    try:
        # Render at 150 DPI - good enough for EasyOCR, much faster than 300
        pix = page.get_pixmap(dpi=150)
        
        # EasyOCR works well with numpy arrays (H, W, C) in RGB or grayscale
        img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, pix.n))
        if pix.n == 4:
            # Convert RGBA to RGB by slicing
            img_array = img_array[:, :, :3]
            
        # Run OCR (detail=0 returns a list of strings)
        text_lines = reader.readtext(img_array, detail=0, paragraph=True)
        return "\n\n".join(text_lines)
        
    except Exception as e:
        logger.error(f"OCR failed for page {page.number}: {e}")
        return ""
