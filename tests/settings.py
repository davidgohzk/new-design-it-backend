"""Test settings: fixed values, so a local .env never changes what the suite sees."""

import os

os.environ["DJANGO_SECRET_KEY"] = "test-secret-key"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:5173"
os.environ["SOCLAAS_API_KEY"] = "server-test-key"
os.environ["SOCLAAS_MODEL"] = "test-model"
os.environ["SOCLAAS_BASE_URL"] = "http://soclaas.test/v1"

from config.settings import *  # noqa: F403

ROOT_URLCONF = "tests.urls"
