"""Integration tests for the VPC product (VPCs and Private Networks)."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import vpc


@dataclass
class FakeVpc:
    id: str = "vpc-1"
    name: str = "test-vpc"
    routing_enabled: bool = True
    tags: list[str] = field(default_factory=list)


@dataclass
class FakePrivateNetwork:
    id: str = "pn-1"
    name: str = "test-pn"
    vpc_id: str = "vpc-1"
    tags: list[str] = field(default_factory=list)


@pytest.fixture
def api(monkeypatch):
    fake = AsyncMock()
    monkeypatch.setattr(vpc, "_api", lambda: fake)
    return fake


async def test_list_vpcs(product_client, api):
    api.list_vp_cs_all.return_value = [
        FakeVpc(id="vpc-1"),
        FakeVpc(id="vpc-2", name="other"),
    ]
    async with product_client(vpc.product) as client:
        result = await client.call_tool("vpc_list_vpcs", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["vpc-1", "vpc-2"]
    api.list_vp_cs_all.assert_awaited_once_with(region="fr-par", name=None, tags=None)


async def test_get_vpc(product_client, api):
    api.get_vpc.return_value = FakeVpc(id="vpc-9")
    async with product_client(vpc.product) as client:
        result = await client.call_tool("vpc_get_vpc", {"vpc_id": "vpc-9"})
    assert result.data["id"] == "vpc-9"
    api.get_vpc.assert_awaited_once_with(vpc_id="vpc-9", region=None)


async def test_create_vpc_injects_managed_tag(product_client, api):
    api.create_vpc.return_value = FakeVpc(id="vpc-new", tags=["env=test", MANAGED_TAG])
    async with product_client(vpc.product) as client:
        result = await client.call_tool(
            "vpc_create_vpc",
            {"name": "my-vpc", "tags": ["env=test"]},
        )
    assert result.data["id"] == "vpc-new"
    kwargs = api.create_vpc.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["enable_routing"] is True


async def test_list_private_networks(product_client, api):
    api.list_private_networks_all.return_value = [FakePrivateNetwork(id="pn-1")]
    async with product_client(vpc.product) as client:
        result = await client.call_tool(
            "vpc_list_private_networks", {"vpc_id": "vpc-1"}
        )
    assert result.data[0]["id"] == "pn-1"
    api.list_private_networks_all.assert_awaited_once_with(
        region=None, name=None, tags=None, vpc_id="vpc-1"
    )


async def test_get_private_network(product_client, api):
    api.get_private_network.return_value = FakePrivateNetwork(id="pn-9")
    async with product_client(vpc.product) as client:
        result = await client.call_tool(
            "vpc_get_private_network", {"private_network_id": "pn-9"}
        )
    assert result.data["id"] == "pn-9"
    api.get_private_network.assert_awaited_once_with(private_network_id="pn-9", region=None)


async def test_create_private_network_injects_managed_tag(product_client, api):
    api.create_private_network.return_value = FakePrivateNetwork(
        id="pn-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(vpc.product) as client:
        result = await client.call_tool(
            "vpc_create_private_network",
            {"name": "my-pn", "tags": ["env=test"]},
        )
    assert result.data["id"] == "pn-new"
    kwargs = api.create_private_network.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["default_route_propagation_enabled"] is True


async def test_delete_requires_enable(product_client, api):
    # With deletes disabled, the tools are not even registered.
    async with product_client(vpc.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "vpc_delete_vpc" not in names
    assert "vpc_delete_private_network" not in names


async def test_delete_managed_vpc(monkeypatch, product_client, api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    api.get_vpc.return_value = FakeVpc(id="vpc-1", tags=[MANAGED_TAG])
    async with product_client(vpc.product) as client:
        result = await client.call_tool("vpc_delete_vpc", {"vpc_id": "vpc-1"})
    assert result.data["deleted"] == "vpc-1"
    api.delete_vpc.assert_awaited_once()


async def test_delete_untagged_vpc_blocked(monkeypatch, product_client, api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    api.get_vpc.return_value = FakeVpc(id="vpc-1", tags=["other"])
    async with product_client(vpc.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("vpc_delete_vpc", {"vpc_id": "vpc-1"})
    api.delete_vpc.assert_not_awaited()


async def test_delete_managed_private_network(monkeypatch, product_client, api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    api.get_private_network.return_value = FakePrivateNetwork(id="pn-1", tags=[MANAGED_TAG])
    async with product_client(vpc.product) as client:
        result = await client.call_tool(
            "vpc_delete_private_network", {"private_network_id": "pn-1"}
        )
    assert result.data["deleted"] == "pn-1"
    api.delete_private_network.assert_awaited_once()
