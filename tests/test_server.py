"""Tests for server assembly: meta tool, product filtering, delete gating."""

from __future__ import annotations

import pytest

from scaleway_mcp import config


async def _tool_names(make_client):
    async with make_client() as client:
        return {tool.name for tool in await client.list_tools()}


async def test_meta_tool_lists_products(make_client):
    async with make_client() as client:
        result = await client.call_tool("scaleway_list_products", {})
        keys = {row["key"] for row in result.data}
        assert "instance" in keys


async def test_delete_tool_hidden_by_default(make_client):
    names = await _tool_names(make_client)
    assert "instances_list_servers" in names
    assert "instances_delete_server" not in names


async def test_delete_tool_present_when_enabled(monkeypatch, make_client):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    names = await _tool_names(make_client)
    assert "instances_delete_server" in names


async def test_delete_gate_is_idempotent(monkeypatch, make_client):
    # Enable, then disable again in a second build: the delete tool must vanish.
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    assert "instances_delete_server" in await _tool_names(make_client)

    monkeypatch.setenv("SCW_ENABLE_DELETE", "false")
    config.reset_settings()
    assert "instances_delete_server" not in await _tool_names(make_client)


async def test_allowlist_filters_products(monkeypatch, make_client):
    monkeypatch.setenv("SCW_ENABLED_PRODUCTS", "vpc")  # instance not enabled
    config.reset_settings()
    names = await _tool_names(make_client)
    assert not any(name.startswith("instances_") for name in names)
    assert "scaleway_list_products" in names


@pytest.mark.parametrize("enabled", ["instance", "Instance"])
async def test_allowlist_case_insensitive(monkeypatch, make_client, enabled):
    monkeypatch.setenv("SCW_ENABLED_PRODUCTS", enabled)
    config.reset_settings()
    names = await _tool_names(make_client)
    assert "instances_list_servers" in names
