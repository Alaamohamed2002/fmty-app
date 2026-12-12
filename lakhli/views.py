"""JSON endpoints for لخصلي.

The interface is built separately; these endpoints are the contract it will use.
Every endpoint that touches data needs a signed-in account, and every query is
scoped to that account (see ``selectors``). Responses carry what is real and what is
a placeholder, so the interface never has to guess.
"""
import json
from functools import wraps

from django.http import JsonResponse
from django.urls import reverse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import extraction, ocr, processing, selectors
from .models import Conversation, Length, Message, SavedSummary

TITLE_FROM_MESSAGE = 60


def title_from_text(text):
    """A short, readable title for a conversation that was created without one."""
    first_line = " ".join(text.strip().splitlines()[0].split())
    for mark in (".", "؟", "!", "،", "؛"):
        cut = first_line.find(mark)
        if 0 < cut <= 70:
            first_line = first_line[:cut]
            break
    if len(first_line) > TITLE_FROM_MESSAGE:
        first_line = first_line[:TITLE_FROM_MESSAGE]
        if " " in first_line:
            first_line = first_line[: first_line.rfind(" ")]
    return first_line.strip(" .،؛؟!")


def api_login_required(view):
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"error": "login_required", "message": "لازم تدخل الأول."}, status=401
            )
        return view(request, *args, **kwargs)

    return inner


def payload(request):
    """Accept JSON from the interface, or a normal form post from a test/tool."""
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
    return request.POST.dict()


def error(code, message, status=400, **extra):
    body = {"error": code, "message": message}
    body.update(extra)
    return JsonResponse(body, status=status)


def not_found():
    return error("not_found", "مفيش حاجة بالرقم ده عندك.", status=404)


def iso(value):
    return value.isoformat() if value else None


def conversation_json(conversation, with_messages=False):
    data = {
        "id": conversation.pk,
        "title": conversation.title,
        "source_kind": conversation.source_kind,
        "created_at": iso(conversation.created_at),
        "updated_at": iso(conversation.updated_at),
        "message_count": conversation.messages.count(),
    }
    if with_messages:
        data["messages"] = [message_json(m) for m in conversation.messages.all()]
    return data


def message_json(message):
    return {
        "id": message.pk,
        "role": message.role,
        "text": message.text,
        "length": message.length or None,
        "engine": message.engine or None,
        "is_placeholder": message.is_placeholder,
        "created_at": iso(message.created_at),
    }


def summary_json(summary):
    return {
        "id": summary.pk,
        "title": summary.title,
        "text": summary.text,
        "length": summary.length or None,
        "engine": summary.engine or None,
        "conversation_id": summary.conversation_id,
        "created_at": iso(summary.created_at),
    }


@never_cache
def page(request):
    """The لخصلي screen itself. Signed in only: everything it shows belongs to one account.

    A person who is not signed in is sent to the login screen (and brought back here
    afterwards), not given a JSON error: this is a page, not an endpoint.
    """
    if not request.user.is_authenticated:
        return redirect(f"{reverse('login')}?next={request.path}")
    response = render(request, "lakhli/lakhasly.html")
    response["X-Robots-Tag"] = "noindex"
    return response


@require_GET
def capabilities(request):
    """What works today and what is still a placeholder. Public: no personal data."""
    return JsonResponse(
        {
            "summarize_text": True,
            "lengths": [choice.value for choice in Length],
            "engine": processing.ENGINE,
            "engine_note": "تلخيص محلي على السيرفر: بيختار أهم جمل النص ويرتبها. مش موديل ذكاء اصطناعي.",
            "summarize_upload": False,
            "follow_up": False,
            "upload_note": "قراءة الـPDF والصور لسه مش متوصلة، ومفيش أي ملف بيترفع أو بيتحفظ.",
        }
    )


@api_login_required
@require_http_methods(["GET", "POST"])
def conversation_collection(request):
    if request.method == "GET":
        items = selectors.conversations_for(request.user)
        return JsonResponse({"conversations": [conversation_json(c) for c in items[:100]]})

    data = payload(request)
    if data is None:
        return error("bad_json", "الطلب مش مظبوط.")

    title = (data.get("title") or "").strip()[:120]
    source_kind = data.get("source_kind") or Conversation.SourceKind.TEXT
    if source_kind not in Conversation.SourceKind.values:
        return error("invalid_source_kind", "نوع المصدر مش معروف.")

    conversation = Conversation.objects.create(
        owner=request.user, title=title, source_kind=source_kind
    )
    return JsonResponse({"conversation": conversation_json(conversation)}, status=201)


@api_login_required
@require_GET
def conversation_detail(request, pk):
    conversation = selectors.conversation_for(request.user, pk)
    if conversation is None:
        return not_found()
    return JsonResponse({"conversation": conversation_json(conversation, with_messages=True)})


