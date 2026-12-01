"""Settings for the dependency/solver build gate. No live credentials required."""
from .common_settings import DATA_UPLOAD_MAX_NUMBER_FIELDS, DEFAULT_AUTO_FIELD, INSTALLED_APPS, MIDDLEWARE, STATIC_ROOT, STATIC_URL, TEMPLATES
SECRET_KEY = "isolated-test-suite"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
ROOT_URLCONF = "roster.urls"
USE_TZ = True
