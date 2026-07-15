"""Integration tests for the Redis product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import redis_


@dataclass
class FakeCluster:
    id: str = "redis-1"
    name: str = "test-cluster"
    status: str = "ready"
    node_type: str = "RED1-MICRO"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeNodeType:
    name: str = "RED1-MICRO"
    disabled: bool = False


@pytest.fixture
def api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(redis_, "_api", lambda: api)
    return api


async def test_list_clusters(product_client, api):
    api.list_clusters_all.return_value = [
        FakeCluster(id="redis-1"),
        FakeCluster(id="redis-2", name="other"),
    ]
    async with product_client(redis_.product) as client:
        result = await client.call_tool("redis_list_clusters", {"zone": "fr-par-1"})
    assert [row["id"] for row in result.data] == ["redis-1", "redis-2"]
    api.list_clusters_all.assert_awaited_once_with(zone="fr-par-1", name=None, tags=None)


async def test_get_cluster(product_client, api):
    api.get_cluster.return_value = FakeCluster(id="redis-9")
    async with product_client(redis_.product) as client:
        result = await client.call_tool("redis_get_cluster", {"cluster_id": "redis-9"})
    assert result.data["id"] == "redis-9"
    api.get_cluster.assert_awaited_once_with(cluster_id="redis-9", zone=None)


async def test_create_cluster_injects_managed_tag(product_client, api):
    api.create_cluster.return_value = FakeCluster(
        id="redis-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(redis_.product) as client:
        result = await client.call_tool(
            "redis_create_cluster",
            {
                "name": "cache",
                "version": "7.0.5",
                "node_type": "RED1-MICRO",
                "user_name": "admin",
                "password": "hunter2hunter2",
                "tags": ["env=test"],
            },
        )
    assert result.data["id"] == "redis-new"
    kwargs = api.create_cluster.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["project_id"] is None
    assert kwargs["cluster_size"] == 1
    assert kwargs["tls_enabled"] is True


async def test_list_node_types(product_client, api):
    api.list_node_types_all.return_value = [FakeNodeType(name="RED1-MICRO")]
    async with product_client(redis_.product) as client:
        result = await client.call_tool("redis_list_node_types", {"include_disabled": True})
    assert result.data[0]["name"] == "RED1-MICRO"
    api.list_node_types_all.assert_awaited_once_with(zone=None, include_disabled_types=True)


async def test_delete_requires_enable(product_client, api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(redis_.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "redis_delete_cluster" not in names


async def test_delete_managed_cluster(monkeypatch, product_client, api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    api.get_cluster.return_value = FakeCluster(id="redis-1", tags=[MANAGED_TAG])
    async with product_client(redis_.product) as client:
        result = await client.call_tool("redis_delete_cluster", {"cluster_id": "redis-1"})
    assert result.data["deleted"] == "redis-1"
    api.delete_cluster.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    api.get_cluster.return_value = FakeCluster(id="redis-1", tags=["other"])
    async with product_client(redis_.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("redis_delete_cluster", {"cluster_id": "redis-1"})
    api.delete_cluster.assert_not_awaited()
