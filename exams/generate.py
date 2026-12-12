"""Questions made from the lesson, on this machine, by rules.

This is not an AI model and does not pretend to be one. What it does:

1. splits the lesson into sentences,
2. finds the words that carry the lesson (they repeat, they are not filler words),
3. blanks one of those words in its own sentence, and asks for it back.

Three shapes come out of that:

- **اختيار من متعدد** the blanked sentence with four options: the real word plus three
  other words from the same lesson. The wrong options are real lesson words, so they
  cannot be dismissed as nonsense, but they never appear in the sentence itself.
- **أكمل الفراغ** the same blank with no options; the answer is one word, it appears
  exactly once in the sentence, and it is never a filler word, so there is only one
  thing the blank can be.
- **صح أو غلط** a sentence from the lesson kept as it is (true), or with one of its key
  words swapped for another word from the lesson (false).

The level changes how much help the question gives, not what it asks:

- **سهل** keeps the whole sentence and picks wrong options that look different from the
  answer, so eliminating them is easy.
- **متوسط** keeps the whole sentence and picks wrong options of any length.
- **صعب** cuts the sentence down to the part around the blank, and picks wrong options
  from the sentences next to it, with almost the same length as the answer.

What this cannot do, and does not claim: rewrite a sentence in its own words. Every
question keeps the lesson's own sentence, so the answer is visibly in the lesson and
the teacher can fix anything that reads badly before approving.
"""
import random
import re
from dataclasses import dataclass

from lakhli.processing import STOPWORDS, STOPWORDS_EN, normalize, split_sentences, words_of

ENGINE = "local-rules-1"

MIN_WORDS = 60
MAX_CHARS = 40_000
MAX_COUNT = 30
BLANK = "______"
_DIGITS = re.compile(r"^[\d٠-٩]+$")
_CLAUSE_BREAK = re.compile(r"[،,؛;:]")

KIND_ORDER = ("mcq", "tf", "fill")

# Words that hold a sentence together but mean nothing on their own. A blank on one
# of these makes a question with no answer worth knowing, so they are never blanked.
FUNCTION_WORDS = {
    "اللي", "التي", "الذي", "الذين", "اللاتي", "اللى", "بيه", "بيها", "بيهم", "بينا",
    "بيك", "بيكي", "عشان", "علشان", "كمان", "برضه", "برضو", "برده", "بقى", "بقيت",
    "تاني", "تانية", "حاليا", "دلوقتي", "بنفسه", "بنفسها", "بنفسهم", "نفسه", "نفسها",
    "بعض", "بعضها", "بعضهم", "أكتر", "اكتر", "أقل", "اقل", "جدا", "أوي", "اوي",
    "كده", "كدا", "زي", "زيه", "زيها", "فيه", "فيها", "فيهم", "منه", "منها", "منهم",
    "عليه", "عليها", "عليهم", "له", "لها", "لهم", "وهو", "وهي", "وهما", "ولا",
    "إلا", "الا", "أيضا", "ايضا", "كذلك", "حيث", "لكن", "لأن", "لان", "عند", "عندما",
    "إذا", "اذا", "قد", "ثم", "هذا", "هذه", "ذلك", "تلك", "هناك", "علي", "إلي", "الي",
    "إلى", "على", "عن", "مع", "بين", "حتي", "حتى", "الشيء", "شيء", "حاجة", "الحاجة",
}

# A word carrying someone or something on the end of it ("غذاءها") is a pronoun glued
# to a word, so a blank on it would be ambiguous.
_PRONOUN_ENDINGS = ("ها", "هم", "هما", "كم", "كن", "نا", "ني", "ه", "ك")

_NORMALIZED_FUNCTION = {normalize(entry) for entry in FUNCTION_WORDS}


class ExamError(Exception):
    """Anything that stops an exam from being built. Carries a code for the UI."""

    code = "exam_error"
    message = "مش عارفين نجهز الامتحان من الدرس ده."


class NoTypes(ExamError):
    code = "types_required"
    message = "اختاري نوع واحد على الأقل."


class UnknownType(ExamError):
    code = "unknown_type"
    message = "فيه نوع أسئلة مش معروف."


class CountTooSmall(ExamError):
    code = "count_too_small"
    message = "العدد لازم يكون قد عدد الأنواع المختارة على الأقل."


class CountTooLarge(ExamError):
    code = "count_too_large"
    message = f"أقصى عدد {MAX_COUNT} سؤال في الامتحان الواحد."


class UnknownDifficulty(ExamError):
    code = "unknown_difficulty"
    message = "المستوى لازم يكون سهل أو متوسط أو صعب."


class EmptyLesson(ExamError):
    code = "text_required"
    message = "مفيش درس نعمل منه امتحان."


