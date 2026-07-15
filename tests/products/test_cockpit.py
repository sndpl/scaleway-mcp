"""Integration tests for the Cockpit (Observability) product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.products import cockpit


@dataclass
class FakeDataSource:
    id: str = "ds-1"
    name: str = "metrics"
    type_: str = "metrics"


@dataclass
class FakeToken:
    id: str = "tok-1"
    name: str = "test-token"
    secret_key: str | None = None
    scopes: list[str] = field(default_factory=list)


@dataclass
class FakeConfig:
    data_sources_count: int = 3


@dataclass
class FakeGrafanaUser:
    id: int = 7
    login: str = "alice"
    role: str = "editor"


@dataclass
class FakePlan:
    name: str = "free"


@pytest.fixture
def fake_regional(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(cockpit, "_regional", lambda: api)
    return api


@pytest.fixture
def fake_global(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(cockpit, "_global", lambda: api)
    return api


async def test_list_data_sources(product_client, fake_regional):
    fake_regional.list_data_sources_all.return_value = [
        FakeDataSource(id="ds-1"),
        FakeDataSource(id="ds-2", type_="logs"),
    ]
    async with product_client(cockpit.product) as client:
        result = await client.call_tool("cockpit_list_data_sources", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["ds-1", "ds-2"]
    fake_regional.list_data_sources_all.assert_awaited_once_with(
        region="fr-par", project_id=None
    )


async def test_list_tokens(product_client, fake_regional):
    fake_regional.list_tokens_all.return_value = [FakeToken(id="tok-9")]
    async with product_client(cockpit.product) as client:
        result = await client.call_tool("cockpit_list_tokens", {})
    assert result.data[0]["id"] == "tok-9"
    fake_regional.list_tokens_all.assert_awaited_once_with(region=None, project_id=None)


async def test_create_token_converts_scopes(product_client, fake_regional):
    fake_regional.create_token.return_value = FakeToken(id="tok-new", secret_key="s3cr3t")
    async with product_client(cockpit.product) as client:
        result = await client.call_tool(
            "cockpit_create_token",
            {"name": "ci", "token_scopes": ["read_only_metrics", "write_only_logs"]},
        )
    assert result.data["id"] == "tok-new"
    scopes = fake_regional.create_token.await_args.kwargs["token_scopes"]
    assert [scope.value for scope in scopes] == ["read_only_metrics", "write_only_logs"]
    assert fake_regional.create_token.await_args.kwargs["name"] == "ci"


async def test_get_config(product_client, fake_regional):
    fake_regional.get_config.return_value = FakeConfig(data_sources_count=5)
    async with product_client(cockpit.product) as client:
        result = await client.call_tool("cockpit_get_config", {"region": "nl-ams"})
    assert result.data["data_sources_count"] == 5


async def test_list_grafana_users(product_client, fake_global):
    fake_global.list_grafana_users_all.return_value = [FakeGrafanaUser(id=7)]
    async with product_client(cockpit.product) as client:
        result = await client.call_tool("cockpit_list_grafana_users", {})
    assert result.data[0]["id"] == 7
    fake_global.list_grafana_users_all.assert_awaited_once_with(project_id=None)


async def test_get_current_plan(product_client, fake_global):
    fake_global.get_current_plan.return_value = FakePlan(name="premium")
    async with product_client(cockpit.product) as client:
        result = await client.call_tool("cockpit_get_current_plan", {})
    assert result.data["name"] == "premium"


async def test_delete_requires_enable(product_client, fake_regional):
    # With deletes disabled, the tool is not even registered.
    async with product_client(cockpit.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "cockpit_delete_token" not in names


async def test_delete_token_untagged_blocked(monkeypatch, product_client, fake_regional):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(cockpit.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("cockpit_delete_token", {"token_id": "tok-1"})
    fake_regional.delete_token.assert_not_awaited()


async def test_delete_token_allow_untagged(monkeypatch, product_client, fake_regional):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    async with product_client(cockpit.product) as client:
        result = await client.call_tool("cockpit_delete_token", {"token_id": "tok-1"})
    assert result.data["deleted"] == "tok-1"
    fake_regional.delete_token.assert_awaited_once_with(token_id="tok-1", region=None)
