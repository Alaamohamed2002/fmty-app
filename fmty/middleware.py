"""Trust the proxy's client address only when it is switched on.

The login throttle counts attempts per client address. Behind a reverse proxy every
request arrives from the proxy, so without this every visitor would share one counter.
It stays off by default: trusting a header nobody sets, or that a client can set, is
worse than a shared counter.
"""
from django.conf import settings


class RealClientAddressMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "TRUST_PROXY_HEADERS", False):
            forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
            if forwarded:
                request.META["REMOTE_ADDR"] = forwarded.split(",")[0].strip()
        return self.get_response(request)
