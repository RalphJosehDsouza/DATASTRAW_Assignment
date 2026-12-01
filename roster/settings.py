import os
from urllib.parse import parse_qsl, unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured
from .common_settings import DATA_UPLOAD_MAX_NUMBER_FIELDS, DEFAULT_AUTO_FIELD, INSTALLED_APPS, MIDDLEWARE, STATIC_ROOT, STATIC_URL, TEMPLATES

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
ROOT_URLCONF = "roster.urls"
USE_TZ = True
TIME_ZONE = "Asia/Kolkata"

url = urlsplit(os.environ["DATABASE_URL"])
if url.scheme not in {"postgres", "postgresql"} or not url.hostname or not url.path.strip("/"):
    raise ImproperlyConfigured("Supply an unquoted PostgreSQL DATABASE_URL with a database name.")
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "HOST": url.hostname,
    "PORT": url.port or 5432,
    "NAME": unquote(url.path[1:]),
    "USER": unquote(url.username or ""),
    "PASSWORD": unquote(url.password or ""),
    "OPTIONS": dict(parse_qsl(url.query)),
}}
