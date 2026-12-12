"""رأيك: one small page with a form, and what it saves.

The form works without an account, because someone who cannot sign in is exactly the
person whose feedback matters. If she is signed in, the row is tied to her account; the
name field stays optional either way.
"""
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Feedback

MAX_MESSAGE = 2000


@require_http_methods(["GET", "POST"])
@never_cache
def page(request):
    sent = False
    error = ""
    values = {
        "name": (request.POST.get("name") or "").strip(),
        "message": (request.POST.get("message") or "").strip(),
        "page": (request.POST.get("page") or request.GET.get("page") or "").strip(),
    }

    if request.method == "POST":
        if not values["message"]:
            error = "اكتبي رأيك الأول."
        elif len(values["message"]) > MAX_MESSAGE:
            error = "الكلام طويل أوي، خليه أقل من ٢٠٠٠ حرف."
        else:
            Feedback.objects.create(
                name=values["name"][:80],
                message=values["message"],
                page=values["page"][:200],
                user=request.user if request.user.is_authenticated else None,
            )
            sent = True
            values = {"name": "", "message": "", "page": values["page"]}

    return render(
        request,
        "feedback/feedback.html",
        {"sent": sent, "error": error, "values": values, "max_message": MAX_MESSAGE, "today": timezone.localdate()},
    )


def _can_read(user):
    """Other people's words are not for every account: only staff may read the inbox."""
    return bool(user.is_authenticated and user.is_staff)


@login_required
@user_passes_test(_can_read)
@never_cache
def inbox(request):
    """Read-only: what people sent, newest first, with nothing to edit."""
    rows = Feedback.objects.all()[:200]
    return render(request, "feedback/inbox.html", {"rows": rows})
