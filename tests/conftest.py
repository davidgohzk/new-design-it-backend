import pytest
from django.core.cache import cache

from design_it.llm import client as llm_client
from tests.fakes import FakeClient, FakeState


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    cache.clear()


@pytest.fixture
def fake(monkeypatch):
    state = FakeState()
    monkeypatch.setattr(llm_client, "_client", lambda: FakeClient(state, "server-test-key"))
    return state