@api_login_required
@require_POST
def conversation_messages(request, pk):
    conversation = selectors.conversation_for(request.user, pk)
    if conversation is None:
        return not_found()

    data = payload(request)
    uploads = request.FILES.getlist("file")
    upload = uploads[0] if uploads else None
    if data is None and upload is None:
        return error("bad_json", "الطلب مش مظبوط.")

    source_kind = None
    text = ""
    if upload is not None:
        # Everything here is read in memory and dropped: no file is kept.
        pages = extraction.parse_pages(data.get("pages") if data else None)
        name = (upload.name or "").lower()
        if name.endswith(".pdf"):
            data_bytes = upload.read()
            try:
                text, _used = extraction.extract_pdf_text(data_bytes, pages)
            except processing.PdfNoText:
                # the pages are pictures: read them with OCR instead of giving up
                try:
                    text, _used = ocr.ocr_pdf_pages(data_bytes, pages)
                except processing.ProcessingError as exc:
                    return error(exc.code, exc.message)
            except processing.ProcessingError as exc:
                return error(exc.code, exc.message)
            source_kind = Conversation.SourceKind.PDF
        elif (upload.content_type or "").startswith("image/") or name.endswith(
            (".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif")
        ):
            try:
                text = ocr.ocr_uploads(uploads)
            except processing.ProcessingError as exc:
                return error(exc.code, exc.message)
            source_kind = Conversation.SourceKind.IMAGES
        else:
            return error("unsupported_file", "بنقرا صور وPDF بس. جرّب صورة أو ملف PDF.")
    else:
        text = (data.get("text") or "").strip()
    if not text:
        return error("text_required", "مفيش نص نلخصه.")

    length = (data or {}).get("length") or Length.MEDIUM
    if length not in Length.values:
        return error("invalid_length", "طول الملخص مش معروف.")

    try:
        summary = processing.summarize(text, length)
    except processing.ProcessingError as exc:
        return error(exc.code, exc.message)

    user_message = Message.objects.create(
        conversation=conversation, role=Message.Role.USER, text=text
    )
    reply = Message.objects.create(
        conversation=conversation,
        role=Message.Role.ASSISTANT,
        text=summary.text,
        length=summary.length,
        engine=summary.engine,
    )
    if not conversation.title:
        conversation.title = title_from_text(text)
    fields = ["title", "updated_at"]
    if source_kind and conversation.source_kind != source_kind:
        conversation.source_kind = source_kind
        fields.append("source_kind")
    conversation.save(update_fields=fields)

    return JsonResponse(
        {"message": message_json(user_message), "reply": message_json(reply)}, status=201
    )


@api_login_required
@require_POST
def conversation_follow_up(request, pk):
    """Follow-up questions are not built. This answers honestly instead of inventing one."""
    conversation = selectors.conversation_for(request.user, pk)
    if conversation is None:
        return not_found()
    return error(
        "not_available",
        "السؤال على الملخص لسه مش متوصل. تقدر تلخص نص جديد أو ترجع لملخص محفوظ.",
        status=501,
        capability="follow_up",
    )


@api_login_required
@require_http_methods(["GET", "POST"])
def summary_collection(request):
    if request.method == "GET":
        items = selectors.summaries_for(request.user)
        return JsonResponse({"summaries": [summary_json(s) for s in items[:100]]})

    data = payload(request)
    if data is None:
        return error("bad_json", "الطلب مش مظبوط.")

    message_id = data.get("message_id")
    if not message_id:
        return error("message_required", "اختار الملخص اللي عايز تحفظه.")

    message = (
        Message.objects.filter(
            pk=message_id,
            role=Message.Role.ASSISTANT,
            conversation__owner=request.user,
        )
        .select_related("conversation")
        .first()
    )
    if message is None:
        return not_found()

    title = (data.get("title") or "").strip()[:120]
    if not title:
        title = message.conversation.title or "ملخص محفوظ"

    # The saved text is copied on the server from the message itself, never taken
    # from the browser, so what is kept is exactly what was produced.
    summary = SavedSummary(
        owner=request.user,
        conversation=message.conversation,
        source_message=message,
        title=title,
        text=message.text,
        length=message.length,
        engine=message.engine,
    )
    summary.full_clean()
    summary.save()
    return JsonResponse({"summary": summary_json(summary)}, status=201)


@api_login_required
@require_http_methods(["GET", "DELETE"])
def summary_detail(request, pk):
    summary = selectors.summary_for(request.user, pk)
    if summary is None:
        return not_found()
    if request.method == "DELETE":
        summary.delete()
        return JsonResponse({"deleted": True, "id": pk})
    return JsonResponse({"summary": summary_json(summary)})
