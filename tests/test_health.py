import os
import subprocess
import sys

import httpx2
import pytest

from design_it.core import health


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_answers_head(client):
    assert client.head("/health").status_code == 200


def test_root_names_the_service(client):
    assert client.get("/").json() == {"service": "design-it-backend", "status": "ok"}


@pytest.fixture
def upstream(monkeypatch):
    seen = []
    answer = {"handler": lambda request: httpx2.Response(200, json={"data": []})}
    real_client = httpx2.Client

    def handler(request):
        seen.append(request)
        return answer["handler"](request)

    monkeypatch.setattr(health.httpx2, "Client", lambda **kwargs: real_client(transport=httpx2.MockTransport(handler), **kwargs))
    return seen, answer


def test_upstream_reachable_reports_status_with_the_server_key(client, upstream):
    seen, _answer = upstream
    body = client.get("/health/upstream").json()
    assert (body["reachable"], body["status"]) == (True, 200)
    assert seen[0].url == "http://soclaas.test/v1/models"
    assert seen[0].headers["Authorization"] == "Bearer server-test-key"


def test_upstream_unreachable_is_reported_not_raised(client, upstream):
    def refuse(request):
        raise httpx2.ConnectError("refused", request=request)

    _seen, answer = upstream
    answer["handler"] = refuse
    response = client.get("/health/upstream")
    assert response.status_code == 200
    assert (response.json()["reachable"], response.json()["status"]) == (False, None)


def test_upstream_check_is_rate_limited(client, upstream, settings):
    settings.RATE_LIMIT_PER_MINUTE = 1
    assert [client.get("/health/upstream").status_code for _ in range(2)] == [200, 429]


def import_settings(env):
    return subprocess.run([sys.executable, "-c", "import config.settings"], env=env, capture_output=True, text=True)


def test_settings_refuse_to_start_without_a_secret_key_outside_debug():
    env = {key: value for key, value in os.environ.items() if key not in {"DJANGO_SECRET_KEY", "DJANGO_DEBUG"}}
    result = import_settings(env)
    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY" in result.stderr


def test_settings_start_in_debug_without_a_secret_key():
    env = {key: value for key, value in os.environ.items() if key != "DJANGO_SECRET_KEY"}
    result = import_settings({**env, "DJANGO_DEBUG": "1"})
    assert result.returncode == 0, result.stderr


def test_settings_refuse_to_start_without_a_model():
    env = {key: value for key, value in os.environ.items() if key != "SOCLAAS_MODEL"}
    result = import_settings(env)
    assert result.returncode != 0
    assert "SOCLAAS_MODEL" in result.stderr
