"""The bell and the list behind it."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import services
from .models import Notification


@require_GET
@login_required
def count(request):
    services.sync(request.user)
    return JsonResponse({"unread": services.unread_count(request.user)})


@require_GET
@login_required
@never_cache
def page(request):
    services.sync(request.user)
    rows = list(Notification.objects.filter(owner=request.user)[:100])
    unread = services.unread_count(request.user)
    services.mark_all_read(request.user)
    return render(request, "notify/list.html", {"rows": rows, "unread": unread})


@require_POST
@login_required
def mark_read(request):
    services.mark_all_read(request.user)
    return JsonResponse({"unread": 0})
