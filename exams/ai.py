"""Exam questions written by the model, from the lesson, at the level that was asked for.

The level means what the teacher was promised:
- **سهل**: a direct question about what the lesson explains.
- **متوسط**: the same idea applied in a problem.
- **صعب**: two ideas from the lesson joined together.

The model is not trusted with the shape of the answer. Everything it returns is checked
here: the kinds and the count have to match the order, the prompt has to carry a word
from the lesson, an answer has to be one of the options for a multiple-choice question,
and any link or markup it writes is stripped. When the model is missing, slow, or keeps
answering in a shape we cannot use, the caller falls back to the rules-based generator
and says so on the page.
"""
import json
import logging
import re

from chat.providers import Busy, ChatError, KeyMissing, TimedOut, Upstream, _call
from lakhli.processing import STOPWORDS, STOPWORDS_EN, normalize, words_of

from . import generate

logger = logging.getLogger(__name__)

ENGINE = "gemini-3.5-flash-lite"
TITLE_MAX = 300
ANSWER_MAX = 120
OPTION_MAX = 80
_TAG = re.compile(r"<[^>]+>")
_URLISH = re.compile(r"https?://\S+", re.IGNORECASE)

LEVEL_BRIEF = {
    "easy": (
        "المستوى المطلوب: سهل. اسأل سؤال مباشر على اللي الدرس بيقوله، والإجابة تكون موجودة "
        "في الدرس بنفس المعنى."
    ),
    "medium": (
        "المستوى المطلوب: متوسط. خد الفكرة اللي في الدرس وحطها في مسألة أو موقف جديد، "
        "والإجابة تتحسب أو تتستنتج من نفس الفكرة اللي اتشرحت مش حفظ جملة."
    ),
    "hard": (
        "المستوى المطلوب: صعب. اربط فكرتين من الدرس في سؤال واحد، والإجابة تحتاج الخطوتين "
        "مع بعض. الأساس لازم يفضل من الدرس."
    ),
}

LEVEL_BRIEF_EN = {
    "easy": "Level: easy. Ask directly about what the lesson says; the answer is stated in the lesson.",
    "medium": "Level: medium. Take the idea from the lesson and put it in a new problem; the answer follows from that idea, not from memorising a sentence.",
    "hard": "Level: hard. Join two ideas from the lesson into one question whose answer needs both steps. Everything still comes from the lesson.",
}

KIND_LABEL = {
    "ar": {"mcq": "اختيار من متعدد", "tf": "صح أو غلط", "fill": "أكمل الفراغ"},
    "en": {"mcq": "multiple choice", "tf": "true or false", "fill": "fill in the blank"},
}


class AiUnusable(ChatError):
    """The model answered, but not in a shape we are willing to show."""

    code = "ai_unusable"
    status = 502
    message = "الموديل ما رجعش أسئلة نستخدمها."


def _brief(language, difficulty):
    return LEVEL_BRIEF_EN[difficulty] if language == "en" else LEVEL_BRIEF[difficulty]


def build_prompt(lesson_text, plan, difficulty, language):
    labels = KIND_LABEL["en" if language == "en" else "ar"]
    wanted = "، ".join(f"{count} {labels[kind]}" for kind, count in plan.items())
    if language == "en":
        wanted = ", ".join(f"{count} {labels[kind]}" for kind, count in plan.items())
    head = (
        "أنت مدرس بتحضّر امتحان من درس. اكتب الأسئلة من نص الدرس ده بس، ومتضيفش معلومات "
        "من برّه الدرس. الإجابة الصح لازم تكون من الدرس أو محسوبة من أرقامه.\n"
        f"{_brief(language, difficulty)}\n"
        f"المطلوب: {wanted} بالظبط، ومجموعهم {sum(plan.values())} سؤال.\n"
        "لكل سؤال: kind (mcq أو tf أو fill)، وprompt، وoptions (٤ اختيارات لـmcq، وفاضية لغيرها)، "
        "وanswer (للـtf اكتب true أو false). متكتبش أي لينك. رجّع JSON بس بالشكل ده:\n"
        '{"questions":[{"kind":"mcq","prompt":"...","options":["...","...","...","..."],"answer":"..."}]}'
    )
    if language == "en":
        head = (
            "You are a teacher writing an exam from a lesson. Write the questions from the "
            "lesson text below only, and add nothing from outside it. The right answer must come "
            "from the lesson or be worked out from its numbers.\n"
            f"{_brief(language, difficulty)}\n"
            f"Exactly this mix: {wanted}, {sum(plan.values())} questions in total.\n"
            "Each question: kind (mcq, tf or fill), prompt, options (four for mcq, empty otherwise), "
            "answer (true or false for tf). Write no links. Return JSON only:\n"
            '{"questions":[{"kind":"mcq","prompt":"...","options":["...","...","...","..."],"answer":"..."}]}'
        )
    return f"{head}\n\nنص الدرس:\n{lesson_text[:20000]}"


