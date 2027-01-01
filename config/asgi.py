import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_application = get_asgi_application()

# These need Django set up first. Django loads routes on the first request; loading them here makes
# a broken case file stop the server from starting instead.
import config.urls  # noqa: E402, F401
from design_it.core.body_limit import BodySizeLimit  # noqa: E402

application = BodySizeLimit(django_application)
