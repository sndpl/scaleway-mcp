"""Integration tests for the Instances product (reference pattern)."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import instances


@dataclass
class FakeServer:
    id: str = "srv-1"
    name: str = "test-server"
    state: str = "running"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeGetResponse:
    server: FakeServer


@dataclass
class FakeCreateResponse:
    server: FakeServer


@dataclass
class FakeActionResponse:
    task: str = "running"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(instances, "_api", lambda: api)
    return api


async def test_list_servers(make_client, fake_api):
    fake_api.list_servers_all.return_value = [
        FakeServer(id="srv-1"),
        FakeServer(id="srv-2", name="other"),
    ]
    async with make_client() as client:
        result = await client.call_tool("instances_list_servers", {"zone": "fr-par-1"})
    assert [row["id"] for row in result.data] == ["srv-1", "srv-2"]
    fake_api.list_servers_all.assert_awaited_once_with(zone="fr-par-1", name=None, tags=None)


async def test_get_server(make_client, fake_api):
    fake_api.get_server.return_value = FakeGetResponse(FakeServer(id="srv-9"))
    async with make_client() as client:
        result = await client.call_tool("instances_get_server", {"server_id": "srv-9"})
    assert result.data["id"] == "srv-9"


async def test_create_server_injects_managed_tag(make_client, fake_api):
    fake_api._create_server.return_value = FakeCreateResponse(
        FakeServer(id="srv-new", tags=["env=test", MANAGED_TAG])
    )
    async with make_client() as client:
        result = await client.call_tool(
            "instances_create_server",
            {"commercial_type": "DEV1-S", "image": "ubuntu_jammy", "tags": ["env=test"]},
        )
    assert result.data["id"] == "srv-new"
    kwargs = fake_api._create_server.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["protected"] is False


async def test_perform_server_action(make_client, fake_api):
    fake_api.server_action.return_value = FakeActionResponse()
    async with make_client() as client:
        result = await client.call_tool(
            "instances_perform_server_action",
            {"server_id": "srv-1", "action": "reboot"},
        )
    assert result.data["task"] == "running"
    # action is converted to the SDK enum
    assert fake_api.server_action.await_args.kwargs["action"].value == "reboot"


async def test_list_images(make_client, fake_api):
    fake_api.list_images_all.return_value = [FakeServer(id="img-1")]
    async with make_client() as client:
        result = await client.call_tool("instances_list_images", {"public": True})
    assert result.data[0]["id"] == "img-1"
    fake_api.list_images_all.assert_awaited_once_with(zone=None, public=True)


async def test_list_volumes(make_client, fake_api):
    fake_api.list_volumes_all.return_value = [FakeServer(id="vol-1")]
    async with make_client() as client:
        result = await client.call_tool("instances_list_volumes", {"zone": "nl-ams-1"})
    assert result.data[0]["id"] == "vol-1"
    fake_api.list_volumes_all.assert_awaited_once_with(zone="nl-ams-1")


async def test_delete_requires_enable(make_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with make_client() as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "instances_delete_server" not in names


async def test_delete_managed_server(monkeypatch, make_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_server.return_value = FakeGetResponse(FakeServer(id="srv-1", tags=[MANAGED_TAG]))
    async with make_client() as client:
        result = await client.call_tool("instances_delete_server", {"server_id": "srv-1"})
    assert result.data["deleted"] == "srv-1"
    fake_api.delete_server.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, make_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_server.return_value = FakeGetResponse(FakeServer(id="srv-1", tags=["other"]))
    async with make_client() as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("instances_delete_server", {"server_id": "srv-1"})
    fake_api.delete_server.assert_not_awaited()