def _clean(text, limit):
    text = _TAG.sub(" ", str(text or ""))
    text = _URLISH.sub(" ", text)
    text = " ".join(text.split())
    return text[:limit].strip()


def _lesson_words(text):
    return {normalize(word) for word in words_of(text) if len(normalize(word)) >= 4}


def _grounded(prompt, lesson_words):
    """A question has to carry at least one word the lesson actually uses."""
    for word in words_of(prompt):
        key = normalize(word)
        if len(key) >= 4 and key in lesson_words:
            return True
    return False


def _normalise_tf(value):
    text = str(value or "").strip().lower()
    if text in {"true", "صح", "صحيح", "1", "yes"}:
        return "true"
    if text in {"false", "غلط", "خطأ", "0", "no"}:
        return "false"
    return ""


def validate_questions(raw, plan, lesson_text):
    """Keep only questions we can stand behind, in the shape the teacher ordered."""
    if not isinstance(raw, dict):
        return []
    items = raw.get("questions")
    if not isinstance(items, list):
        return []

    lesson_words = _lesson_words(lesson_text)
    wanted = dict(plan)
    seen_prompts = set()
    kept = []

    for item in items:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "").strip().lower()
        if kind not in wanted or wanted[kind] <= 0:
            continue
        prompt = _clean(item.get("prompt"), TITLE_MAX)
        if not prompt or prompt in seen_prompts:
            continue
        if not _grounded(prompt, lesson_words):
            continue  # nothing from the lesson in it: not our question
        answer = _clean(item.get("answer"), ANSWER_MAX)
        if not answer:
            continue

        options = []
        if kind == "mcq":
            options = [_clean(option, OPTION_MAX) for option in (item.get("options") or [])]
            if len(options) != 4 or any(not option for option in options):
                continue
            if len(set(options)) != 4:
                continue
            if answer not in options:
                continue
        elif kind == "tf":
            answer = _normalise_tf(answer)
            if not answer:
                continue
            options = []
        else:
            options = []

        seen_prompts.add(prompt)
        wanted[kind] -= 1
        kept.append({"kind": kind, "prompt": prompt, "options": options, "answer": answer})
        if sum(wanted.values()) == 0:
            break

    return kept


def _payload(prompt):
    return {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 2400,
            "responseMimeType": "application/json",
        },
    }


def _raw_text(data):
    candidates = (data or {}).get("candidates") or []
    if not candidates:
        return ""
    parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
    return "".join(str(part.get("text") or "") for part in parts).strip()


def _parse(raw):
    text = raw.strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start : end + 1])
    except ValueError:
        return None


def generate_questions(lesson_text, types, count, difficulty, language="ar", seed=None):
    """The model's questions, or ``AiUnusable`` so the caller can fall back."""
    from django.conf import settings

    key = getattr(settings, "GEMINI_API_KEY", "") or ""
    if not key:
        raise KeyMissing()

    generate.check_request(list(types), count, difficulty)
    if not lesson_text or not lesson_text.strip():
        raise generate.EmptyLesson()

    plan = generate.distribute(count, [kind for kind in generate.KIND_ORDER if kind in set(types)])
    prompt = build_prompt(lesson_text, plan, difficulty, language)

    best = []
    for attempt in range(2):
        data = _call(key, _payload(prompt))
        usage = (data or {}).get("usageMetadata") or {}
        logger.info(
            "exam generation: prompt_tokens=%s candidates_tokens=%s attempt=%s",
            usage.get("promptTokenCount"),
            usage.get("candidatesTokenCount"),
            attempt + 1,
        )
        questions = validate_questions(_parse(_raw_text(data)), plan, lesson_text)
        if len(questions) > len(best):
            best = questions
        if len(questions) == count:
            break

    if len(best) < count:
        raise AiUnusable()

    # mix the kinds so the paper does not give the pattern away
    if len(plan) > 1:
        buckets = {kind: [q for q in best if q["kind"] == kind] for kind in plan}
        mixed = []
        while any(buckets.values()):
            for kind in plan:
                if buckets[kind]:
                    mixed.append(buckets[kind].pop(0))
        best = mixed

    for position, question in enumerate(best, start=1):
        question["position"] = position
    return best
