"""A small throttle for the account screens: login attempts, reset requests, sign-ups.

Counts live in Django's cache. Locally that is per-process memory, which is enough for
development and for the tests; a real deployment needs a shared cache (Redis) so the
count is the same in every worker. If the cache itself fails the throttle lets the
request through: a cache outage must not lock people out of their own accounts.

The identifier is the client address, so behind a reverse proxy the address must be the
real one (see DEPLOY.md).
"""
from django.core.cache import cache

LOGIN_FAILS = 5
LOGIN_WINDOW = 15 * 60
RESET_REQUESTS = 5
RESET_WINDOW = 60 * 60
REGISTER_REQUESTS = 10
REGISTER_WINDOW = 60 * 60

MESSAGE_LOGIN = "محاولات دخول كتير على الحساب ده. استنى ربع ساعة وجرّب تاني."
MESSAGE_RESET = "طلبت لينكات كتير في وقت قصير. استنى شوية وجرّب تاني."
MESSAGE_REGISTER = "عملت محاولات تسجيل كتير. استنى شوية وجرّب تاني."


def client_id(request):
    return request.META.get("REMOTE_ADDR") or "unknown"


def _key(scope, ident):
    return f"fmty:throttle:{scope}:{ident}"


def count(scope, ident):
    try:
        return int(cache.get(_key(scope, ident)) or 0)
    except Exception:  # pragma: no cover - a broken cache must not block anyone
        return 0


def hit(scope, ident, window):
    key = _key(scope, ident)
    try:
        if cache.add(key, 1, window):
            return 1
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, window)
        return 1
    except Exception:  # pragma: no cover
        return 0


def clear(scope, ident):
    try:
        cache.delete(_key(scope, ident))
    except Exception:  # pragma: no cover
        pass
