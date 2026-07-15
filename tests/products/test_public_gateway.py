"""Integration tests for the Public Gateway product."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import public_gateway


@dataclass
class FakeGateway:
    id: str = "gw-1"
    name: str = "test-gateway"
    status: str = "running"
    type_: str = "VPC-GW-S"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeGatewayNetwork:
    id: str = "gwn-1"
    gateway_id: str = "gw-1"


@pytest.fixture
def fake_api(monkeypatch):
    from unittest.mock import AsyncMock

    api = AsyncMock()
    monkeypatch.setattr(public_gateway, "_api", lambda: api)
    return api


async def test_list_gateways(product_client, fake_api):
    fake_api.list_gateways_all.return_value = [
        FakeGateway(id="gw-1"),
        FakeGateway(id="gw-2", name="other"),
    ]
    async with product_client(public_gateway.product) as client:
        result = await client.call_tool("public_gateway_list_gateways", {"zone": "fr-par-1"})
    assert [row["id"] for row in result.data] == ["gw-1", "gw-2"]
    fake_api.list_gateways_all.assert_awaited_once_with(zone="fr-par-1", name=None, tags=None)


async def test_get_gateway(product_client, fake_api):
    fake_api.get_gateway.return_value = FakeGateway(id="gw-9")
    async with product_client(public_gateway.product) as client:
        result = await client.call_tool("public_gateway_get_gateway", {"gateway_id": "gw-9"})
    assert result.data["id"] == "gw-9"
    fake_api.get_gateway.assert_awaited_once_with(gateway_id="gw-9", zone=None)


async def test_create_gateway_injects_managed_tag(product_client, fake_api):
    fake_api.create_gateway.return_value = FakeGateway(
        id="gw-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(public_gateway.product) as client:
        result = await client.call_tool(
            "public_gateway_create_gateway",
            {"type_": "VPC-GW-S", "tags": ["env=test"]},
        )
    assert result.data["id"] == "gw-new"
    kwargs = fake_api.create_gateway.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["type_"] == "VPC-GW-S"
    assert kwargs["enable_smtp"] is False
    assert kwargs["enable_bastion"] is False


async def test_list_gateway_networks(product_client, fake_api):
    fake_api.list_gateway_networks_all.return_value = [FakeGatewayNetwork(id="gwn-1")]
    async with product_client(public_gateway.product) as client:
        result = await client.call_tool(
            "public_gateway_list_gateway_networks", {"zone": "nl-ams-1"}
        )
    assert result.data[0]["id"] == "gwn-1"
    fake_api.list_gateway_networks_all.assert_awaited_once_with(zone="nl-ams-1")


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(public_gateway.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "public_gateway_delete_gateway" not in names


async def test_delete_managed_gateway(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_gateway.return_value = FakeGateway(id="gw-1", tags=[MANAGED_TAG])
    async with product_client(public_gateway.product) as client:
        result = await client.call_tool("public_gateway_delete_gateway", {"gateway_id": "gw-1"})
    assert result.data["deleted"] == "gw-1"
    fake_api.delete_gateway.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_gateway.return_value = FakeGateway(id="gw-1", tags=["other"])
    async with product_client(public_gateway.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("public_gateway_delete_gateway", {"gateway_id": "gw-1"})
    fake_api.delete_gateway.assert_not_awaited()
