"""Runs in its own process with production settings, because pytest replaces the log handlers."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

CRASH = """
import config.asgi
from django.test import Client
from django.urls import path
from rest_framework.decorators import api_view
import config.urls

def plain(request):
    raise RuntimeError("planted crash")

config.urls.urlpatterns += [path("plain", plain), path("api-view", api_view(["GET"])(plain))]
print(Client(raise_request_exception=False, headers={"host": "localhost"}).get("/" + PATH).status_code)
"""


@pytest.mark.parametrize("path", ["plain", "api-view"])
def test_a_crash_in_production_is_explained_once_in_the_log(path):
    env = {key: value for key, value in os.environ.items() if key != "DJANGO_DEBUG"}
    env |= {"DJANGO_SETTINGS_MODULE": "config.settings", "DJANGO_SECRET_KEY": "x", "SOCLAAS_MODEL": "x"}
    run = subprocess.run(
        [sys.executable, "-c", f"PATH = {path!r}\n{CRASH}"],
        cwd=Path(__file__).parents[1], env=env, capture_output=True, text=True, timeout=30,
    )
    assert run.stdout.strip() == "500", run.stderr
    assert run.stderr.count("RuntimeError: planted crash") == 1
    assert "Traceback" in run.stderr
