"""The lesson chat: its own page, its own endpoint.

The lesson comes from one of two places, both the teacher's own:
- a saved summary, loaded here from the database and checked against the signed-in
  account (a missing row and someone else's row both answer 404),
- lesson text she pastes on this page.

Either way the question is answered from that lesson only. The key never leaves the
server: it is read from the environment and sent in a header.
"""
import json
import logging

from django.contrib.auth.decorators import login_required
from django.core.exceptions import RequestDataTooBig
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from lakhli import processing as lakhli_processing
from lakhli import readers
from lakhli.models import PendingUpload, SavedSummary

from .models import ChatMessage, ChatThread

from . import providers

logger = logging.getLogger(__name__)

QUESTIONS_PER_HOUR = 20

# A question that talks about a file, with no file attached, gets a plain answer instead
# of a model guessing what the file might contain.
FILE_WORDS = ("pdf", "بي دي اف", "الملف", "ملف", "الصورة", "صوره", "صورة", "الورقة", "ورقه")


TITLE_FROM_QUESTION = 60


def title_from_question(question):
    text = " ".join((question or "").split())
    if len(text) <= TITLE_FROM_QUESTION:
        return text or "محادثة"
    cut = text[:TITLE_FROM_QUESTION]
    return (cut[: cut.rfind(" ")] if " " in cut else cut).strip() + "…"


def thread_json(thread, with_messages=False):
    data = {
        "id": thread.pk,
        "title": thread.title,
        "created_at": thread.created_at.isoformat(),
        "updated_at": thread.updated_at.isoformat(),
        "message_count": thread.messages.count(),
    }
    if with_messages:
        data["messages"] = [
            {
                "id": message.pk,
                "role": message.role,
                "text": message.text,
                "source": message.source,
                "engine": message.engine,
                "created_at": message.created_at.isoformat(),
            }
            for message in thread.messages.all()
        ]
    return data


def mentions_a_file(question):
    text = (question or "").lower()
    return any(word in text for word in FILE_WORDS)
MIN_LESSON_CHARS = 40
MAX_PASTED_CHARS = 60_000


def _payload(request):
    try:
        if request.content_type == "application/json" and request.body:
            try:
                data = json.loads(request.body)
            except ValueError:
                return None
            return data if isinstance(data, dict) else None
        return request.POST.dict()
    except RequestDataTooBig:
        return None


def _error(code, message, status, **extra):
    body = {"error": code, "message": message}
    body.update(extra)
    return JsonResponse(body, status=status)


def _throttle_key(user):
    return f"lesson-chat-{user.id}"


def questions_used(user):
    return cache.get(_throttle_key(user), 0)


def count_question(user):
    key = _throttle_key(user)
    cache.add(key, 0, timeout=3600)
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=3600)
        return 1


@require_GET
@login_required
@never_cache
def ask_page(request):
    return render(request, "chat/ask.html")


@require_GET
@login_required
def lesson_collection(request):
    """The lessons this account can ask about: its saved summaries."""
    return JsonResponse(
        {
            "lessons": [
                {
                    "id": summary.id,
                    "title": summary.title,
                    "created_at": summary.created_at.isoformat(),
                    "chars": len(summary.text),
                }
                for summary in SavedSummary.objects.filter(owner=request.user)
            ]
        }
    )


@require_GET
@login_required
def thread_collection(request):
    """The account's saved chats, newest first."""
    threads = ChatThread.objects.filter(owner=request.user)[:50]
    return JsonResponse({"threads": [thread_json(thread) for thread in threads]})


@require_GET
@login_required
def thread_detail(request, pk):
    thread = ChatThread.objects.filter(pk=pk, owner=request.user).first()
    if thread is None:
        return _error("not_found", "مفيش محادثة بالرقم ده عندك.", 404)
    return JsonResponse({"thread": thread_json(thread, with_messages=True)})