class LessonTooLong(ExamError):
    code = "text_too_long"
    message = "النص طويل أوي. قسّمه على أكتر من امتحان."


class LessonTooShort(ExamError):
    code = "text_too_short"
    message = "الدرس قصير أوي عشان نطلع منه امتحان. ارفعي درس أطول."


class NotEnoughMaterial(ExamError):
    code = "not_enough_material"
    message = "الدرس ده ما يكفيش للعدد ده من الأسئلة. قلّلي العدد أو ارفعي درس أطول."

    def __init__(self, available):
        self.available = available
        super().__init__(self.message)


@dataclass
class Candidate:
    sentence: str
    index: int
    term: str
    key: str
    frequency: int


def distribute(count, types):
    """Split the total over the chosen types: 10 over three types is 4, 3, 3."""
    base, extra = divmod(count, len(types))
    return {kind: base + (1 if position < extra else 0) for position, kind in enumerate(types)}


def check_request(types, count, difficulty):
    if not types:
        raise NoTypes()
    if any(kind not in KIND_ORDER for kind in types):
        raise UnknownType()
    if difficulty not in {"easy", "medium", "hard"}:
        raise UnknownDifficulty()
    if count < len(types):
        raise CountTooSmall()
    if count > MAX_COUNT:
        raise CountTooLarge()


def _clean(word):
    return word.strip("،؛:.!؟\"'()[]«»")


def _is_content_word(word):
    surface = _clean(word)
    key = normalize(surface)
    if len(key) < 4 or key in STOPWORDS or key in STOPWORDS_EN:
        return False
    if key in _NORMALIZED_FUNCTION:
        return False
    if _DIGITS.match(surface):
        return False
    if surface.endswith(_PRONOUN_ENDINGS):
        return False
    return True


def _term_frequencies(sentences):
    """How many sentences each content word shows up in."""
    frequencies = {}
    for sentence in sentences:
        for key in {normalize(word) for word in words_of(sentence) if _is_content_word(word)}:
            frequencies[key] = frequencies.get(key, 0) + 1
    return frequencies


def build_candidates(sentences, min_sentences=2):
    """Every (sentence, word) pair where the word can be blanked without ambiguity."""
    frequencies = _term_frequencies(sentences)
    candidates = []
    for index, sentence in enumerate(sentences):
        words = words_of(sentence)
        if not 6 <= len(words) <= 40:
            continue
        seen = {}
        for word in words:
            if _is_content_word(word):
                key = normalize(word)
                seen[key] = seen.get(key, 0) + 1
        for word in words:
            if not _is_content_word(word):
                continue
            key = normalize(word)
            if seen.get(key, 0) != 1:
                continue  # the word must appear once, so the blank has one answer
            frequency = frequencies.get(key, 1)
            if frequency < min_sentences:
                continue
            candidates.append(
                Candidate(
                    sentence=sentence,
                    index=index,
                    term=_clean(word),
                    key=key,
                    frequency=frequency,
                )
            )
    return candidates


def _distractors(candidate, candidates, difficulty, rng, taken_keys):
    pool = []
    for other in candidates:
        if other.key == candidate.key or other.key in taken_keys:
            continue
        if other.term in candidate.sentence:
            continue  # never offer a word that is already visible in the sentence
        if difficulty == "easy" and abs(len(other.term) - len(candidate.term)) < 2:
            continue
        if difficulty == "easy" and abs(other.index - candidate.index) < 2:
            continue
        if difficulty == "hard":
            close = abs(other.index - candidate.index) <= 1
            same_length = abs(len(other.term) - len(candidate.term)) <= 1
            if not (close and same_length):
                continue
        pool.append(other)

    # a shallow pool for the hard level falls back to any lesson word, never a fake one
    if len(pool) < 3:
        pool = [
            other
            for other in candidates
            if other.key != candidate.key and other.term not in candidate.sentence
        ]
    rng.shuffle(pool)
    picked, keys = [], set()
    for other in pool:
        if other.key in keys:
            continue
        keys.add(other.key)
        picked.append(other.term)
        if len(picked) == 3:
            break
    return picked


def _blanked(sentence, term):
    pattern = re.compile(r"(?<![\w\u0600-\u06FF])" + re.escape(term) + r"(?![\w\u0600-\u06FF])")
    return pattern.sub(BLANK, sentence, count=1)


def _short_context(sentence, term):
    """For the hard level: keep only the clause the blank sits in, if it still reads."""
    parts = [part.strip() for part in _CLAUSE_BREAK.split(sentence) if part.strip()]
    for part in parts:
        if term in part and len(words_of(part)) >= 5:
            return part
    return sentence


