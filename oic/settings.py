import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

BASE = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("OIC_DATA", BASE / "data"))
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
PROFILE = os.getenv("OIC_PROFILE", "demo")
if PROFILE not in ("demo", "pilot"):
    raise ImproperlyConfigured("Unknown operating profile")
DEMO = PROFILE == "demo"


def secret(name, generate):
    if path := os.getenv(name + "_FILE"):
        return Path(path).read_text().strip()
    if not DEMO:
        raise ImproperlyConfigured(name + "_FILE missing")
    file = DATA / name
    if not file.exists():
        with file.open("x") as out:
            file.chmod(0o600)
            out.write(generate())
    return file.read_text().strip()


SECRET_KEY = secret("OIC_SECRET", lambda: secrets.token_urlsafe(64))
CIPHER = Fernet(secret("OIC_KEY", lambda: Fernet.generate_key().decode()))
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]
BUYER = os.getenv("OIC_BUYER", "Example Procurement GmbH" if DEMO else "")
if DEMO and os.getenv("OIC_LEGACY_DEMO") == "1":
    from .legacy import ORIGINAL

    BUYER = ORIGINAL[BUYER]
INBOX = Path(os.getenv("OIC_INBOX", DATA / "inbox"))
SPOOL = Path(os.getenv("OIC_SPOOL", DATA / "spool"))
ISOLATED = os.getenv("OIC_ISOLATED") == "1"
if not DEMO:
    HOST = os.environ["OIC_HOST"]
    ALLOWED_HOSTS = [HOST, "localhost"]
    OIDC_ISSUER = os.environ["OIDC_ISSUER"].rstrip("/")
    OIDC_ID = os.environ["OIDC_ID"]
    OIDC_SECRET = secret("OIDC_SECRET", None)
    if not (
        ISOLATED
        and BUYER.strip()
        and OIDC_SECRET
        and OIDC_ID.strip()
        and len(SECRET_KEY) >= 50
        and OIDC_ISSUER.startswith("https://")
        and os.getenv("PGHOST")
    ):
        raise ImproperlyConfigured(
            "Pilot requires a buyer, HTTPS identity provider, isolated parser and PostgreSQL"
        )
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^health/$"]
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
SESSION_COOKIE_AGE = 1800
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SECURE_REFERRER_POLICY = "same-origin"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "rest_framework",
    "oic",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "oic.access.headers",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "oic.access.context",
            ]
        },
    }
]
ROOT_URLCONF = "oic.urls"
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("de", "German")]
USE_I18N = True
TIME_ZONE = "Europe/Berlin"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
if os.getenv("PGHOST"):
    DATABASES = {
        "default": dict(
            ENGINE="django.db.backends.postgresql",
            HOST=os.environ["PGHOST"],
            NAME=os.getenv("PGDATABASE", "oic"),
            USER=os.getenv("PGUSER", "oic"),
            PASSWORD=secret("OIC_DB_PASSWORD", None)
            if os.getenv("OIC_DB_PASSWORD_FILE")
            else os.environ["PGPASSWORD"],
        )
    }
else:
    DATABASES = {
        "default": dict(
            ENGINE="django.db.backends.sqlite3",
            NAME=DATA / "demo.sqlite3",
            OPTIONS={"transaction_mode": "IMMEDIATE"},
        )
    }
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication"
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 11 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 11 * 1024 * 1024

CONNECTIONS = {}
if not DEMO and os.getenv("OIC_CONNECTIONS_FILE"):
    import json
    from .configuration import validate

    try:
        CONNECTIONS = validate(
            json.loads(Path(os.environ["OIC_CONNECTIONS_FILE"]).read_text())
        )
    except (OSError, ValueError, TypeError):
        raise ImproperlyConfigured(
            "Invalid connection configuration. Check the guide."
        ) from None
STATIC_URL = "/static/"
