"""Reading text out of a photo or a scanned page, offline, on this machine.

tesseract does the reading with language data kept in the project's own `tessdata/`
folder (no system install, no outside service). A scanned PDF is turned into images
with poppler's `pdftoppm`, read page by page, and both the images and the temporary
files are removed before the request ends.

Nothing is kept: the upload is processed in memory, the rendered pages live in a
temporary directory that is deleted in a `finally`, and only the text survives.

The text a photo gives back is not perfect. That is why the result is shown to the
person as a summary of what we read, and the interface says the reading can contain
mistakes.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings

from .processing import (
    MIN_WORDS,
    OcrUnavailable,
    PdfNoText,
    PdfTooManyPages,
    PdfUnreadable,
)

MAX_IMAGES = 5
MAX_OCR_PAGES = 5
OCR_TIMEOUT = 60
MAX_IMAGE_BYTES = 12 * 1024 * 1024
LANGUAGES = ("ara", "eng")


def tessdata_dir():
    return Path(getattr(settings, "FMTY_TESSDATA_DIR", settings.BASE_DIR / "tessdata"))


def missing_languages():
    directory = tessdata_dir()
    return [lang for lang in LANGUAGES if not (directory / f"{lang}.traineddata").is_file()]


def available():
    return not missing_languages() and shutil.which("tesseract") is not None


def _run(args, **kwargs):
    return subprocess.run(
        args, capture_output=True, timeout=OCR_TIMEOUT, check=False, **kwargs
    )


def ocr_image_bytes(data):
    """Read one image. Returns the text, or raises OcrUnavailable."""
    if shutil.which("tesseract") is None:
        raise OcrUnavailable("tesseract")
    missing = missing_languages()
    if missing:
        raise OcrUnavailable("language-data")
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise OcrUnavailable("image-size")

    env = dict(os.environ)
    env["TESSDATA_PREFIX"] = str(tessdata_dir())
    result = _run(
        ["tesseract", "-", "stdout", "-l", "ara+eng", "--psm", "3"],
        input=data,
        env=env,
    )
    if result.returncode != 0:
        raise OcrUnavailable("tesseract-failed")
    return " ".join(result.stdout.decode("utf-8", "ignore").split())


def ocr_pdf_pages(data, pages=None):
    """Render the chosen pages of a scanned PDF and read them. Nothing is kept."""
    if shutil.which("pdftoppm") is None:
        raise OcrUnavailable("poppler")
    if missing_languages():
        raise OcrUnavailable("language-data")

    workdir = tempfile.mkdtemp(prefix="fmty-ocr-")
    try:
        source = Path(workdir) / "in.pdf"
        source.write_bytes(data)

        wanted = pages[:MAX_OCR_PAGES] if pages else list(range(1, MAX_OCR_PAGES + 1))
        if pages and len(pages) > MAX_OCR_PAGES:
            raise PdfTooManyPages()

        chunks = []
        for number in wanted:
            prefix = Path(workdir) / f"page-{number}"
            result = _run(
                [
                    "pdftoppm", "-f", str(number), "-l", str(number),
                    "-r", "200", "-png", "-singlefile", str(source), str(prefix),
                ]
            )
            image = prefix.with_suffix(".png")
            if result.returncode != 0 or not image.is_file():
                continue
            try:
                chunks.append(ocr_image_bytes(image.read_bytes()))
            except OcrUnavailable:
                raise
            finally:
                image.unlink(missing_ok=True)

        text = " ".join(chunk for chunk in chunks if chunk)
        if len(text.split()) < MIN_WORDS:
            raise PdfNoText()
        return text, wanted
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def ocr_uploads(files):
    """Read a handful of photos and join what they say."""
    texts = []
    for upload in files[:MAX_IMAGES]:
        texts.append(ocr_image_bytes(upload.read()))
    text = " ".join(chunk for chunk in texts if chunk)
    if len(text.split()) < MIN_WORDS:
        raise PdfNoText()
    return text
