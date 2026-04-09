from __future__ import annotations

import sys
from dataclasses import dataclass

from kiteconnect import KiteConnect

from .config import AgentSettings


@dataclass(frozen=True)
class AuthResult:
    access_token: str
    public_token: str | None = None
    user_id: str | None = None


def ensure_access_token(settings: AgentSettings, *, force: bool = False) -> AuthResult:
    """
    Ensures we have an access_token.

    - If `KITE_ACCESS_TOKEN` is set, uses it.
    - Otherwise performs interactive login:
        - prints login URL
        - asks for request_token pasted from redirect URL
        - exchanges it using api_secret

    Note: Zerodha does not support fully headless login via API; user interaction is required.
    """
    token = (settings.kite_access_token or "").strip()
    if token and not force:
        return AuthResult(access_token=token)

    api_secret = (settings.kite_api_secret or "").strip()
    if not api_secret:
        raise ValueError(
            "KITE_ACCESS_TOKEN is empty. Set KITE_API_SECRET to generate access_token at runtime."
        )

    kite = KiteConnect(api_key=settings.kite_api_key)
    print(f"[AUTH] Open this URL and login: {kite.login_url()}", file=sys.stderr)
    request_token = input("[AUTH] Paste request_token from redirect URL: ").strip()
    if not request_token:
        raise ValueError("request_token is empty")

    data = kite.generate_session(request_token, api_secret=api_secret)
    access_token = (data.get("access_token") or "").strip()
    if not access_token:
        raise RuntimeError("Failed to obtain access_token from generate_session() response")

    return AuthResult(
        access_token=access_token,
        public_token=(data.get("public_token") or None),
        user_id=(data.get("user_id") or None),
    )
