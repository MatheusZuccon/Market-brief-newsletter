from __future__ import annotations

import os
from urllib.parse import urlsplit

from itsdangerous import URLSafeTimedSerializer


TOKEN_MAX_AGE = 365 * 24 * 60 * 60
TOKEN_SALT = "market-brief-unsubscribe-v1"


def _serializer() -> URLSafeTimedSerializer:
    secret = os.environ.get("NEWSLETTER_UNSUBSCRIBE_SECRET")
    if not secret:
        raise RuntimeError("A variável NEWSLETTER_UNSUBSCRIBE_SECRET não foi configurada.")
    return URLSafeTimedSerializer(secret, salt=TOKEN_SALT)


def create_unsubscribe_token(subscriber_id: int) -> str:
    return _serializer().dumps({"subscriber_id": subscriber_id})


def load_unsubscribe_token(token: str) -> int:
    payload = _serializer().loads(token, max_age=TOKEN_MAX_AGE)
    if not isinstance(payload, dict) or type(payload.get("subscriber_id")) is not int:
        raise ValueError("Token de descadastro inválido.")
    return payload["subscriber_id"]


def create_unsubscribe_url(base_url: str, subscriber_id: int) -> str:
    parsed = urlsplit(base_url)
    is_local_http = parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}
    if (
        not parsed.netloc
        or (parsed.scheme != "https" and not is_local_http)
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("NEWSLETTER_BASE_URL deve ser uma URL HTTPS válida.")
    token = create_unsubscribe_token(subscriber_id)
    return f"{base_url.rstrip('/')}/unsubscribe/{token}"