def _mcq(candidate, candidates, difficulty, rng):
    sentence = _short_context(candidate.sentence, candidate.term) if difficulty == "hard" else candidate.sentence
    prompt = _blanked(sentence, candidate.term)
    if BLANK not in prompt:
        return None
    options = _distractors(candidate, candidates, difficulty, rng, set())
    if len(options) < 3:
        return None
    choices = [candidate.term] + options
    rng.shuffle(choices)
    return {"kind": "mcq", "prompt": prompt, "options": choices, "answer": candidate.term}


def _fill(candidate, difficulty):
    sentence = _short_context(candidate.sentence, candidate.term) if difficulty == "hard" else candidate.sentence
    prompt = _blanked(sentence, candidate.term)
    if BLANK not in prompt:
        return None
    return {"kind": "fill", "prompt": prompt, "options": [], "answer": candidate.term}


def _tf(candidate, candidates, make_false, rng):
    if not make_false:
        return {"kind": "tf", "prompt": candidate.sentence, "options": [], "answer": "true"}
    wrong = _distractors(candidate, candidates, "medium", rng, {candidate.key})
    if not wrong:
        return None
    swapped = _blanked(candidate.sentence, candidate.term).replace(BLANK, wrong[0], 1)
    return {"kind": "tf", "prompt": swapped, "options": [], "answer": "false"}


def _order(candidates, difficulty):
    if difficulty == "easy":
        return sorted(
            candidates,
            key=lambda item: (-item.frequency, -len(words_of(item.sentence)), item.index),
        )
    if difficulty == "hard":
        return sorted(candidates, key=lambda item: (len(words_of(item.sentence)), item.index))
    return sorted(candidates, key=lambda item: (item.index, -item.frequency))


def generate_questions(text, types, count, difficulty, seed=None):
    """Return ``count`` questions over ``types``, all of them built from ``text``."""
    if any(kind not in KIND_ORDER for kind in types):
        raise UnknownType()
    types = [kind for kind in KIND_ORDER if kind in set(types)]
    check_request(types, count, difficulty)
    if text is None or not text.strip():
        raise EmptyLesson()
    text = text.strip()
    if len(text) > MAX_CHARS:
        raise LessonTooLong()
    sentences = split_sentences(text)
    if len(words_of(text)) < MIN_WORDS or len(sentences) < 4:
        raise LessonTooShort()

    # Key words of the lesson first (they repeat across sentences); a short lesson that
    # cannot fill the order falls back to words that appear once, never to filler words.
    candidates = build_candidates(sentences, min_sentences=2)
    if len(candidates) < count:
        candidates = build_candidates(sentences, min_sentences=1)
    if len(candidates) < count:
        raise NotEnoughMaterial(len(candidates))

    rng = random.Random(seed if seed is not None else 20261212)
    plan = distribute(count, types)
    ordered = _order(candidates, difficulty)
    used_candidates, used_sentences, used_prompts = set(), set(), set()
    answer_uses = {}
    questions = []

    def take(kind, allow_repeat_sentence=False, allow_repeat_answer=False):
        for candidate in ordered:
            if (candidate.index, candidate.key) in used_candidates:
                continue
            if not allow_repeat_sentence and candidate.index in used_sentences:
                continue
            if not allow_repeat_answer and answer_uses.get(candidate.key, 0) >= 2:
                continue  # a key word answered twice is enough for one paper
            if kind == "mcq":
                item = _mcq(candidate, candidates, difficulty, rng)
            elif kind == "fill":
                item = _fill(candidate, difficulty)
            else:
                item = _tf(candidate, candidates, (len(questions) % 2) == 1, rng)
            if item is None or item["prompt"] in used_prompts:
                continue
            used_candidates.add((candidate.index, candidate.key))
            used_sentences.add(candidate.index)
            used_prompts.add(item["prompt"])
            answer_uses[candidate.key] = answer_uses.get(candidate.key, 0) + 1
            return item
        return None

    for kind, wanted in plan.items():
        for _ in range(wanted):
            # one question per sentence and at most two per answer word, so the paper is
            # not the same line or the same word over and over
            item = (
                take(kind)
                or take(kind, allow_repeat_sentence=True)
                or take(kind, allow_repeat_sentence=True, allow_repeat_answer=True)
            )
            if item is None:
                raise NotEnoughMaterial(len(questions))
            questions.append(item)

    # keep the types mixed instead of three blocks, so the paper does not give the pattern away
    if len(types) > 1:
        buckets = {kind: [q for q in questions if q["kind"] == kind] for kind in plan}
        mixed = []
        while any(buckets.values()):
            for kind in plan:
                if buckets[kind]:
                    mixed.append(buckets[kind].pop(0))
        questions = mixed

    for position, question in enumerate(questions, start=1):
        question["position"] = position
    return questions
