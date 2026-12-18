"""The roadmaps, and matching what the student typed to one of them.

The content lives in ``data/tracks.json``: adding a track is a data change, never a
code change. Every link in that file was opened and checked on 12 Dec 2026 and every
resource is free; the page shows them exactly as they are, with no invented source.

Matching is deliberately plain and readable: the typed text and the track's keywords
are both normalised the same way (Arabic alef and ta-marbuta folded, harakat and
tatweel dropped, English lower-cased), then the track with the most keyword hits wins.
A phrase that appears whole counts for more than a word that appears inside another.
"""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "tracks.json"

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_SPACES = re.compile(r"\s+")


def normalize(text):
    """Fold the differences that should not decide whether a match happens."""
    text = unicodedata.normalize("NFKC", str(text or "")).strip().lower()
    text = _DIACRITICS.sub("", text)
    text = (
        text.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    text = text.replace("ـ", "")
    return _SPACES.sub(" ", text).strip()


@lru_cache(maxsize=1)
def load_tracks():
    with open(DATA_FILE, encoding="utf-8") as handle:
        return json.load(handle)


def tracks():
    return load_tracks().get("tracks", [])


def track_for(track_id):
    for track in tracks():
        if track["id"] == track_id:
            return track
    return None


def steps_of(track):
    return sorted(track.get("steps", []), key=lambda step: step.get("order", 0))


def score(track, query):
    """How well this track answers what was typed. 0 means it does not."""
    text = normalize(query)
    if not text:
        return 0
    score_value = 0
    for keyword in track.get("keywords", []):
        key = normalize(keyword)
        if not key:
            continue
        if key == text:
            score_value += 6  # typed exactly the track's own name
        elif key in text:
            score_value += 3 if " " in key else 2  # a phrase beats a single word
    for name in (track.get("name_ar"), track.get("name_en")):
        key = normalize(name)
        if key and key in text:
            score_value += 4
    return score_value


def match(query):
    """The best track for what was typed, or None when nothing fits."""
    scored = [(score(track, query), track) for track in tracks()]
    scored = [pair for pair in scored if pair[0] > 0]
    if not scored:
        return None
    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return scored[0][1]


def track_names():
    """What exists, for the plain answer when nothing matches.

    One entry per subject, shown by its name only. The keywords still decide matching,
    but they are aliases of the same subject, not subjects of their own: offering them
    made the same path look like three different ones ("فرونت اند، فرونت إند، واجهات
    أمامية"). A track whose name repeats an earlier one is skipped for the same reason.
    """
    seen_ids = set()
    seen_names = set()
    names = []
    for track in tracks():
        name_ar = track.get("name_ar", "")
        name_en = track.get("name_en", "")
        key = normalize(name_ar or name_en or track["id"])
        if track["id"] in seen_ids or (key and key in seen_names):
            continue
        seen_ids.add(track["id"])
        if key:
            seen_names.add(key)
        names.append({"id": track["id"], "name_ar": name_ar, "name_en": name_en})
    return names


def resource_count(track):
    return sum(len(step.get("resources", [])) for step in steps_of(track))
