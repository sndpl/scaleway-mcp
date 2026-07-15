"""Scaleway SDK client factory.

A single :class:`~scaleway_async.Client` is built lazily and reused across
tools. Credentials come from the standard ``scw`` config file
(``~/.config/scw/config.yaml``) with ``SCW_*`` environment variables layered
on top; in a pure-environment deployment (no config file) the env vars are
used directly.
"""

from __future__ import annotations

import os

from scaleway_async import Client

from .config import get_settings

_client: Client | None = None


def _build_client() -> Client:
    settings = get_settings()
    profile = settings.profile or "default"
    config_path = Client.get_default_config_file_path()
    if os.path.exists(config_path):
        return Client.from_config_file_and_env(profile_name=profile)
    return Client.from_env()


def get_client() -> Client:
    """Return the shared Scaleway client, building it on first use."""
    global _client
    if _client is None:
        _client = _build_client()
    return _client


def set_client(client: Client) -> None:
    """Override the shared client (used by tests)."""
    global _client
    _client = client


def reset_client() -> None:
    """Clear the cached client (used by tests)."""
    global _client
    _client = None


def default_region() -> str:
    """Best-effort default region for S3-style endpoints."""
    return get_client().default_region or os.environ.get("SCW_DEFAULT_REGION") or "fr-par"


def get_scw_credentials() -> tuple[str | None, str | None]:
    """Return the (access_key, secret_key) pair from the active client."""
    client = get_client()
    return client.access_key, client.secret_key


def peek_credentials() -> tuple[str | None, str | None]:
    """Return credentials from the already-built client without building one.

    Used by error redaction, which must never trigger client construction.
    """
    if _client is None:
        return None, None
    return getattr(_client, "access_key", None), getattr(_client, "secret_key", None)


def get_mnq_credentials(service: str) -> tuple[str, str]:
    """Return dedicated Messaging & Queuing credentials for a service.

    The SQS/SNS data plane does not use the account API key; it needs a
    credential pair created via the management API (the ``*_create_credentials``
    tools) and provided as ``SCW_{SERVICE}_ACCESS_KEY`` / ``SCW_{SERVICE}_SECRET_KEY``.

    Args:
        service: ``"SQS"`` or ``"SNS"``.
    """
    prefix = service.upper()
    access_key = os.environ.get(f"SCW_{prefix}_ACCESS_KEY")
    secret_key = os.environ.get(f"SCW_{prefix}_SECRET_KEY")
    if not (access_key and secret_key):
        raise ValueError(
            f"Missing {service} credentials. Set SCW_{prefix}_ACCESS_KEY and "
            f"SCW_{prefix}_SECRET_KEY (create them with the {service.lower()} "
            "create_credentials tool; the secret is shown only once)."
        )
    return access_key, secret_key
