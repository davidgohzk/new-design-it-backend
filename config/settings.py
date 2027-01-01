"""Django settings. Every value comes from the environment (see .env.example), parsed once here."""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_SOCLAAS_BASE_URL = "https://soclaas-api.comp.nus.edu.sg/v1"


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _int_env(name: str, default: int) -> int:
    raw = _env(name)
    return int(raw) if raw else default


def _list_env(name: str) -> list[str]:
    return [item.strip() for item in _env(name).split(",") if item.strip()]


DEBUG = _env("DJANGO_DEBUG") == "1"

SECRET_KEY = _env("DJANGO_SECRET_KEY") or ("insecure-local-only" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set unless DJANGO_DEBUG=1.")

ALLOWED_HOSTS = _list_env("DJANGO_ALLOWED_HOSTS") or ["localhost", "127.0.0.1"]
if render_host := _env("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(render_host)

# The model service. The browser never supplies a key or a model.
SOCLAAS_API_KEY = _env("SOCLAAS_API_KEY") or None
SOCLAAS_BASE_URL = _env("SOCLAAS_BASE_URL").rstrip("/") or DEFAULT_SOCLAAS_BASE_URL
SOCLAAS_MODEL = _env("SOCLAAS_MODEL")
if not SOCLAAS_MODEL:
    raise ImproperlyConfigured("SOCLAAS_MODEL must be set.")
MAX_CONCURRENT_UPSTREAM = _int_env("MAX_CONCURRENT_UPSTREAM", 6)
# Each assessment makes 2 calls at a time, so past 3 they share the calls above and slow down. Past
# this many, a new one is refused before it starts.
MAX_RUNNING_ASSESSMENTS = _int_env("MAX_RUNNING_ASSESSMENTS", 12)

# Turn off on a server used for a study: it hides the example designs, and the good answers that
# otherwise come with every result.
SHOW_ANSWERS = _env("SHOW_ANSWERS") != "0"

ALLOWED_ORIGINS = [origin.rstrip("/") for origin in _list_env("ALLOWED_ORIGINS")]
RATE_LIMIT_PER_MINUTE = _int_env("RATE_LIMIT_PER_MINUTE", 20)
RATE_LIMIT_PER_DAY = _int_env("RATE_LIMIT_PER_DAY", 300)

INSTALLED_APPS = ["corsheaders", "rest_framework", "drf_spectacular"]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
]

CORS_ALLOW_ALL_ORIGINS = "*" in ALLOWED_ORIGINS
CORS_ALLOWED_ORIGINS = [origin for origin in ALLOWED_ORIGINS if origin != "*"]
CORS_ALLOW_METHODS = ["GET", "POST"]
CORS_ALLOW_HEADERS = ["content-type"]
CORS_EXPOSE_HEADERS = ["Retry-After"]
CORS_PREFLIGHT_MAX_AGE = 600

# The rate-limit counts live here. Two entries per client, so this holds about 10,000 clients;
# Django's default of 300 would evict counts and let clients past the limit.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 20_000},
    }
}

# With DEBUG off, Django only emails errors to admins, so without this a crash leaves no trace.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {"django": {"handlers": [], "level": "WARNING"}},
}

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"

# No models yet; this is here so persistent storage only needs DATABASE_URL.
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}

# JSON in, JSON out. No accounts exist, so there is no authentication and no user object.
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "design_it.core.errors.exception_handler",
    # Every endpoint is limited unless it opts out, as /health does.
    "DEFAULT_THROTTLE_CLASSES": [
        "design_it.core.throttling.PerMinuteThrottle",
        "design_it.core.throttling.PerDayThrottle",
    ],
    # Key the limit on the address uvicorn resolved.
    # shortcut: a client can dodge the limit by forging X-Forwarded-For, upgrade if the service is abused.
    "NUM_PROXIES": 0,
}

# schema.yml describes the API for the frontend, which generates its types from it.
SPECTACULAR_SETTINGS = {
    "TITLE": "Design_it API",
    "VERSION": "1",
    "ENUM_NAME_OVERRIDES": {
        "VerdictEnum": "design_it.assessment.serializers.VERDICTS",
        "RationaleVerdictEnum": "design_it.assessment.serializers.RATIONALE_VERDICTS",
        "ReviewVerdictEnum": "design_it.assessment.serializers.REVIEW_VERDICTS",
        "OutcomeEnum": "design_it.assessment.serializers.OUTCOMES",
        "JudgeEnum": "design_it.assessment.serializers.JUDGES",
        "CheckEnum": "design_it.assessment.serializers.CHECKS",
    },
}
