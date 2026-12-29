import os
from urllib.parse import unquote, urlsplit

SECRET_KEY = os.environ["SECRET_KEY"]
DEBUG = False
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
ROOT_URLCONF = "backend.configuration.routes"
ASGI_APPLICATION = "backend.configuration.asynchronous_gateway.application"
INSTALLED_APPS = [
    "backend.features.connections",
    "backend.features.webhook_ingest",
    "backend.features.delivery",
    "backend.features.operations",
]
MIDDLEWARE: list[str] = []
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 262_144
INTERNAL_RECEIVER_TOKEN = os.environ.get("INTERNAL_RECEIVER_TOKEN", "")
INTERNAL_RECEIVER_BASE_URL = os.environ.get("INTERNAL_RECEIVER_BASE_URL", "http://127.0.0.1:8000")
_database_url = urlsplit(os.environ["DATABASE_URL"])
if _database_url.scheme not in {"postgres", "postgresql"}:
    raise ValueError("DATABASE_URL must use Postgres; SQLite cannot enforce delivery row locks.")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _database_url.path.lstrip("/"),
        "USER": unquote(_database_url.username or ""),
        "PASSWORD": unquote(_database_url.password or ""),
        "HOST": _database_url.hostname,
        "PORT": _database_url.port or 5432,
        "CONN_MAX_AGE": 0,
    }
}
