"""Reading text out of a digital PDF, on this machine, in memory.

No file is written anywhere: the upload is read into memory, the selected pages are
turned into text, and the bytes are dropped. A PDF whose pages are pictures has no
text to read; that is refused with a message that says so rather than summarised as if
it had worked.

Chrome and Word often store Arabic as presentation forms (U+FExx), so the text is
normalised with NFKC back to the normal letters before anything else touches it.
"""
import io
import os
import unicodedata

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .processing import (
    MIN_WORDS,
    PdfNeedsPassword,
    PdfNoText,
    PdfTooLarge,
    PdfTooManyPages,
    PdfUnreadable,
)

MAX_BYTES = 200 * 1024 * 1024
MAX_PAGES_READ = 60
MAX_PAGES_SELECTED = 20


def parse_pages(raw):
    """'3,4,5-6' or [3,4] -> [3,4,5,6]. Anything odd is ignored."""
    if not raw:
        return None
    if isinstance(raw, (list, tuple)):
        parts = [str(p) for p in raw]
    else:
        parts = str(raw).replace("،", ",").split(",")
    pages = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, _, end = part.partition("-")
            if start.strip().isdigit() and end.strip().isdigit():
                low, high = int(start), int(end)
                if low <= high:
                    pages.extend(range(low, high + 1))
            continue
        if part.isdigit():
            pages.append(int(part))
    seen = []
    for page in pages:
        if page not in seen:
            seen.append(page)
    return seen or None


def clean_page_text(text):
    text = unicodedata.normalize("NFKC", text or "")
    return " ".join(text.split())


def _open_source(source):
    """A PDF can arrive as bytes, as a file object, or as a path on disk.

    A big upload lives in a temporary file; opening it in place keeps the whole file
    out of memory.
    """
    if isinstance(source, (bytes, bytearray)):
        return io.BytesIO(source), len(source), None
    if isinstance(source, str):
        handle = open(source, 'rb')
        return handle, os.path.getsize(source), handle
    if hasattr(source, 'read'):
        current = source.tell() if hasattr(source, 'tell') else 0
        source.seek(0, os.SEEK_END)
        size = source.tell()
        source.seek(current)
        return source, size, None
    raise PdfUnreadable()


def extract_pdf_text(data, pages=None):
    """Return (text, page numbers used). Raises the Pdf* errors from processing."""
    stream, size, closer = _open_source(data)
    try:
        return _extract(stream, size, pages)
    finally:
        if closer is not None:
            closer.close()


def _extract(stream, size, pages=None):
    if not size:
        raise PdfUnreadable()
    if size > MAX_BYTES:
        raise PdfTooLarge()

    try:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise PdfNeedsPassword()
        total = len(reader.pages)
    except PdfNeedsPassword:
        raise
    except (PdfReadError, ValueError, OSError):
        raise PdfUnreadable()

    if total == 0:
        raise PdfUnreadable()

    if pages:
        if len(pages) > MAX_PAGES_SELECTED:
            raise PdfTooManyPages()
        chosen = [page for page in pages if 1 <= page <= total]
        if not chosen:
            raise PdfUnreadable()
    else:
        # The person uploaded the whole file and was told nothing about a limit, so a
        # long document is read up to a bounded number of pages instead of refused.
        chosen = list(range(1, min(total, MAX_PAGES_READ) + 1))

    chunks = []
    for number in chosen:
        try:
            chunks.append(clean_page_text(reader.pages[number - 1].extract_text()))
        except (PdfReadError, ValueError, KeyError):
            continue

    text = "\n".join(chunk for chunk in chunks if chunk)
    if len(text.split()) < MIN_WORDS:
        raise PdfNoText()
    return text, chosen
