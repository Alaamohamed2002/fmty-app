"""خطة اليوم: the page, the call that lays the day out, and her saved day.

The page is the teacher's own day, so it needs a signed-in account. What she typed is
kept on her account: the free windows she set and her tasks with their lengths. The plan
is laid out again from those two things every time, so the row cannot drift from the
rules.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import planner
from .models import DayPlan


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

    try:
        windows = planner.parse_windows(data.get("windows"))
        tasks = planner.parse_tasks(data.get("tasks"))
        result = planner.build_plan(windows, tasks)
    except planner.PlanError as error:
        return JsonResponse({"error": error.code, "message": error.message}, status=400)

    return JsonResponse({"plan": result.as_dict()})


@require_GET
@login_required
def state(request):
    plan = DayPlan.objects.filter(owner=request.user).first()
    return JsonResponse({"day": plan.as_dict() if plan else {"windows": [], "tasks": []}})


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
        tasks = planner.parse_tasks(data.get("tasks"))
    except planner.PlanError as error:
        return JsonResponse({"error": error.code, "message": error.message}, status=400)

    plan, _ = DayPlan.objects.get_or_create(owner=request.user)
    plan.windows = [{"start": planner.clock(start), "end": planner.clock(end)} for start, end in windows]
    plan.tasks = [
        {
            "title": task.title,
            "minutes": task.minutes,
            "fixed": planner.clock(task.fixed) if task.fixed else "",
        }
        for task in tasks
    ]
    plan.save()
    return JsonResponse({"day": plan.as_dict()})
