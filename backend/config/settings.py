"""Django settings for the Weather-Aware Truck Routing API.

Configuration is environment-driven so the same code runs locally and on
a hosted platform:
    DJANGO_SECRET_KEY   secret key (a dev default is used locally)
    DJANGO_DEBUG        "1" to enable debug (default on locally)
    DJANGO_ALLOWED_HOSTS comma-separated hosts (default "*")
    FRONTEND_DIST       path to the built React app; when set (or when
                        ../frontend/dist exists) Django serves the SPA
                        so the whole app can run as one service.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY", "dev-only-insecure-key-change-in-production"
)
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "planner",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# The API is stateless (no models); sqlite exists only to satisfy Django.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Built React app (single-service deployment). WhiteNoise serves the
# hashed assets; config.urls falls back to index.html for SPA routes.
FRONTEND_DIST = Path(
    os.environ.get("FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist")
)
if FRONTEND_DIST.exists():
    WHITENOISE_ROOT = FRONTEND_DIST

# The frontend is a separate origin in local dev (Vite on :5173) and the
# API is read-only/public, so permissive CORS is appropriate here.
CORS_ALLOW_ALL_ORIGINS = True

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
