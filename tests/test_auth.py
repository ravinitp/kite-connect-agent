import builtins

import pytest

from personal_agent.auth import ensure_access_token
from personal_agent.config import AgentSettings


class DummyKite:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def login_url(self) -> str:
        return "http://example.local/login"

    def generate_session(self, request_token: str, api_secret: str):
        assert request_token == "REQ"
        assert api_secret == "SECRET"
        return {"access_token": "AT", "public_token": "PT", "user_id": "U"}


def test_auth_uses_existing_access_token(monkeypatch):
    # If token exists and force=False, no interactive flow should run.
    monkeypatch.setattr("personal_agent.auth.KiteConnect", DummyKite)
    s = AgentSettings(kite_api_key="KEY", kite_access_token="EXISTING", kite_api_secret="")
    r = ensure_access_token(s)
    assert r.access_token == "EXISTING"


def test_auth_missing_secret_errors():
    s = AgentSettings(kite_api_key="KEY", kite_access_token="", kite_api_secret="")
    with pytest.raises(ValueError):
        ensure_access_token(s)


def test_auth_force_prompts_and_generates(monkeypatch):
    monkeypatch.setattr("personal_agent.auth.KiteConnect", DummyKite)
    monkeypatch.setattr(builtins, "input", lambda _: "REQ")
    s = AgentSettings(kite_api_key="KEY", kite_access_token="EXISTING", kite_api_secret="SECRET")
    r = ensure_access_token(s, force=True)
    assert r.access_token == "AT"

