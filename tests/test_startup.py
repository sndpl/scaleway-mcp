"""Tests for startup diagnostics and the main() entry point."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from scaleway_mcp import client as client_mod
from scaleway_mcp import config, server


@dataclass
class _NoCredClient:
    access_key: str | None = None
    secret_key: str | None = None
    default_region: str | None = "fr-par"
    default_zone: str | None = "fr-par-1"


def test_startup_warns_on_missing_credentials(caplog):
    client_mod.set_client(_NoCredClient())
    with caplog.at_level(logging.WARNING, logger="scaleway_mcp"):
        server._run_startup_checks(config.get_settings())
    assert any("credentials not found" in r.message for r in caplog.records)


def test_startup_logs_permission_sets(caplog):
    with caplog.at_level(logging.INFO, logger="scaleway_mcp"):
        server._run_startup_checks(config.get_settings())
    assert any("InstancesFullAccess" in r.message for r in caplog.records)


def test_startup_warns_when_delete_enabled(monkeypatch, caplog):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    with caplog.at_level(logging.WARNING, logger="scaleway_mcp"):
        server._run_startup_checks(config.get_settings())
    assert any("Destructive operations are ENABLED" in r.message for r in caplog.records)


def test_startup_handles_client_build_failure(monkeypatch, caplog):
    def boom():
        raise RuntimeError("no creds")

    # get_scw_credentials is imported inside the function, so patch at the source module
    monkeypatch.setattr("scaleway_mcp.client.get_scw_credentials", boom)
    with caplog.at_level(logging.WARNING, logger="scaleway_mcp"):
        server._run_startup_checks(config.get_settings())
    assert any("Could not initialise" in r.message for r in caplog.records)


def test_main_runs_stdio(monkeypatch):
    calls = {}

    def fake_run(self, *args, **kwargs):
        calls["transport"] = kwargs.get("transport", "stdio")

    monkeypatch.setattr("fastmcp.FastMCP.run", fake_run)
    monkeypatch.setenv("SCW_MCP_SKIP_PERMISSION_CHECK", "1")
    config.reset_settings()
    server.main()
    assert calls["transport"] == "stdio"


def test_main_runs_http(monkeypatch):
    calls = {}

    def fake_run(self, *args, **kwargs):
        calls.update(kwargs)

    monkeypatch.setattr("fastmcp.FastMCP.run", fake_run)
    monkeypatch.setenv("SCW_MCP_TRANSPORT", "http")
    monkeypatch.setenv("SCW_MCP_PORT", "9123")
    monkeypatch.setenv("SCW_MCP_SKIP_PERMISSION_CHECK", "1")
    config.reset_settings()
    server.main()
    assert calls["transport"] == "http"
    assert calls["port"] == 9123
