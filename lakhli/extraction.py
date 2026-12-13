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
import re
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

    chunks = drop_repeated_lines(chunks)
    text = "\n".join(chunk for chunk in chunks if chunk)
    if len(text.split()) < MIN_WORDS:
        raise PdfNoText()
    return text, chosen


HEADER_MAX_WORDS = 12

# "١ صفحة—" / "صفحة 2 —" at the top of every page: a page number, not content.
_PAGE_MARK = re.compile(r"^\s*(?:[\u0660-\u0669\d]+\s*صفحة|صفحة\s*[\u0660-\u0669\d]+)\s*[—\-–:]\s*")


def drop_repeated_lines(chunks):
    """Drop a line that shows up on most pages: a page header or a running title.

    A lesson PDF repeats "صفحة ٣ — درس البناء الضوئي" at the top of every page. Left in,
    those lines become sentences and end up in the summary as if they were content.
    """
    if len(chunks) < 2:
        return chunks
    seen = {}
    for chunk in chunks:
        for line in set(chunk.splitlines()):
            line = line.strip()
            if line and len(line.split()) <= HEADER_MAX_WORDS:
                seen[line] = seen.get(line, 0) + 1
    repeated = {line for line, count in seen.items() if count >= 2}
    cleaned = []
    for chunk in chunks:
        kept = [line for line in chunk.splitlines() if line.strip() not in repeated]
        text = "\n".join(kept).strip()
        # the page number is stripped whether or not a running title repeats
        text = _PAGE_MARK.sub("", text)
        cleaned.append(text)
    return _drop_running_title(cleaned)


TITLE_MAX_WORDS = 6


def _drop_running_title(chunks):
    """A title repeated at the top of every page is not part of the lesson text."""
    if len(chunks) < 2:
        return chunks
    openings = [chunk.split()[:TITLE_MAX_WORDS] for chunk in chunks if chunk]
    if len(openings) < 2:
        return chunks
    prefix = []
    for words in zip(*openings):
        if len(set(words)) == 1:
            prefix.append(words[0])
        else:
            break
    if len(prefix) < 2:
        return chunks
    joined = " ".join(prefix)
    out = []
    for chunk in chunks:
        if chunk.startswith(joined):
            chunk = chunk[len(joined):].lstrip()
        out.append(chunk)
    return out
