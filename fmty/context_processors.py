from django.conf import settings


def site(request):
    """Public base URL, so templates never hard-code a host."""
    return {"site_url": settings.SITE_URL.rstrip("/")}
