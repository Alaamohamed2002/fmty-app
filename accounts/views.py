import hashlib

from django.conf import settings
from django.contrib.auth import update_session_auth_hash, views as auth_views
from django.contrib.auth.decorators import login_required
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

from . import throttle
from .forms import ChangePasswordForm, LoginForm, RegisterForm


def home(request):
    """Public landing page. Indexable."""
    return render(request, "home.html")


def robots_txt(request):
    body = render_to_string("robots.txt", {"site_url": settings.SITE_URL.rstrip("/")})
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def service_worker(request):
    """Serve the service worker from the root path.

    A worker served from /static/pwa/ could only control /static/pwa/ unless the
    response carried Service-Worker-Allowed, and the browser silently refuses a
    registration whose scope it does not allow. Serving it here gives it the root
    scope the app needs, with the right content type.
    """
    # The cache name follows the versioned static URLs, so every deploy that changes
    # a static file starts from a fresh cache and the old one is deleted.
    from django.templatetags.static import static

    precached = static("styles.css") + "|" + static("pwa/icon-192.png")
    digest = hashlib.sha1(precached.encode("utf-8")).hexdigest()[:10]
    body = render_to_string("pwa/sw.js", {"cache_version": f"fmty-static-{digest}"})
    response = HttpResponse(body, content_type="application/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def offline(request):
    """The one page the service worker shows when there is no network."""
    return render(request, "offline.html")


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
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        ident = f"{throttle.client_id(request)}|{email}"
        if throttle.count("login", ident) >= throttle.LOGIN_FAILS:
            # Nothing about the password is said here: the answer is the same whether
            # it was right or wrong, so the block cannot be used to test passwords.
            response = render(
                request, "accounts/throttled.html", {"message": throttle.MESSAGE_LOGIN}, status=429
            )
            response["Retry-After"] = str(throttle.LOGIN_WINDOW)
            return _noindex(response)

        if form.is_valid():
            throttle.clear("login", ident)
            auth_login(request, form.user)
            return redirect(_safe_next(request) or reverse("home"))
        throttle.hit("login", ident, throttle.LOGIN_WINDOW)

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
    if request.method == "POST":
        ident = throttle.client_id(request)
        if throttle.count("register", ident) >= throttle.REGISTER_REQUESTS:
            form.add_error(None, throttle.MESSAGE_REGISTER)
            response = render(
                request, "auth.html", {"mode": "register", "register_form": form}, status=429
            )
            response["Retry-After"] = str(throttle.REGISTER_WINDOW)
            return _noindex(response)
        throttle.hit("register", ident, throttle.REGISTER_WINDOW)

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


class ThrottleMixin:
    """Counts POSTs per client address; over the limit it shows a calm 429 page."""

    throttle_scope = ""
    throttle_limit = 0
    throttle_window = 0
    throttle_message = ""

    def dispatch(self, request, *args, **kwargs):
        if self.throttle_scope:
            ident = throttle.client_id(request)
            if throttle.count(self.throttle_scope, ident) >= self.throttle_limit:
                response = render(
                    request, "accounts/throttled.html", {"message": self.throttle_message}, status=429
                )
                response["Retry-After"] = str(self.throttle_window)
                return response
            if request.method == "POST":
                throttle.hit(self.throttle_scope, ident, self.throttle_window)
        return super().dispatch(request, *args, **kwargs)


class PasswordResetView(NoIndexMixin, ThrottleMixin, auth_views.PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")
    throttle_scope = "reset"
    throttle_limit = throttle.RESET_REQUESTS
    throttle_window = throttle.RESET_WINDOW
    throttle_message = throttle.MESSAGE_RESET

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mail_available"] = settings.EMAIL_DELIVERS
        return context

    def form_valid(self, form):
        # No mail backend is configured, so no link can be sent. Say that instead of
        # showing the "we sent it" page: the form stays, the claim does not.
        if not settings.EMAIL_DELIVERS:
            return render(
                self.request,
                "accounts/password_reset_done.html",
                {"mail_available": False},
            )
        return super().form_valid(form)


class PasswordResetDoneView(NoIndexMixin, auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("mail_available", settings.EMAIL_DELIVERS)
        return context


class PasswordResetConfirmView(NoIndexMixin, auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("password_reset_complete")


class PasswordResetCompleteView(NoIndexMixin, auth_views.PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


@never_cache
@login_required
def profile(request):
    """Her account: who she is, and the one thing she can change here — the password."""
    return render(request, "accounts/profile.html", {"changed": False})


@never_cache
@login_required
@require_POST
def change_password(request):
    """Change her own password, with the current one asked for first."""
    form = ChangePasswordForm(request.POST, user=request.user)
    changed = False
    if form.is_valid():
        request.user.set_password(form.cleaned_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        changed = True
        form = ChangePasswordForm(user=request.user)
    return render(request, "accounts/profile.html", {"form": form, "changed": changed})


@never_cache
def privacy_page(request):
    """A short, plain page about what happens to files and data. Public on purpose."""
    return render(request, "privacy.html")
