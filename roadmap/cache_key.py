"""One key per track per language, so the same track typed three ways costs one call.

Lowercase, Arabic folded (alef, ta-marbuta, ya), diacritics and tatweel dropped,
punctuation removed, spaces collapsed, then known synonyms mapped to one slug.
"""
import re

from .matching import normalize

_PUNCT = re.compile(r"[^\w\u0600-\u06FF\- ]+", re.UNICODE)
_SPACES = re.compile(r"[\s\-_]+")

SYNONYMS = {
    "front end": "front-end",
    "front-end": "front-end",
    "frontend": "front-end",
    "الفرونت اند": "front-end",
    "فرونت اند": "front-end",
    "فرونت إند": "front-end",
    "واجهات اماميه": "front-end",
    "تطوير الويب": "front-end",
    "web development": "front-end",
    "web dev": "front-end",
    "back end": "back-end",
    "back-end": "back-end",
    "backend": "back-end",
    "الباك اند": "back-end",
}


def language_of(track):
    """Latin letters mean the student typed it in English."""
    return "en" if re.search(r"[A-Za-z]", str(track or "")) else "ar"


def slug(track):
    text = _PUNCT.sub(" ", normalize(track)).strip()
    text = _SPACES.sub(" ", text).strip()
    if text in SYNONYMS:
        return SYNONYMS[text]
    return text.replace(" ", "-")


def cache_key(track):
    return f"{slug(track)}|{language_of(track)}"
