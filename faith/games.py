"""The two games, built only from the bundled Quran text.

Every word the player sees comes out of faith/data/quran.json; nothing is written by
hand and nothing is fetched while she plays. A question carries a signed token holding
its answer, so the server can mark her answer without keeping session state, and the
answer is never readable from the page.
"""
import random
import secrets

from django.core import signing

from . import quran

SALT = "fmty-games"
MAX_AGE = 60 * 60 * 6  # a question stays answerable for six hours


def _words(text):
    return text.split()


def _candidates(min_words=4, max_words=14):
    """Ayahs that make a fair question: long enough to hide a word, short enough to read."""
    out = []
    for surah in quran.load()["surahs"]:
        for ayah in surah["ayahs"]:
            words = _words(ayah["t"])
            if min_words <= len(words) <= max_words:
                out.append((surah["number"], ayah["n"], ayah["t"], words))
    return out


def _rng(seed=None):
    if seed is None:
        return random.Random(secrets.randbits(64))
    return random.Random(seed)


def complete_ayah(rng=None):
    """«كمّل الآية»: one word is missing and she picks it from three."""
    rng = rng or _rng()
    pool = _candidates()
    surah_number, ayah_number, text, words = rng.choice(pool)

    # The missing word is never the first or the last one: those are the easiest to guess
    # from the shape of the line, and the point is to know the ayah.
    index = rng.randrange(1, len(words) - 1)
    answer = words[index]

    others = set()
    for _ in range(60):
        candidate = rng.choice(pool)
        for word in candidate[3]:
            if word != answer and len(word) > 2:
                others.add(word)
        if len(others) >= 8:
            break
    options = rng.sample(sorted(others), 2) + [answer]
    rng.shuffle(options)

    display = " ".join(words[:index] + ["﴿…﴾"] + words[index + 1:])
    question = {
        "kind": "complete",
        "prompt": "كمّلي الآية",
        "display": display,
        "options": options,
        "reference": quran.reference(surah_number, ayah_number),
    }
    question["token"] = signing.dumps(
        {"answer": answer, "kind": "complete", "ref": question["reference"]}, salt=SALT
    )
    return question


def order_ayah(rng=None):
    """«رتّبي الآية»: the words are out of order and she puts them back."""
    rng = rng or _rng()
    pool = [item for item in _candidates(4, 10)]
    surah_number, ayah_number, text, words = rng.choice(pool)
    shuffled = words[:]
    for _ in range(20):
        rng.shuffle(shuffled)
        if shuffled != words:
            break
    question = {
        "kind": "order",
        "prompt": "رتّبي الآية",
        "words": shuffled,
        "reference": quran.reference(surah_number, ayah_number),
    }
    question["token"] = signing.dumps(
        {"answer": " ".join(words), "kind": "order", "ref": question["reference"]}, salt=SALT
    )
    return question


def mark(token, given):
    """Check her answer against the signed token. Returns (correct, right answer)."""
    try:
        payload = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:
        raise ValueError("bad_token")

    answer = payload["answer"]
    if payload["kind"] == "order":
        cleaned = " ".join(str(given or "").split())
        return cleaned == " ".join(answer.split()), answer
    return str(given or "").strip() == answer, answer


def daily(seed):
    """The day's challenge: the same two questions for the same person all day."""
    rng = _rng(seed)
    return [complete_ayah(rng), order_ayah(rng)]
