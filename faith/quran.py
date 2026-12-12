"""The Quran text, bundled in the app.

Nothing here calls the internet. The text is one JSON file that ships with the code
(faith/data/quran.json) and was downloaded once from a named source; the file records
that source in its own header, and faith/data/SOURCES.md says where it came from.

No religious text in this project is typed by hand. It is read from that file.
"""
import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "quran.json"


@lru_cache(maxsize=1)
def load():
    with DATA.open(encoding="utf-8") as handle:
        return json.load(handle)


def source():
    return load()["source"]


def surah_list():
    return [
        {
            "number": surah["number"],
            "name": surah["name"],
            "english": surah["english"],
            "type": surah["type"],
            "ayahs": len(surah["ayahs"]),
        }
        for surah in load()["surahs"]
    ]


def surah(number):
    for surah in load()["surahs"]:
        if surah["number"] == int(number):
            return surah
    return None


def basmala(number):
    found = surah(number)
    return found.get("basmala", "") if found else ""


def ayahs(number):
    found = surah(number)
    return found["ayahs"] if found else []


def ayah(surah_number, ayah_number):
    for item in ayahs(surah_number):
        if item["n"] == int(ayah_number):
            return item["t"]
    return None


def reference(surah_number, ayah_number):
    """How she would say it: the surah's name and the ayah number."""
    found = surah(surah_number)
    name = found["name"] if found else ""
    return f"{name} · {ayah_number}"
