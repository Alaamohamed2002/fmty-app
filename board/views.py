"""ترتيب المهام: the board page and the small JSON calls behind it.

The board is hers, so every call is signed in and every row is filtered by the owner:
one account can never read or change another account's tasks.
"""
import json
import re
from datetime import date

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import PRIORITIES, BoardTask


def _payload(request):
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return None, JsonResponse(
                {"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400
            )
    else:
        data = request.POST.dict()
    if not isinstance(data, dict):
        return None, JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)
    return data, None


def _clean(data, partial=False):
    """Return (values, error). Error is a (code, message) pair in Arabic."""
    values = {}
    if "title" in data or not partial:
        title = str(data.get("title") or "").strip()
        if not title:
            return None, ("title_required", "المهمة محتاجة اسم.")
        if len(title) > 120:
            return None, ("title_long", "الاسم طويل أوي (120 حرف كتير).")
        values["title"] = title
    if "notes" in data:
        notes = str(data.get("notes") or "").strip()
        if len(notes) > 400:
            return None, ("notes_long", "الملاحظة طويلة أوي (400 حرف كتير).")
        values["notes"] = notes
    if "priority" in data:
        priority = str(data.get("priority") or "").strip()
        if priority not in PRIORITIES:
            return None, ("bad_priority", "اختاري أولوية من التلاتة.")
        values["priority"] = priority
    if "due" in data:
        raw = str(data.get("due") or "").strip()
        if not raw:
            values["due"] = None
        else:
            try:
                values["due"] = date.fromisoformat(raw)
            except ValueError:
                return None, ("bad_due", "التاريخ يبقى بالشكل ده: 2026-12-31.")
    if "minutes" in data or not partial:
        raw = data.get("minutes", 30)
        try:
            minutes = int(raw)
        except (TypeError, ValueError):
            return None, ("bad_minutes", "المدة بالدقايق، من 5 لـ 480.")
        if minutes < 5 or minutes > 480:
            return None, ("bad_minutes", "المدة بالدقايق، من 5 لـ 480.")
        values["minutes"] = minutes
    if "fixed" in data:
        raw = str(data.get("fixed") or "").strip()
        if not raw:
            values["fixed"] = ""
        elif re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", raw):
            values["fixed"] = raw
        else:
            return None, ("bad_time", "الوقت بالشكل ده: 07:30.")
    if "done" in data:
        values["done"] = bool(data.get("done"))
    return values, None


@require_GET
@login_required
@never_cache
def page(request):
    return render(request, "board/board.html")


@require_GET
@login_required
def tasks(request):
    rows = BoardTask.objects.filter(owner=request.user)
    return JsonResponse({"tasks": [task.as_dict() for task in rows]})


@require_POST
@login_required
def create(request):
    data, error = _payload(request)
    if error:
        return error
    values, problem = _clean(data)
    if problem:
        return JsonResponse({"error": problem[0], "message": problem[1]}, status=400)
    task = BoardTask.objects.create(owner=request.user, **values)
    return JsonResponse({"task": task.as_dict()}, status=201)


@require_POST
@login_required
def update(request, task_id):
    task = get_object_or_404(BoardTask, id=task_id, owner=request.user)
    data, error = _payload(request)
    if error:
        return error
    values, problem = _clean(data, partial=True)
    if problem:
        return JsonResponse({"error": problem[0], "message": problem[1]}, status=400)
    for field, value in values.items():
        setattr(task, field, value)
    task.save()
    return JsonResponse({"task": task.as_dict()})


@require_POST
@login_required
def delete(request, task_id):
    task = get_object_or_404(BoardTask, id=task_id, owner=request.user)
    task.delete()
    return JsonResponse({"deleted": True})
