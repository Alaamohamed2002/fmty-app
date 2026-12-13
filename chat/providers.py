"""Asking the lesson a question, through Gemini, from the server only.

The key never leaves the server: it is read from the environment, sent in a header
(never in a URL), and never put in a response, a template, a script or a log line.

Nothing here is invented: the model is pinned to the one that was tested live on
12 Dec 2026, the system prompt is the tested one, and every failure has a named code
the interface can say in Arabic.
"""
import json
import logging
import time
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

MODEL = "gemini-3.5-flash-lite"
ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{MODEL}:generateContent"
)
TIMEOUT_SECONDS = 20
RETRY_DELAY_SECONDS = 1.5
MAX_LESSON_CHARS = 20_000
MAX_QUESTION_CHARS = 500

SYSTEM_PROMPT = (
    "أنت مساعد دراسي للطلاب. جاوب على سؤال الطالب من نص الدرس المرفق فقط، ومتضيفش معلومات "
    "من برّه الدرس. لو الدرس فيه جزء من الإجابة، جاوب بالجزء اللي موجود وضّح إن الباقي مش في "
    "الدرس. ولو الإجابة مش موجودة خالص، قول كده. جاوب بنفس لغة السؤال بالظبط: السؤال "
    "الإنجليزي يتجاوب عليه إنجليزي بس، والسؤال العربي عربي بس، ومتخلطش اللغتين. اكتب عربي "
    "سليم من غير أخطاء إملائية، بأسلوب بسيط قصير مناسب لطالب مدرسة."
)


GENERAL_PROMPT = (
    "أنت مساعد دراسي للطلاب. الطالب بيسأل سؤال عام من غير درس مرفق، فجاوب من معرفتك "
    "العامة بدقة وبساطة. لو السؤال عن حاجة مش متأكد منها، قول إنك مش متأكد بدل ما تخترع. "
    "جاوب بنفس لغة السؤال بالظبط: السؤال الإنجليزي يتجاوب عليه إنجليزي بس، والسؤال العربي "
    "عربي بس، ومتخلطش اللغتين. اكتب عربي سليم من غير أخطاء إملائية، بأسلوب بسيط قصير "
    "مناسب لطالب مدرسة. لو السؤال بيشاور على ملف أو صورة أو درس مش مرفوع معاه، قول "
    "بصراحة إن مفيش ملف مرفق واطلب منه يرفعه، ومتخمّنش اللي جواه."
)


class ChatError(Exception):
    code = "upstream"
    status = 502
    message = "حصلت مشكلة في الخدمة. جرّبي تاني."


class KeyMissing(ChatError):
    code = "key_missing"
    status = 503
    message = "الشات مش متظبط على السيرفر لسه."


class Busy(ChatError):
    code = "busy"
    status = 429
    message = "الخدمة مشغولة دلوقتي. جرّبي تاني بعد شوية."

    def __init__(self, retry_after=None):
        self.retry_after = retry_after
        super().__init__(self.message)


class Upstream(ChatError):
    code = "upstream"
    status = 502
    message = "الخدمة ردّت بخطأ. جرّبي تاني بعد شوية."


class TimedOut(ChatError):
    code = "timeout"
    status = 504
    message = "الخدمة مردتش. جرّبي تاني."


def _post(url, headers, body, timeout):
    """The one network call. Kept on its own so tests can stand in for it."""
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _retry_after(error):
    try:
        return error.headers.get("Retry-After") if error.headers else None
    except Exception:
        return None


def _call(key, payload):
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": key,
    }
    try:
        return _post(ENDPOINT, headers, payload, TIMEOUT_SECONDS)
    except urllib.error.HTTPError as error:
        if error.code in (429, 503):
            retry_after = _retry_after(error)
            time.sleep(RETRY_DELAY_SECONDS)
            try:
                return _post(ENDPOINT, headers, payload, TIMEOUT_SECONDS)
            except urllib.error.HTTPError as second:
                if second.code in (429, 503):
                    raise Busy(retry_after or _retry_after(second)) from None
                raise Upstream() from None
            except (urllib.error.URLError, TimeoutError, OSError):
                raise TimedOut() from None
        if error.code in (400, 403):
            logger.warning("gemini refused the key: HTTP %s", error.code)
            raise Upstream() from None
        logger.warning("gemini answered HTTP %s", error.code)
        raise Upstream() from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TimedOut() from None
    except ValueError:
        raise Upstream() from None


def build_prompt(lesson_text, question):
    """The lesson is optional: with none, the question is asked on its own."""
    text = (lesson_text or "").strip()
    if not text:
        return f"سؤال الطالب:\n{question}"
    truncated = len(text) > MAX_LESSON_CHARS
    text = text[:MAX_LESSON_CHARS]
    prompt = f"نص الدرس:\n{text}\n\nسؤال الطالب:\n{question}"
    if truncated:
        prompt += "\n\n(نص الدرس اتقصّر لأنه كان أطول من الحد.)"
    return prompt


def answer(lesson_text, question):
    """Ask the model about one lesson. Returns the answer text."""
    key = getattr(settings, "GEMINI_API_KEY", "") or ""
    if not key:
        logger.warning("GEMINI_API_KEY is empty: the lesson chat cannot run")
        raise KeyMissing()

    has_lesson = bool((lesson_text or "").strip())
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT if has_lesson else GENERAL_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": build_prompt(lesson_text, question)}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 500},
    }
    data = _call(key, payload)

    usage = data.get("usageMetadata") or {}
    logger.info(
        "gemini answer: prompt_tokens=%s candidates_tokens=%s",
        usage.get("promptTokenCount"),
        usage.get("candidatesTokenCount"),
    )

    candidates = data.get("candidates") or []
    if not candidates:
        raise Upstream()
    parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
    text = "".join(str(part.get("text") or "") for part in parts).strip()
    if not text:
        # an empty bubble is never shown; this is a failure like any other
        raise Upstream()
    return text
