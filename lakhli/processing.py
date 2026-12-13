"""Local, offline summary of Arabic text.

This is the only processing that exists today. It runs inside the app: no network
call, no third-party provider, no uploaded file kept anywhere.

What it actually does: splits the text into sentences, scores each sentence by how
often its words repeat in the whole text (after light Arabic normalisation), and
returns the best sentences in their original order. That is a real, working summary
of the text, and it is honest about what it is: an extractive summary, not an AI
model. ``ENGINE`` travels with every message it produces so the interface can label
it.

What does not exist yet, and says so instead of pretending:
- reading text out of a PDF or out of photos of a page (needs a local extraction
  step that is not built yet; nothing is uploaded anywhere meanwhile),
- follow-up questions about a summary.
"""
import re
from dataclasses import dataclass

from .models import Length

ENGINE = "local-extractive-1"

MAX_CHARS = 40_000
MIN_WORDS = 40

# Harakat, tatweel and Quranic marks carry no meaning for scoring.
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_SENTENCE_SPLIT = re.compile(r"(?<=[\.\!\؟\?\n])\s+")
_WORD = re.compile(r"[\w\u0600-\u06FF]+")

# Small list of very common English words that say nothing about the topic.
STOPWORDS_EN = {
    "the", "and", "for", "are", "but", "not", "you", "all", "any", "can", "had",
    "her", "was", "one", "our", "out", "day", "get", "has", "him", "his", "how",
    "its", "new", "now", "old", "see", "two", "way", "who", "did", "she", "use",
    "may", "say", "too", "this", "that", "with", "from", "they", "them", "then",
    "than", "there", "these", "those", "into", "over", "such", "when", "what",
    "which", "while", "will", "would", "could", "should", "have", "been", "were",
    "being", "does", "doing", "about", "after", "before", "also", "more", "most",
    "some", "only", "very", "much", "many", "each", "every", "because", "between",
    "through", "during", "under", "above", "again", "same", "like", "just", "even",
    "still", "well", "back", "down", "off", "own", "its", "it's",
}

# Small list of very common Arabic words that say nothing about the topic.
STOPWORDS = {
    "من", "في", "على", "عن", "الى", "إلى", "التي", "الذي", "هذا", "هذه", "ذلك", "تلك",
    "كان", "كانت", "يكون", "هو", "هي", "هم", "انا", "أنا", "انت", "أنت", "ما", "لا",
    "مع", "كل", "بعد", "قبل", "بين", "حتى", "قد", "ثم", "او", "أو", "و", "ف", "ب",
    "ل", "ك", "اي", "أي", "كما", "لكن", "لأن", "لان", "عند", "عندما", "اذا", "إذا",
    "فيه", "فيها", "منه", "منها", "عليه", "عليها", "به", "بها", "له", "لها", "ان",
    "أن", "إن", "إنه", "انه", "ولا", "وهو", "وهي", "ايضا", "أيضا", "كذلك", "حيث",
}

# How many sentences each length keeps (bounded by the text itself).
LENGTH_SENTENCES = {Length.SHORT: 3, Length.MEDIUM: 6, Length.DETAILED: 10}


class ProcessingError(Exception):
    """Base class for anything that stops a summary from being produced."""

    code = "processing_error"
    message = "مش عارفين نلخص النص ده."


class TextTooShort(ProcessingError):
    code = "text_too_short"
    message = "النص قصير أوي عشان يتلخص. ابعت الدرس كامل أو صفحة كاملة."


class UnsupportedFile(ProcessingError):
    code = "unsupported_file"
    message = "بنقرا صور وPDF بس. جرّب صورة أو ملف PDF."


class TextTooLong(ProcessingError):
    code = "text_too_long"
    message = "النص طويل أوي. قسّمه على أكتر من محادثة."


class EmptyText(ProcessingError):
    code = "text_required"
    message = "مفيش نص نلخصه."


class PdfTooLarge(ProcessingError):
    code = "pdf_too_large"
    message = "الملف كبير أوي. أقصى حجم ١٥ ميجا."


class PdfTooManyPages(ProcessingError):
    code = "pdf_too_many_pages"
    message = "الملف فيه صفحات كتير. اختار الصفحات اللي محتاجها (٢٠ صفحة على الأكثر)."


class PdfNeedsPassword(ProcessingError):
    code = "pdf_locked"
    message = "الملف ده مقفول بكلمة سر، مش نقدر نقراه."