@require_POST
@login_required
def ask(request, lesson_id=None):
    data = _payload(request)
    if data is None:
        return _error("invalid_json", "مش فاهمين الطلب.", 400)

    question = str(data.get("question") or "").strip()
    if not question:
        return _error("question_required", "اكتبي سؤالك الأول.", 400)
    if len(question) > providers.MAX_QUESTION_CHARS:
        return _error("question_too_long", "السؤال طويل أوي. اختصريه شوية.", 400)

    upload_id = str(data.get("upload_id") or "").strip()
    pending = None
    if upload_id:
        pending = PendingUpload.objects.filter(token=upload_id, user=request.user).first()
        if pending is None:
            return _error("upload_missing", "الرفع مش موجود. جرّبي ترفعي الملف تاني.", 404)
        if pending.received_bytes < pending.total_bytes:
            return _error(
                "upload_incomplete", "الملف لسه بيترفع. استني لحد ما يخلص.", 409
            )

    wanted = lesson_id if lesson_id is not None else data.get("lesson_id")
    if pending is not None:
        try:
            lesson_text, _kind = readers.text_from_pending(pending)
        except lakhli_processing.ProcessingError as error:
            return _error(error.code, error.message, 400)
        finally:
            pending.discard()
    elif wanted:
        # a lesson that is not this account's answers exactly like one that does not exist
        lesson = SavedSummary.objects.filter(pk=wanted, owner=request.user).first()
        if lesson is None:
            return _error("not_found", "مفيش ملخص بالرقم ده عندك.", 404)
        lesson_text = lesson.text
    else:
        # A question with nothing attached is a general question, answered on its own.
        lesson_text = str(data.get("text") or "").strip()
        if lesson_text and len(lesson_text) < MIN_LESSON_CHARS:
            return _error("lesson_too_short", "النص قصير أوي. الصقي الدرس كامل.", 400)
        if len(lesson_text) > MAX_PASTED_CHARS:
            # a long lesson is sampled rather than refused
            lesson_text = lakhli_processing.sample_long_text(lesson_text)

    thread = None
    thread_id = data.get("thread_id")
    if thread_id:
        thread = ChatThread.objects.filter(pk=thread_id, owner=request.user).first()
        if thread is None:
            return _error("not_found", "مفيش محادثة بالرقم ده عندك.", 404)

    if pending is not None:
        source_label = "file"
    elif wanted:
        source_label = "lesson"
    elif lesson_text:
        source_label = "lesson"
    else:
        source_label = "general"

    if not lesson_text and pending is None and wanted is None and mentions_a_file(question):
        return _error(
            "no_file_attached",
            "مفيش ملف مرفوع مع السؤال. ارفعي الملف أو الصورة الأول، وبعدين اسألي عليه.",
            400,
        )

    if questions_used(request.user) >= QUESTIONS_PER_HOUR:
        return _error(
            "throttled",
            "وصلتي لحد الأسئلة في الساعة. جرّبي تاني بعد شوية.",
            429,
        )

    try:
        text = providers.answer(lesson_text, question)
    except providers.ChatError as error:
        response = _error(error.code, error.message, error.status)
        retry_after = getattr(error, "retry_after", None)
        if retry_after:
            response["Retry-After"] = str(retry_after)
        return response

    count_question(request.user)

    if thread is None:
        thread = ChatThread.objects.create(
            owner=request.user, title=title_from_question(question)
        )
    ChatMessage.objects.create(
        thread=thread,
        role=ChatMessage.Role.USER,
        text=question,
        source=source_label,
    )
    reply = ChatMessage.objects.create(
        thread=thread,
        role=ChatMessage.Role.ASSISTANT,
        text=text,
        engine=providers.MODEL,
    )
    thread.save(update_fields=["updated_at"])
    return JsonResponse(
        {
            "answer": text,
            "thread_id": thread.pk,
            "message_id": reply.pk,
        }
    )
