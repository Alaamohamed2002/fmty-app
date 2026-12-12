"""الأذكار والأحاديث, read from the bundled files.

Both files came with their own provenance (faith/data/PROVENANCE.md): the adhkar are the
printed text of حصن المسلم as digitised on shamela.ws, and the hadith were read one by one
from their own sunnah.com pages. Nothing here is typed by hand.

The repeat count shown beside a dhikr is never invented: it is read out of the words of
that same dhikr, and only when those words say it.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

# The forms the printed text uses for a number of repetitions. Matching is done on the
# text with its diacritics removed, because the printed edition orders the marks its own
# way ("مَرَّاتٍ" carries the shadda after the fatha) and a literal match would miss it.
REPEAT_WORDS = [
    # Checked against every dhikr in the file: each of these appears as the book's own
    # instruction for how many times to say it. The order matters, because "ثلاثاً
    # وثلاثين" is thirty-three and not three.
    (re.compile(r"ثلاثا وثلاثين"), 33),
    (re.compile(r"اربعا وثلاثين"), 34),
    (re.compile(r"مائه مره|مائه مرات|مائه مرار"), 100),
    (re.compile(r"عشر مرات|عشر مرار"), 10),
    (re.compile(r"سبع مرات|سبع مرار"), 7),
    (re.compile(r"اربع مرات|اربع مرار"), 4),
    (re.compile(r"ثلاثا|ثلاث مرات|ثلاث مرار"), 3),
    (re.compile(r"مرتين"), 2),
]

# Where the book gives a choice or two different counts in one dhikr, no single number is
# shown: "عشر مرات، أو مرة واحدة" and the tasbih/tahmid/takbir wording are both like that.
AMBIGUOUS = [
    (re.compile(r"عشر مرات"), re.compile(r"مره واحده")),
    (re.compile(r"ثلاثا وثلاثين"), re.compile(r"اربعا وثلاثين")),
]

MARKS = re.compile("[\u064B-\u0652\u0670\u06D6-\u06ED\u0640]")


DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def arabic_number(value):
    return str(value).translate(DIGITS)


def plain(text):
    """The text without its diacritics, with the alef forms unified, for matching only."""
    value = MARKS.sub("", text or "")
    value = value.replace("\u0623", "\u0627").replace("\u0625", "\u0627").replace("\u0622", "\u0627")
    value = value.replace("\u0649", "\u064A").replace("\u0629", "\u0647")
    return value


def _load(name):
    with (DATA / name).open(encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def adhkar():
    return _load("adhkar.json")


@lru_cache(maxsize=1)
def hadith():
    return _load("hadith.json")


def repeats(text):
    """How many times the text itself says to say it, or None when it does not say."""
    value = plain(text)
    for first, second in AMBIGUOUS:
        if first.search(value) and second.search(value):
            return None
    for pattern, count in REPEAT_WORDS:
        if pattern.search(value):
            return count
    return None


def chapters():
    """The adhkar as the book groups them, with what each item needs to be shown."""
    out = []
    for chapter in adhkar()["chapters"]:
        items = []
        for item in chapter["items"]:
            items.append(
                {
                    "number": item["number_in_book"],
                    "text": item["text"],
                    "footnotes": item.get("footnotes") or [],
                    "pages": item.get("pages") or [],
                    "url": item.get("url") or "",
                    "repeats": repeats(item["text"]),
                    "repeats_ar": arabic_number(repeats(item["text"])) if repeats(item["text"]) else "",
                }
            )
        out.append(
            {
                "number": chapter["number"],
                "title": chapter.get("title_plain") or chapter.get("title_ar"),
                "items": items,
                "count_ar": arabic_number(len(items)),
            }
        )
    return out


def hadith_list():
    rows = []
    for item in hadith()["hadiths"]:
        rows.append(
            {
                "collection": item["collection"],
                "reference": item["reference"],
                "text": item["text"],
                "url": item.get("url") or "",
            }
        )
    return rows


def adhkar_source():
    return adhkar()["meta"]


def hadith_source():
    return hadith()["meta"]