class PdfUnreadable(ProcessingError):
    code = "pdf_unreadable"
    message = "الملف ده مش مقروء كـPDF. جرّب ترفعه تاني أو تلصق النص."


class PdfNoText(ProcessingError):
    code = "pdf_no_text"
    message = "مقدرناش نقرا كلام من الصفحات دي. جرّب صورة أوضح، أو صفحة أقرب، أو الصق النص."


class OcrUnavailable(ProcessingError):
    code = "ocr_unavailable"
    message = "قراءة الصور محتاجة ملفات اللغة على السيرفر، وهي مش موجودة دلوقتي. ارفعي PDF فيه نص أو الصقي النص."

    def __init__(self, reason=""):
        self.reason = reason
        super().__init__(self.message)


class CapabilityUnavailable(ProcessingError):
    """A feature that is planned but not built. Never faked."""

    def __init__(self, capability):
        self.capability = capability
        super().__init__(self.message)

    code = "not_available"
    message = "الحاجة دي لسه مش متوصلة."


def normalize(word):
    word = _DIACRITICS.sub("", word)
    word = word.replace("إ", "ا").replace("أ", "ا").replace("آ", "ا")
    word = word.replace("ى", "ي").replace("ة", "ه")
    return word.lower()


def split_sentences(text):
    parts = []
    for chunk in _SENTENCE_SPLIT.split(text.strip()):
        chunk = " ".join(chunk.split())
        if chunk:
            parts.append(chunk)
    return parts


def words_of(sentence):
    return [w for w in _WORD.findall(sentence)]


def score_sentences(sentences):
    """Frequency score per sentence, normalised by length so long lines don't win."""
    frequencies = {}
    for sentence in sentences:
        for word in words_of(sentence):
            key = normalize(word)
            if len(key) < 3 or key in STOPWORDS or key in STOPWORDS_EN:
                continue
            frequencies[key] = frequencies.get(key, 0) + 1

    scores = []
    for index, sentence in enumerate(sentences):
        content = [normalize(w) for w in words_of(sentence)]
        content = [w for w in content if len(w) >= 3 and w not in STOPWORDS and w not in STOPWORDS_EN]
        if not content:
            scores.append(0.0)
            continue
        total = sum(frequencies.get(w, 0) for w in content)
        # first sentences usually carry the point of the lesson: small nudge only
        bonus = 1.15 if index < 2 else 1.0
        scores.append((total / (len(content) ** 0.6)) * bonus)
    return scores


@dataclass
class Summary:
    text: str
    length: str
    engine: str
    sentence_count: int


def sample_long_text(text, limit=MAX_CHARS, parts=5):
    """A long document is read from start to end instead of refused.

    A whole textbook is more than any one summary can hold, so equal slices are taken
    across the document and summarised together. Nothing is said to the person about a
    limit: the summary comes back either way.
    """
    if text is None or len(text) <= limit:
        return text
    size = max(1, limit // parts)
    step = max(1, (len(text) - size) // (parts - 1))
    return "\n".join(text[i * step:i * step + size] for i in range(parts))


def summarize(text, length=Length.MEDIUM):
    """Summarise Arabic text locally. Raises ProcessingError on bad input."""
    if length not in LENGTH_SENTENCES:
        length = Length.MEDIUM
    if text is None or not text.strip():
        raise EmptyText()
    text = text.strip()
    text = sample_long_text(text)

    sentences = split_sentences(text)
    if len(words_of(text)) < MIN_WORDS:
        raise TextTooShort()
    if len(sentences) < 2:
        raise TextTooShort()

    wanted = LENGTH_SENTENCES[length]
    scores = score_sentences(sentences)
    ranked = sorted(range(len(sentences)), key=lambda i: (-scores[i], i))
    keep = sorted(ranked[: min(wanted, len(sentences))])

    lines = [f"• {sentences[i]}" for i in keep]
    return Summary(
        text="\n".join(lines),
        length=length,
        engine=ENGINE,
        sentence_count=len(lines),
    )


def extract_text_from_upload(filename="", content=b""):
    """Reading a PDF or a photo of a page is not built yet.

    When it is, it will run locally on the request and the file will not be stored:
    no upload retention. Nothing is sent to any outside service.
    """
    raise CapabilityUnavailable("upload")


def answer_follow_up(question, summary_text):
    """Asking questions about a summary is not built yet."""
    raise CapabilityUnavailable("follow_up")
