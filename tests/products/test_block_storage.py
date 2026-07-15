"""Integration tests for the Block Storage product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import block_storage


@dataclass
class FakeVolume:
    id: str = "vol-1"
    name: str = "test-volume"
    size: int = 10_000_000_000
    status: str = "available"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeSnapshot:
    id: str = "snap-1"
    name: str = "test-snapshot"
    status: str = "available"
    tags: list[str] = field(default_factory=list)


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(block_storage, "_api", lambda: api)
    return api


async def test_list_volumes(product_client, fake_api):
    fake_api.list_volumes_all.return_value = [
        FakeVolume(id="vol-1"),
        FakeVolume(id="vol-2", name="other"),
    ]
    async with product_client(block_storage.product) as client:
        result = await client.call_tool("block_storage_list_volumes", {"zone": "fr-par-1"})
    assert [row["id"] for row in result.data] == ["vol-1", "vol-2"]
    fake_api.list_volumes_all.assert_awaited_once_with(
        zone="fr-par-1", name=None, tags=None, include_deleted=False
    )


async def test_get_volume(product_client, fake_api):
    fake_api.get_volume.return_value = FakeVolume(id="vol-9")
    async with product_client(block_storage.product) as client:
        result = await client.call_tool("block_storage_get_volume", {"volume_id": "vol-9"})
    assert result.data["id"] == "vol-9"
    fake_api.get_volume.assert_awaited_once_with(volume_id="vol-9", zone=None)


async def test_create_volume_injects_managed_tag(product_client, fake_api):
    fake_api.create_volume.return_value = FakeVolume(
        id="vol-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(block_storage.product) as client:
        result = await client.call_tool(
            "block_storage_create_volume",
            {"size": 10_000_000_000, "name": "data", "tags": ["env=test"]},
        )
    assert result.data["id"] == "vol-new"
    kwargs = fake_api.create_volume.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["from_empty"].size == 10_000_000_000


async def test_list_snapshots(product_client, fake_api):
    fake_api.list_snapshots_all.return_value = [FakeSnapshot(id="snap-1")]
    async with product_client(block_storage.product) as client:
        result = await client.call_tool(
            "block_storage_list_snapshots", {"volume_id": "vol-1"}
        )
    assert result.data[0]["id"] == "snap-1"
    fake_api.list_snapshots_all.assert_awaited_once_with(
        zone=None, volume_id="vol-1", name=None, tags=None, include_deleted=False
    )


async def test_create_snapshot_injects_managed_tag(product_client, fake_api):
    fake_api.create_snapshot.return_value = FakeSnapshot(
        id="snap-new", tags=[MANAGED_TAG]
    )
    async with product_client(block_storage.product) as client:
        result = await client.call_tool(
            "block_storage_create_snapshot", {"volume_id": "vol-1", "name": "backup"}
        )
    assert result.data["id"] == "snap-new"
    kwargs = fake_api.create_snapshot.await_args.kwargs
    assert kwargs["volume_id"] == "vol-1"
    assert MANAGED_TAG in kwargs["tags"]


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the delete tools are not registered.
    async with product_client(block_storage.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "block_storage_delete_volume" not in names
    assert "block_storage_delete_snapshot" not in names


async def test_delete_managed_volume(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_volume.return_value = FakeVolume(id="vol-1", tags=[MANAGED_TAG])
    async with product_client(block_storage.product) as client:
        result = await client.call_tool("block_storage_delete_volume", {"volume_id": "vol-1"})
    assert result.data["deleted"] == "vol-1"
    fake_api.delete_volume.assert_awaited_once()


async def test_delete_volume_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_volume.return_value = FakeVolume(id="vol-1", tags=["other"])
    async with product_client(block_storage.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("block_storage_delete_volume", {"volume_id": "vol-1"})
    fake_api.delete_volume.assert_not_awaited()


async def test_delete_managed_snapshot(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_snapshot.return_value = FakeSnapshot(id="snap-1", tags=[MANAGED_TAG])
    async with product_client(block_storage.product) as client:
        result = await client.call_tool(
            "block_storage_delete_snapshot", {"snapshot_id": "snap-1"}
        )
    assert result.data["deleted"] == "snap-1"
    fake_api.delete_snapshot.assert_awaited_once()


async def test_delete_snapshot_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_snapshot.return_value = FakeSnapshot(id="snap-1", tags=["other"])
    async with product_client(block_storage.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool(
                "block_storage_delete_snapshot", {"snapshot_id": "snap-1"}
            )
    fake_api.delete_snapshot.assert_not_awaited()
