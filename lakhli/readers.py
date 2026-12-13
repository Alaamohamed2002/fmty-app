"""Reading a finished upload as text, for any tool that needs it.

لخصلي writes the slices to a temporary file; this module turns that file into text so
the other tools (اشرحلي, عمل امتحان) can read a PDF or a photo without going through
لخصلي first. Nothing here keeps the file: the caller discards it.
"""
import os

from . import extraction, ocr, processing

PDF_EXTENSIONS = (".pdf",)
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif", ".gif", ".bmp")


def looks_like_pdf(name, content_type=""):
    name = (name or "").lower()
    return name.endswith(PDF_EXTENSIONS) or "pdf" in (content_type or "").lower()


def looks_like_image(name, content_type=""):
    name = (name or "").lower()
    return name.endswith(IMAGE_EXTENSIONS) or (content_type or "").lower().startswith("image/")


def text_from_pending(pending):
    """Return (text, source_kind) for a finished upload. Raises ProcessingError."""
    name = pending.filename or ""
    content_type = pending.content_type or ""

    if looks_like_pdf(name, content_type):
        try:
            text, _used = extraction.extract_pdf_text(pending.path, None)
        except processing.PdfNoText:
            # the pages are pictures: read them with OCR instead of giving up
            text, _used = ocr.ocr_pdf_pages(pending.path, None)
        return text, "pdf"

    if looks_like_image(name, content_type):
        with open(pending.path, "rb") as handle:
            data = handle.read()
        return ocr.ocr_image_bytes(data), "images"

    raise processing.UnsupportedFile()


def text_from_files(files):
    """Images posted in one form, read together."""
    return ocr.ocr_uploads(files), "images"


def size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0
