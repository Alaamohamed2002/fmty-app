"""خطة اليوم: the page, and the one call that lays the day out.

The page is the teacher's own day, so it needs a signed-in account. Nothing about the
plan is stored on the server yet: the browser keeps it, and the page says so.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import planner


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
