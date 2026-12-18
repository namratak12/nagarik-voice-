"""
Django settings for the Nagarik Voice project.

Secret or machine-specific values (SECRET_KEY, DEBUG, ALLOWED_HOSTS) are read
from environment variables, loaded from the .env file during development.
Copy .env.example to .env to get started. Never commit .env to Git.

Docs: https://docs.djangoproject.com/en/6.0/ref/settings/
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
import dj_database_url
from dotenv import load_dotenv

# BASE_DIR is the project root folder (the one that contains manage.py, .env and db.sqlite3).
BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = BASE_DIR / "backend"    # Django code: settings, apps, translations
FRONTEND_DIR = BASE_DIR / "frontend"  # templates, CSS, JavaScript, images and the Tailwind build

# Read KEY=value lines from .env into environment variables.
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    """Read a true/false environment variable such as DEBUG=True."""
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    """Read a comma-separated environment variable into a list."""
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# --- Security ---------------------------------------------------------------

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY is not set. Copy .env.example to .env and fill it in."
    )

# DEBUG shows detailed error pages. It must be False on a live website.
DEBUG = env_bool("DJANGO_DEBUG", default=False)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1")


# --- Applications -----------------------------------------------------------

INSTALLED_APPS = [
    # Django's built-in apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "core.apps.StaticFilesConfig",  # Django staticfiles, minus the Tailwind source
    # Nagarik Voice apps
    "core",           # public pages (home, about, how it works, contact)
    "accounts",       # custom user, roles, login/registration, profiles
    "departments",    # municipalities, departments, staff
    "complaints",     # complaints, images, locations, history, feedback
    "notifications",  # in-app notifications
    "dashboards",     # citizen / admin / staff dashboards
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves static files in production
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # picks English or Nepali for each visitor
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "nagarik_voice.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Project-wide templates (base.html, partials) live in /templates.
        "DIRS": [FRONTEND_DIR / "templates"],
        # Each app can also have its own app/templates/ folder.
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "notifications.context_processors.unread_notifications",
            ],
        },
    },
]

WSGI_APPLICATION = "nagarik_voice.wsgi.application"


# --- Database ---------------------------------------------------------------
# SQLite for development. PostgreSQL will be configured in Phase 9.

# DATABASE_URL (e.g. postgres://user:pass@host:5432/dbname) is used in production.
# Without it, a local SQLite file is used.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}


# --- Users and login --------------------------------------------------------

# Our own User model (accounts/models.py): email login + role.
AUTH_USER_MODEL = "accounts.User"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "dashboards:home"   # sends each user to their role's dashboard
LOGOUT_REDIRECT_URL = "core:home"


# --- Email -------------------------------------------------------------------
# Development prints emails in the terminal. For real email set EMAIL_BACKEND to
# django.core.mail.backends.smtp.EmailBackend and fill in the EMAIL_* values in .env.
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Nagarik Voice <noreply@localhost>")
# Used to build full links in emails.
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000").rstrip("/")

# Email shown on the Contact page. Leave empty to hide it.
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "")


# --- Passwords --------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# --- Language and time ------------------------------------------------------

LANGUAGE_CODE = "en"
# The visitor chooses with the English / नेपाली switch in the header (saved in a cookie).
LANGUAGES = [("en", "English"), ("ne", "नेपाली")]
LOCALE_PATHS = [BACKEND_DIR / "locale"]  # Nepali translations: python manage.py translations

# "python manage.py test" looks for tests inside the backend folder.
TEST_RUNNER = "nagarik_voice.test_runner.BackendTestRunner"
TIME_ZONE = "Asia/Kathmandu"
USE_I18N = True
USE_TZ = True


# --- Static files (CSS, JavaScript, images that are part of the website) ---

STATIC_URL = "static/"
STATICFILES_DIRS = [FRONTEND_DIR / "static"]   # our own static files
STATIC_ROOT = BASE_DIR / "staticfiles"     # where collectstatic gathers everything for production
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Production: compressed files with hashed names (needs collectstatic). Development: plain files.
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
                    else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}


# --- Media files (photos uploaded by users) ---------------------------------

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
FILE_UPLOAD_PERMISSIONS = 0o644  # uploaded photos: readable, not executable
# Let Django serve uploaded photos when DEBUG is off (small single-server hosting).
# Turn off if a web server (e.g. nginx) or cloud storage serves /media/ instead.
SERVE_MEDIA = env_bool("DJANGO_SERVE_MEDIA", default=DEBUG)


# --- Production security (only when DEBUG is off) ---------------------------

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", default="")
# Other sites see only our domain name, never the page path. OpenStreetMap needs this to serve map tiles:
# with "same-origin" the tiles arrive as "Access blocked" images.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
# HSTS preload is a permanent browser-list opt-in; leave it to the site owner.
SILENCED_SYSTEM_CHECKS = ["security.W021"]


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
