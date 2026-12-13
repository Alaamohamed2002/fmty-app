"""لخصلي's summary: the model first, the local extractive summariser when it fails.

The local summariser in ``processing`` always works and never leaves the server, but it
only picks sentences that already exist. The model writes a real summary of the lesson.
Which one produced a given summary is recorded on the message (``engine``), so nothing
has to guess later.
"""
import logging
import re

from django.conf import settings

from chat import providers

from . import processing

logger = logging.getLogger(__name__)

MODEL_ENGINE = providers.MODEL
LOCAL_ENGINE = processing.ENGINE

SYSTEM_PROMPT = (
    "أنت بتلخّص دروس للطلاب. اقرا النص اللي هيوصلك ولخّصه في نقاط قصيرة واضحة. "
    "اكتب بنفس لغة النص: النص العربي يتلخّص عربي، والإنجليزي إنجليزي، ومتخلطش اللغتين. "
    "كل نقطة جملة واحدة قصيرة، من غير مقدمات ولا خاتمة ولا كلام عن نفسك. "
    "مضيفش أي معلومة مش موجودة في النص. لو النص فيه عناوين صفحات أو أرقام صفحات "
    "أو حاجات مش جزء من الدرس، متلخّصهاش. "
    "اكتب كل نقطة في سطر لوحده، وابدأ كل سطر بشرطة (-)."
)

POINTS_BY_LENGTH = {"short": 4, "medium": 6, "detailed": 9}
MAX_CHARS = 30_000
TIMEOUT_SECONDS = 40
_BULLET = re.compile(r"^\s*(?:[-•*]|\d+[.)])\s*")


class ModelSummary:
    def __init__(self, text, engine, points):
        self.text = text
        self.engine = engine
        self.points = points


def _points_from_reply(reply):
    lines = []
    for line in (reply or "").splitlines():
        cleaned = _BULLET.sub("", line).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def summarize(text, length="medium"):
    """Return (text, engine) — the model when it answers, the local one otherwise."""
    wanted = POINTS_BY_LENGTH.get(length, POINTS_BY_LENGTH["medium"])
    body = (text or "").strip()
    if not body:
        raise processing.EmptyText()

    try:
        reply = _ask_model(body[:MAX_CHARS], wanted)
        points = _points_from_reply(reply)[: wanted + 3]
        if len(points) >= 2:
            return "\n".join(f"• {point}" for point in points), MODEL_ENGINE
        logger.info("the model returned no usable points; using the local summariser")
    except providers.ChatError as error:
        logger.info("the model could not summarise (%s); using the local summariser", error.code)

    local = processing.summarize(body, length)
    return local.text, LOCAL_ENGINE


def _ask_model(text, wanted):
    key = getattr(settings, "GEMINI_API_KEY", "") or ""
    if not key:
        raise providers.KeyMissing()
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            f"لخّص الدرس ده في {wanted} نقاط كحد أقصى:\n\n{text}"
                        )
                    }
                ],
            }
        ],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900},
    }
    data = providers._call(key, payload)
    candidates = data.get("candidates") or []
    if not candidates:
        raise providers.Upstream()
    parts = (candidates[0].get("content") or {}).get("parts") or []
    return "".join(part.get("text", "") for part in parts).strip()
