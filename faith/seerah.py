"""حكايات من السيرة: the ordered list, read from the verified file.

The stories are read from faith/data/seerah.json: 20 entries in chronological order, each
with a short Arabic title, two or three lines of simplified text, the year or age, and the
source line naming ابن هشام with the volume and printed page. The text is shown exactly as
the file gives it; nothing here rewrites a word of it.

faith/data/SEERAH-PROVENANCE.md is the dataset task's own note on how each entry was read
out of the printed book. It belongs in the repo, not on the page.
"""
import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "seerah.json"

DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def arabic_number(value):
    return str(value).translate(DIGITS)


@lru_cache(maxsize=1)
def load():
    with DATA.open(encoding="utf-8") as handle:
        return json.load(handle)


def stories():
    """The entries in the order the file keeps them."""
    rows = []
    for event in load().get("events") or []:
        title = (event.get("title_ar") or "").strip()
        text = (event.get("text_ar") or "").strip()
        source = event.get("source") or {}
        work = (source.get("work") or "").strip()
        if not (title and text and work):
            # An entry without its book is not shown: the source line is the point.
            continue
        rows.append(
            {
                "order": event.get("order") or 0,
                "title": title,
                "text": text,
                "when": (event.get("when_ar") or "").strip(),
                "source": work,
                "chapter": (source.get("chapter_ar") or "").strip(),
                "volume": source.get("volume"),
                "page": source.get("page"),
                "volume_ar": arabic_number(source.get("volume") or ""),
                "page_ar": arabic_number(source.get("page") or ""),
                "url": (source.get("url") or "").strip(),
            }
        )
    rows.sort(key=lambda row: row["order"])
    return rows


def meta():
    return load().get("meta") or {}
