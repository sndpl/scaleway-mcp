"""Tests for tool error wrapping and secret redaction."""

from __future__ import annotations

import pytest
import requests
from fastmcp.exceptions import ToolError
from scaleway_core.api import ScalewayException

from scaleway_mcp.errors import redact, scaleway_tool


def _scaleway_exception(status: int = 403, body: bytes = b'{"message":"forbidden"}'):
    response = requests.models.Response()
    response.status_code = status
    response._content = body
    response.headers["Content-Type"] = "application/json"
    return ScalewayException(response)


async def test_wraps_scaleway_exception():
    @scaleway_tool
    async def boom():
        raise _scaleway_exception()

    with pytest.raises(ToolError, match="Scaleway API error"):
        await boom()


async def test_wraps_value_error():
    @scaleway_tool
    async def boom():
        raise ValueError("bad zone")

    with pytest.raises(ToolError, match="Invalid request: bad zone"):
        await boom()


async def test_passes_tool_error_through():
    @scaleway_tool
    async def boom():
        raise ToolError("guardrail message")

    with pytest.raises(ToolError, match="guardrail message"):
        await boom()


async def test_returns_value_on_success():
    @scaleway_tool
    async def ok():
        return 123

    assert await ok() == 123


def test_redact_hides_secret(monkeypatch):
    monkeypatch.setenv("SCW_SECRET_KEY", "super-secret-uuid")
    assert redact("leaked super-secret-uuid here") == "leaked *** here"


async def test_redact_uses_live_client_credentials():
    # conftest installs a DummyClient with this secret; no SCW_* env var is set,
    # exercising the config-file/profile auth path.
    secret = "00000000-0000-0000-0000-000000000000"

    @scaleway_tool
    async def boom():
        raise ValueError(f"request failed with token {secret}")

    with pytest.raises(ToolError) as excinfo:
        await boom()
    assert secret not in str(excinfo.value)
    assert "***" in str(excinfo.value)


async def test_redact_applied_in_wrapper(monkeypatch):
    monkeypatch.setenv("SCW_SECRET_KEY", "leaky-key")

    @scaleway_tool
    async def boom():
        raise ValueError("token leaky-key exposed")

    with pytest.raises(ToolError) as excinfo:
        await boom()
    assert "leaky-key" not in str(excinfo.value)
    assert "***" in str(excinfo.value)
