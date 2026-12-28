import os
from typing import cast

from asgiref.typing import ASGI3Application
from django.core.asgi import get_asgi_application

from backend.features.webhook_ingest import LimitIncomingBody

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.configuration.settings")
application = LimitIncomingBody(cast(ASGI3Application, get_asgi_application()))
