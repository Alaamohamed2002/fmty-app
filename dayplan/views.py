"""خطة اليوم: the page, the call that lays the day out, and her saved free time.

The page is the teacher's own day, so it needs a signed-in account. Her tasks are the
same rows the board shows (board.BoardTask), so a task written in either place is one
task. Here we keep only the free windows she set, and we lay the day out from those
windows plus her open tasks, using the rules in planner.py.
"""
import json

from board.models import BoardTask
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import planner
from .models import DayPlan


def open_tasks(user):
    """Her open tasks, in the order she last touched them."""
    return list(BoardTask.objects.filter(owner=user, done=False).order_by("created_at"))


def task_rows(user):
    return [
        {
            "id": task.id,
            "title": task.title,
            "minutes": task.minutes,
            "fixed": task.fixed,
            "priority": task.priority,
            "column": task.column,
        }
        for task in open_tasks(user)
    ]


def plan_for(user, windows):
    tasks = [
        planner.Task(title=task.title, minutes=task.minutes, fixed=planner.minutes_of(task.fixed) if task.fixed else None)
        for task in open_tasks(user)
    ]
    plan = planner.build_plan(windows, tasks)
    data = plan.as_dict()

    # Give every block back the id of the task it came from, so editing a block edits
    # her real task and not a copy of it. The planner keeps her order, so walking both
    # lists together is enough; a break belongs to no task.
    rows = open_tasks(user)
    used = set()
    for block in data["blocks"]:
        if block.get("kind") == "break":
            continue
        for index, task in enumerate(rows):
            if index in used:
                continue
            if task.title == block.get("title"):
                block["task_id"] = task.id
                used.add(index)
                break
    return data


@require_GET
@login_required
@never_cache
def page(request):
    return render(request, "dayplan/day.html")


@require_POST
@login_required
def plan(request):
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)
    else:
        data = request.POST.dict()
    if not isinstance(data, dict):
        return JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)

    try:
        windows = planner.parse_windows(data.get("windows"))
    except planner.PlanError as error:
        return JsonResponse({"error": error.code, "message": error.message}, status=400)

    if not open_tasks(request.user):
        return JsonResponse({"error": "tasks_required", "message": "اكتبي مهمة واحدة على الأقل."}, status=400)

    try:
        result = plan_for(request.user, windows)
    except planner.PlanError as error:
        return JsonResponse({"error": error.code, "message": error.message}, status=400)
    return JsonResponse({"plan": result})


@require_GET
@login_required
def state(request):
    saved = DayPlan.objects.filter(owner=request.user).first()
    return JsonResponse(
        {
            "day": {
                "windows": saved.windows if saved else [],
                "tasks": task_rows(request.user),
            }
        }
    )


@require_POST
@login_required
def save(request):
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            return JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)
    else:
        data = request.POST.dict()
    if not isinstance(data, dict):
        return JsonResponse({"error": "invalid_json", "message": "مش فاهمين الطلب."}, status=400)

    # The same checks the plan uses, so a day that cannot be laid out is never the day
    # that gets stored.
    try:
        windows = planner.parse_windows(data.get("windows"))
    except planner.PlanError as error:
        return JsonResponse({"error": error.code, "message": error.message}, status=400)

    day, _ = DayPlan.objects.get_or_create(owner=request.user)
    day.windows = [{"start": planner.clock(start), "end": planner.clock(end)} for start, end in windows]
    day.save()
    return JsonResponse({"day": {"windows": day.windows, "tasks": task_rows(request.user)}})
