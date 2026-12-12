"""One model call that orders a path, and the checks that make its answer safe.

The model never writes a link. It is handed a numbered catalogue of resources a human
verified, and may only name one of those numbers. Everything it returns is checked here
before it reaches the database or a page: unknown ids become null, any URL it tries to
invent is dropped, and the text is stripped of markup and links.
"""
import json
import logging
import re

from chat.providers import Busy, ChatError, KeyMissing, TimedOut, Upstream, _call

logger = logging.getLogger(__name__)

MODEL = "gemini-3.5-flash-lite"
MIN_STEPS = 4
MAX_STEPS = 10
TITLE_MAX = 90
GOAL_MAX = 200
CATALOGUE_CAP = 60

PROMPT_AR = """أنت مصمم مسارات تعليمية. هتوصلك قائمة مصادر متحقق منها، كل مصدر ليه رقم id. رتّب مسار تعليمي للموضوع اللي الطالب كتبه، من 4 لـ 10 خطوات بالترتيب من الأساسي للمتقدم. لكل خطوة اكتب عنوان قصير وهدف من سطر واحد. واختار من القائمة المصدر الأنسب للخطوة وحط رقمه في resource_id. ممنوع تكتب أي لينك، وممنوع تخترع مصدر مش في القائمة. لو مفيش مصدر مناسب لخطوة، خلي resource_id فاضي (null) وسيب الخطوة من غير مصدر. رجّع JSON بس، من غير أي كلام حواليه، بالشكل ده بالظبط:
{"steps":[{"order":1,"title":"...","goal":"...","resource_id":"..."}]}"""

PROMPT_EN = """You design learning paths. You will receive a list of verified resources, each with an id. Order a learning path for the topic the student typed, 4 to 10 steps from beginner to advanced. For each step write a short title and a one-line goal. Pick the best matching resource from the list and put its id in resource_id. Never write a link, and never invent a resource that is not in the list. If no resource fits a step, leave resource_id empty (null) and keep the step without a resource. Return JSON only, with no text around it, exactly in this shape:
{"steps":[{"order":1,"title":"...","goal":"...","resource_id":"..."}]}"""

_TAG = re.compile(r"<[^>]+>")
_URLISH = re.compile(r"https?://\S+", re.IGNORECASE)


class RoadmapFailed(ChatError):
    code = "roadmap_failed"
    status = 502
    message = "معرفناش نعمل الخريطة دلوقتي. جرّبي تاني بعد شوية."


def catalogue_lines(resources):
    return "\n".join(resource.as_catalogue_line() for resource in resources)


NO_SOURCES_AR = ("مفيش مصادر متاحة لهذا الموضوع. سيب resource_id فاضي في كل الخطوات. "
                   "اكتب عناوين خطوات خاصة بالموضوع نفسه (مهارات أو مواضيع حقيقية فيه)، "
                   "ومتكتبش عناوين عامة زي «مقدمة في المفاهيم الأساسية».")
NO_SOURCES_EN = ("No resources are available for this subject. Leave resource_id empty in every step. "
                  "Name real skills or topics of the subject itself, not generic titles like \"introduction to the basic concepts\".")


def build_prompt(track, resources, language):
    head = PROMPT_EN if language == "en" else PROMPT_AR
    lines = catalogue_lines(resources) if resources else ("(لا يوجد)" if language != "en" else "(none)")
    tail = "" if resources else "\n" + (NO_SOURCES_EN if language == "en" else NO_SOURCES_AR)
    subject = "The subject the student typed" if language == "en" else "الموضوع اللي الطالب كتبه"
    return f"{head}\n\n{subject}: {track}\n\nقائمة المصادر:\n{lines}{tail}"


def _clean(text, limit):
    text = _TAG.sub(" ", str(text or ""))
    text = _URLISH.sub(" ", text)
    text = " ".join(text.split())
    return text[:limit].strip()


def _payload(track, resources, language):
    return {
        "contents": [{"role": "user", "parts": [{"text": build_prompt(track, resources, language)}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 1200,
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
    """The model sometimes wraps JSON in prose or fences; take the object."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start : end + 1])
    except ValueError:
        return None


def validate(answer, allowed_resources):
    """Turn whatever the model said into steps we are willing to show.

    Returns ``(steps, ok)``. ``ok`` is False only when there is nothing usable at all.
    """
    if not isinstance(answer, dict):
        return [], False
    raw_steps = answer.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        return [], False

    allowed = {str(resource.pk): resource for resource in allowed_resources}
    used_ids = set()
    steps = []
    for raw in raw_steps[:MAX_STEPS]:
        if not isinstance(raw, dict):
            continue
        title = _clean(raw.get("title"), TITLE_MAX)
        if not title:
            continue  # a step with no title is not a step
        goal = _clean(raw.get("goal"), GOAL_MAX)

        resource_id = raw.get("resource_id")
        resource = None
        if resource_id not in (None, "", "null"):
            key = str(resource_id).strip()
            if key in allowed and key not in used_ids:
                resource = allowed[key]
                used_ids.add(key)

        step = {"order": len(steps) + 1, "title": title, "goal": goal, "resource": None}
        if resource is not None:
            step["resource"] = resource.as_step_copy()
        steps.append(step)

    if len(steps) < MIN_STEPS:
        return steps, False
    return steps, True


def generate(track, resources, language):
    """Ask the model once (twice at most) and return validated steps."""
    key = getattr(__import__("django.conf", fromlist=["settings"]).settings, "GEMINI_API_KEY", "")
    if not key:
        raise KeyMissing()

    allowed = list(resources)[:CATALOGUE_CAP]
    last_error = None
    for attempt in range(2):
        data = _call(key, _payload(track, allowed, language))
        usage = (data or {}).get("usageMetadata") or {}
        logger.info(
            "roadmap generation: prompt_tokens=%s candidates_tokens=%s attempt=%s",
            usage.get("promptTokenCount"),
            usage.get("candidatesTokenCount"),
            attempt + 1,
        )
        answer = _parse(_raw_text(data))
        steps, ok = validate(answer, allowed)
        if ok:
            return steps
        last_error = "invalid"
    raise RoadmapFailed()
