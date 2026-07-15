"""Tests for the client factory."""

from __future__ import annotations

import pytest

from scaleway_mcp import client as client_mod
from scaleway_mcp.client import (
    default_region,
    get_client,
    get_mnq_credentials,
    get_scw_credentials,
    reset_client,
    set_client,
)


def test_set_and_get_client():
    sentinel = object()
    set_client(sentinel)  # type: ignore[arg-type]
    assert get_client() is sentinel


def test_credentials_and_region_from_client():
    # conftest installs a DummyClient
    access, secret = get_scw_credentials()
    assert access == "SCWTESTACCESSKEY0"
    assert secret == "00000000-0000-0000-0000-000000000000"
    assert default_region() == "fr-par"


def test_build_client_uses_env_when_no_config_file(monkeypatch):
    from scaleway_async import Client

    sentinel = object()
    monkeypatch.setattr(
        Client, "get_default_config_file_path", staticmethod(lambda: "/no/such/file")
    )
    monkeypatch.setattr(Client, "from_env", staticmethod(lambda: sentinel))
    reset_client()
    assert get_client() is sentinel


def test_build_client_uses_config_file_when_present(monkeypatch, tmp_path):
    from scaleway_async import Client

    sentinel = object()
    cfg = tmp_path / "config.yaml"
    cfg.write_text("profiles: {}\n")
    monkeypatch.setattr(Client, "get_default_config_file_path", staticmethod(lambda: str(cfg)))
    monkeypatch.setattr(
        Client, "from_config_file_and_env", staticmethod(lambda profile_name="default": sentinel)
    )
    reset_client()
    assert get_client() is sentinel


def test_reset_client(monkeypatch):
    set_client(object())  # type: ignore[arg-type]
    reset_client()
    assert client_mod._client is None


def test_get_mnq_credentials_from_env(monkeypatch):
    monkeypatch.setenv("SCW_SQS_ACCESS_KEY", "sqs-access")
    monkeypatch.setenv("SCW_SQS_SECRET_KEY", "sqs-secret")
    assert get_mnq_credentials("SQS") == ("sqs-access", "sqs-secret")


def test_get_mnq_credentials_missing_raises():
    with pytest.raises(ValueError, match="Missing SNS credentials"):
        get_mnq_credentials("SNS")
