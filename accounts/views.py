from django.conf import settings
from django.contrib.auth import views as auth_views
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST, require_http_methods

from django.contrib.auth import login as auth_login, logout as auth_logout

from .forms import LoginForm, RegisterForm


def home(request):
    """Public landing page. Indexable."""
    return render(request, "home.html")


def robots_txt(request):
    body = render_to_string("robots.txt", {"site_url": settings.SITE_URL.rstrip("/")})
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    body = render_to_string(
        "sitemap.xml",
        {
            "site_url": settings.SITE_URL.rstrip("/"),
            "lastmod": timezone.localdate().isoformat(),
        },
    )
    return HttpResponse(body, content_type="application/xml; charset=utf-8")


def _noindex(response):
    """Auth pages must never end up in search results."""
    response["X-Robots-Tag"] = "noindex"
    return response


def _safe_next(request):
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return None


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        auth_login(request, form.user)
        return redirect(_safe_next(request) or reverse("home"))

    response = render(
        request,
        "auth.html",
        {"mode": "login", "login_form": form, "next": _safe_next(request) or ""},
    )
    return _noindex(response)


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        auth_login(request, user)
        return redirect(reverse("home"))

    response = render(
        request,
        "auth.html",
        {"mode": "register", "register_form": form, "next": _safe_next(request) or ""},
    )
    return _noindex(response)


@never_cache
@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("home")


# --- password reset ---------------------------------------------------------
# Django's own reset flow (token in the link, single use, expiring), wrapped only to
# give it FMTY's screens and to keep the pages out of search results.


class NoIndexMixin:
    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        response["X-Robots-Tag"] = "noindex"
        return response


class PasswordResetView(NoIndexMixin, auth_views.PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")


class PasswordResetDoneView(NoIndexMixin, auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(NoIndexMixin, auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("password_reset_complete")


class PasswordResetCompleteView(NoIndexMixin, auth_views.PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"
