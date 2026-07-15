"""Integration tests for the Elastic Metal (Bare Metal) product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import baremetal


@dataclass
class FakeServer:
    id: str = "srv-1"
    name: str = "test-server"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeOffer:
    id: str = "offer-1"
    name: str = "EM-A210R-SATA"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(baremetal, "_api", lambda: api)
    return api


async def test_list_servers(product_client, fake_api):
    fake_api.list_servers_all.return_value = [
        FakeServer(id="srv-1"),
        FakeServer(id="srv-2", name="other"),
    ]
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_list_servers", {"zone": "fr-par-1"})
    assert [row["id"] for row in result.data] == ["srv-1", "srv-2"]
    fake_api.list_servers_all.assert_awaited_once_with(zone="fr-par-1", name=None, tags=None)


async def test_get_server(product_client, fake_api):
    fake_api.get_server.return_value = FakeServer(id="srv-9")
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_get_server", {"server_id": "srv-9"})
    assert result.data["id"] == "srv-9"


async def test_list_offers(product_client, fake_api):
    fake_api.list_offers_all.return_value = [FakeOffer(id="offer-42")]
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_list_offers", {"name": "EM-A"})
    assert result.data[0]["id"] == "offer-42"
    fake_api.list_offers_all.assert_awaited_once_with(zone=None, name="EM-A")


async def test_create_server_injects_managed_tag(product_client, fake_api):
    fake_api.create_server.return_value = FakeServer(
        id="srv-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(baremetal.product) as client:
        result = await client.call_tool(
            "baremetal_create_server",
            {"offer_id": "offer-1", "name": "metal-1", "tags": ["env=test"]},
        )
    assert result.data["id"] == "srv-new"
    kwargs = fake_api.create_server.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["protected"] is False


async def test_start_server(product_client, fake_api):
    fake_api.start_server.return_value = FakeServer(id="srv-1", status="starting")
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_start_server", {"server_id": "srv-1"})
    assert result.data["status"] == "starting"
    fake_api.start_server.assert_awaited_once_with(server_id="srv-1", zone=None)


async def test_stop_server(product_client, fake_api):
    fake_api.stop_server.return_value = FakeServer(id="srv-1", status="stopping")
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_stop_server", {"server_id": "srv-1"})
    assert result.data["status"] == "stopping"
    fake_api.stop_server.assert_awaited_once_with(server_id="srv-1", zone=None)


async def test_reboot_server(product_client, fake_api):
    fake_api.reboot_server.return_value = FakeServer(id="srv-1", status="rebooting")
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_reboot_server", {"server_id": "srv-1"})
    assert result.data["status"] == "rebooting"
    fake_api.reboot_server.assert_awaited_once_with(server_id="srv-1", zone=None)


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(baremetal.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "baremetal_delete_server" not in names


async def test_delete_managed_server(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_server.return_value = FakeServer(id="srv-1", tags=[MANAGED_TAG])
    async with product_client(baremetal.product) as client:
        result = await client.call_tool("baremetal_delete_server", {"server_id": "srv-1"})
    assert result.data["deleted"] == "srv-1"
    fake_api.delete_server.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_server.return_value = FakeServer(id="srv-1", tags=["other"])
    async with product_client(baremetal.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("baremetal_delete_server", {"server_id": "srv-1"})
    fake_api.delete_server.assert_not_awaited()
