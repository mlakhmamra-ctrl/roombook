import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set the SECRET_KEY environment variable.")


def env_list(name, default=""):
    return [value.strip() for value in os.environ.get(name, default).split(",") if value.strip()]


def env_pem(name):
    # App settings are single-line, so PEM newlines are stored as "\n".
    return os.environ.get(name, "").replace("\\n", "\n")


DEBUG = os.environ.get("DEBUG", "false").lower() in {"1", "true", "yes"}
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")

# Tokens are issued by the identity service; this service only verifies them.
JWT_PUBLIC_KEY = env_pem("JWT_PUBLIC_KEY")
JWT_ISSUER = "roombook-identity"

# Synchronous dependency: the rooms service, called over REST.
ROOMS_SERVICE_URL = os.environ.get("ROOMS_SERVICE_URL", "http://localhost:8002").rstrip("/")
ROOMS_SERVICE_TIMEOUT = float(os.environ.get("ROOMS_SERVICE_TIMEOUT", "5"))
ROOMS_SERVICE_RETRIES = int(os.environ.get("ROOMS_SERVICE_RETRIES", "3"))

# Asynchronous output: reservation events on an Azure Storage queue.
# Without a connection string, events are only logged (local development).
EVENTS_CONNECTION_STRING = os.environ.get("EVENTS_CONNECTION_STRING", "")
EVENTS_QUEUE_NAME = os.environ.get("EVENTS_QUEUE_NAME", "reservation-events")

INSTALLED_APPS = [
    "rest_framework",
    "corsheaders",
    "bookings",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "bookings.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"bookings": {"handlers": ["console"], "level": "INFO"}},
}
