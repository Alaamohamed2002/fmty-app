"""Django settings for the FMTY project (first milestone: real accounts).

Everything that changes between machines comes from the environment, so the
same file runs locally now and on a server later.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


# --- core -------------------------------------------------------------------
# A real key must come from FMTY_SECRET_KEY in production; the fallback below is
# only so a fresh clone can run locally.
SECRET_KEY = env("FMTY_SECRET_KEY", "dev-only-insecure-key-change-before-deploy")
DEBUG = env_bool("FMTY_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in env("FMTY_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]

# Public address of the site, used for canonical/Open Graph/sitemap URLs.
SITE_URL = env("FMTY_SITE_URL", "http://127.0.0.1:8000").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "lakhli",
    "exams",
    "chat",
    "roadmap",
    "dayplan",
    "board",
    "faith",
    "feedback",
    "notify",
    "notes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Pages were going out as plain HTML (19 KB for the landing page); gzip brings
    # that to about 5 KB, which is the difference on a phone connection.
    "django.middleware.gzip.GZipMiddleware",
    # Serves the collected static files straight from the app, so the host needs no
    # separate static server or nginx rule. It sits right after SecurityMiddleware
    # as its own docs require.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "fmty.middleware.RealClientAddressMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "fmty.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "fmty.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "fmty.wsgi.application"

# --- data -------------------------------------------------------------------
if env("FMTY_DB_ENGINE") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("FMTY_DB_NAME", "fmty"),
            "USER": env("FMTY_DB_USER", ""),
            "PASSWORD": env("FMTY_DB_PASSWORD", ""),
            "HOST": env("FMTY_DB_HOST", "127.0.0.1"),
            "PORT": env("FMTY_DB_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- reading photos and scanned pages (offline OCR) -------------------------
# tesseract's language files live in this project, not in the system: no package
# install needed. `python manage.py fetch_ocr_data` downloads them.
FMTY_TESSDATA_DIR = Path(env("FMTY_TESSDATA_DIR", str(BASE_DIR / "tessdata")))

# --- auth flow --------------------------------------------------------------
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# --- email (password reset) -------------------------------------------------
# The default keeps every message on this machine: it is printed in the server console
# and nothing is sent anywhere. Point FMTY_EMAIL_BACKEND at an SMTP backend only when
# real delivery is set up and approved.
EMAIL_BACKEND = env("FMTY_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
# True only when mail really leaves the machine. The reset page says so plainly when it
# is False, instead of telling a visitor a link was sent when nothing was sent.
EMAIL_DELIVERS = EMAIL_BACKEND.startswith("django.core.mail.backends.smtp")
# On the host, point these at her mail provider. Nothing secret lives in the repo: they are
# read from the environment, and with none of them set the console backend above is used.
EMAIL_HOST = env("FMTY_EMAIL_HOST", "")
EMAIL_PORT = int(env("FMTY_EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("FMTY_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("FMTY_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("FMTY_EMAIL_TLS", True)
EMAIL_FILE_PATH = BASE_DIR / "mail"  # used only by the file backend
DEFAULT_FROM_EMAIL = env("FMTY_FROM_EMAIL", "FMTY <no-reply@fmty.local>")
# the reset link in the email stops working after three hours
PASSWORD_RESET_TIMEOUT = int(env("FMTY_PASSWORD_RESET_TIMEOUT", str(60 * 60 * 3)))

# --- language, time, static -------------------------------------------------
LANGUAGE_CODE = "ar"
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# collectstatic writes here and WhiteNoise serves from here. Compressed (not
# manifest) storage on purpose: the templates and the tool pages build some asset
# paths in JavaScript, and a manifest backend would refuse to render a name it did
# not hash.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "fmty.storage.VersionedCompressedStaticFilesStorage"},
}
# One hour, not a month: this app is still changing, and a month-long cache means a
# fixed file keeps running on her phone long after the server has the new one. The
# files that must never go stale (the worker, the manifest) carry a version query
# string in templates/partials/pwa_head.html instead.
WHITENOISE_MAX_AGE = 60 * 60
# WhiteNoise builds its index of the static files at start-up. If a file is replaced
# while the process is running, it keeps serving the old size and the response comes
# back truncated, which is worse than stale. This makes it re-read the file on every
# request instead, at the cost of one stat() per static request.
WHITENOISE_AUTOREFRESH = env_bool("FMTY_WHITENOISE_AUTOREFRESH", False)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- hardening (https-only flags stay off locally, on in production) --------
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # the auth pages send the token in a hidden field
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
# JSON bodies for لخصلي are small; nothing here needs a large upload.
# Chunked uploads post 2 MB slices; this ceiling covers one slice and its form data.
DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 256 * 1024
CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in env("FMTY_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]

# Behind a reverse proxy the client address must be the real one, or the login
# throttle counts every visitor as the same person. Set FMTY_TRUST_PROXY_HEADERS=1
# only when the proxy overwrites X-Forwarded-For.
TRUST_PROXY_HEADERS = env_bool("FMTY_TRUST_PROXY_HEADERS", False)
if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("FMTY_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env("FMTY_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("FMTY_LOG_LEVEL", "INFO")},
}

# The lesson chat. Read from the environment, never from a file that ships.
# GEMINI_API_KEY_FILE is only a convenience for a machine that keeps the key in a
# private file (mode 0600) instead of an environment variable; the value still never
# reaches a template, a response or a log line.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
if not GEMINI_API_KEY:
    _key_file = os.environ.get("GEMINI_API_KEY_FILE", "")
    if _key_file and os.path.exists(_key_file):
        with open(_key_file, encoding="utf-8") as handle:
            GEMINI_API_KEY = handle.read().strip()
