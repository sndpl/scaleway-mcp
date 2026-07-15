"""Integration tests for the Load Balancers product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import load_balancers


@dataclass
class FakeLb:
    id: str = "lb-1"
    name: str = "test-lb"
    type_: str = "LB-S"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeBackend:
    id: str = "be-1"
    name: str = "test-backend"


@dataclass
class FakeFrontend:
    id: str = "fe-1"
    name: str = "test-frontend"


@dataclass
class FakeIp:
    id: str = "ip-1"
    ip_address: str = "51.15.0.1"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(load_balancers, "_api", lambda: api)
    return api


async def test_list_lbs(product_client, fake_api):
    fake_api.list_lbs_all.return_value = [
        FakeLb(id="lb-1"),
        FakeLb(id="lb-2", name="other"),
    ]
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool("load_balancers_list_lbs", {"zone": "fr-par-1"})
    assert [row["id"] for row in result.data] == ["lb-1", "lb-2"]
    fake_api.list_lbs_all.assert_awaited_once_with(zone="fr-par-1", name=None, tags=None)


async def test_get_lb(product_client, fake_api):
    fake_api.get_lb.return_value = FakeLb(id="lb-9")
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool("load_balancers_get_lb", {"lb_id": "lb-9"})
    assert result.data["id"] == "lb-9"
    fake_api.get_lb.assert_awaited_once_with(lb_id="lb-9", zone=None)


async def test_create_lb_injects_managed_tag(product_client, fake_api):
    fake_api.create_lb.return_value = FakeLb(id="lb-new", tags=["env=test", MANAGED_TAG])
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool(
            "load_balancers_create_lb",
            {"name": "web", "type_": "LB-S", "tags": ["env=test"]},
        )
    assert result.data["id"] == "lb-new"
    kwargs = fake_api.create_lb.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["name"] == "web"
    assert kwargs["type_"] == "LB-S"


async def test_list_backends(product_client, fake_api):
    fake_api.list_backends_all.return_value = [FakeBackend(id="be-1")]
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool("load_balancers_list_backends", {"lb_id": "lb-1"})
    assert result.data[0]["id"] == "be-1"
    fake_api.list_backends_all.assert_awaited_once_with(lb_id="lb-1", zone=None)


async def test_list_frontends(product_client, fake_api):
    fake_api.list_frontends_all.return_value = [FakeFrontend(id="fe-1")]
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool("load_balancers_list_frontends", {"lb_id": "lb-1"})
    assert result.data[0]["id"] == "fe-1"
    fake_api.list_frontends_all.assert_awaited_once_with(lb_id="lb-1", zone=None)


async def test_list_ips(product_client, fake_api):
    fake_api.list_i_ps_all.return_value = [FakeIp(id="ip-1")]
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool("load_balancers_list_ips", {"zone": "nl-ams-1"})
    assert result.data[0]["id"] == "ip-1"
    fake_api.list_i_ps_all.assert_awaited_once_with(zone="nl-ams-1")


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(load_balancers.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "load_balancers_delete_lb" not in names


async def test_delete_managed_lb(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_lb.return_value = FakeLb(id="lb-1", tags=[MANAGED_TAG])
    async with product_client(load_balancers.product) as client:
        result = await client.call_tool("load_balancers_delete_lb", {"lb_id": "lb-1"})
    assert result.data["deleted"] == "lb-1"
    fake_api.delete_lb.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_lb.return_value = FakeLb(id="lb-1", tags=["other"])
    async with product_client(load_balancers.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("load_balancers_delete_lb", {"lb_id": "lb-1"})
    fake_api.delete_lb.assert_not_awaited()
