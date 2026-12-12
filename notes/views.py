"""نوتس: the page and the small calls behind it.

Every note belongs to one account, and every call is filtered by the owner, so one
account never reads or changes another's notes.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import Note

MAX_TITLE = 160


def _body(request):
    if request.content_type == "application/json" and request.body:
        try:
            return json.loads(request.body), None
        except ValueError:
            return None, JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)
    return request.POST.dict(), None


def _clean(data, partial=False):
    values = {}
    if "title" in data or not partial:
        title = str(data.get("title") or "").strip()
        if not title:
            return None, ("title_required", "النوتة محتاجة عنوان.")
        if len(title) > MAX_TITLE:
            return None, ("title_long", "العنوان طويل أوي.")
        values["title"] = title
    if "body" in data or not partial:
        values["body"] = str(data.get("body") or "")
    return values, None


@require_GET
@login_required
@never_cache
def page(request):
    return render(request, "notes/notes.html")


@require_GET
@login_required
def collection(request):
    rows = Note.objects.filter(owner=request.user)
    return JsonResponse({"notes": [note.as_dict() for note in rows]})


@require_POST
@login_required
def create(request):
    data, error = _body(request)
    if error:
        return error
    values, problem = _clean(data)
    if problem:
        return JsonResponse({"error": problem[0], "message": problem[1]}, status=400)
    source = Note.SUMMARY if str(data.get("source") or "") == Note.SUMMARY else Note.FREE
    note = Note.objects.create(
        owner=request.user,
        title=values["title"],
        body=values["body"],
        source=source,
        lesson=str(data.get("lesson") or "")[:MAX_TITLE],
    )
    return JsonResponse({"note": note.as_dict()}, status=201)


@require_POST
@login_required
def update(request, note_id):
    note = get_object_or_404(Note, id=note_id, owner=request.user)
    data, error = _body(request)
    if error:
        return error
    values, problem = _clean(data, partial=True)
    if problem:
        return JsonResponse({"error": problem[0], "message": problem[1]}, status=400)
    for field, value in values.items():
        setattr(note, field, value)
    note.save()
    return JsonResponse({"note": note.as_dict()})


@require_POST
@login_required
def delete(request, note_id):
    note = get_object_or_404(Note, id=note_id, owner=request.user)
    note.delete()
    return JsonResponse({"deleted": True})
