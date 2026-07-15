"""Integration tests for the Kubernetes (Kapsule) product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import kubernetes


@dataclass
class FakeCluster:
    id: str = "k8s-1"
    name: str = "test-cluster"
    status: str = "ready"
    version: str = "1.30.2"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeVersion:
    name: str = "1.30.2"
    label: str = "v1.30.2"


@dataclass
class FakeVersionsResponse:
    versions: list[FakeVersion]


@dataclass
class FakePool:
    id: str = "pool-1"
    name: str = "default"
    node_type: str = "DEV1-M"


@dataclass
class FakeKubeConfig:
    name: str = "kubeconfig-test-cluster.yaml"
    content_type: str = "application/octet-stream"
    content: str = "YXBpVmVyc2lvbjogdjE="


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(kubernetes, "_api", lambda: api)
    return api


async def test_list_clusters(product_client, fake_api):
    fake_api.list_clusters_all.return_value = [
        FakeCluster(id="k8s-1"),
        FakeCluster(id="k8s-2", name="other"),
    ]
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool("kubernetes_list_clusters", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["k8s-1", "k8s-2"]
    fake_api.list_clusters_all.assert_awaited_once_with(region="fr-par", name=None)


async def test_get_cluster(product_client, fake_api):
    fake_api.get_cluster.return_value = FakeCluster(id="k8s-9")
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool("kubernetes_get_cluster", {"cluster_id": "k8s-9"})
    assert result.data["id"] == "k8s-9"


async def test_create_cluster_injects_managed_tag(product_client, fake_api):
    fake_api.create_cluster.return_value = FakeCluster(
        id="k8s-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool(
            "kubernetes_create_cluster",
            {"type_": "kapsule", "version": "1.30.2", "tags": ["env=test"]},
        )
    assert result.data["id"] == "k8s-new"
    kwargs = fake_api.create_cluster.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    # the cni string is converted to the SDK enum
    assert kwargs["cni"].value == "cilium"


async def test_list_cluster_versions(product_client, fake_api):
    fake_api.list_versions.return_value = FakeVersionsResponse(
        [FakeVersion(name="1.30.2"), FakeVersion(name="1.29.6")]
    )
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool("kubernetes_list_cluster_versions", {"region": "fr-par"})
    assert [row["name"] for row in result.data] == ["1.30.2", "1.29.6"]
    fake_api.list_versions.assert_awaited_once_with(region="fr-par")


async def test_list_pools(product_client, fake_api):
    fake_api.list_pools_all.return_value = [FakePool(id="pool-1")]
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool("kubernetes_list_pools", {"cluster_id": "k8s-1"})
    assert result.data[0]["id"] == "pool-1"
    fake_api.list_pools_all.assert_awaited_once_with(cluster_id="k8s-1", region=None, name=None)


async def test_get_cluster_kubeconfig(product_client, fake_api):
    fake_api._get_cluster_kube_config.return_value = FakeKubeConfig()
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool(
            "kubernetes_get_cluster_kubeconfig", {"cluster_id": "k8s-1"}
        )
    assert result.data["content"] == "YXBpVmVyc2lvbjogdjE="
    fake_api._get_cluster_kube_config.assert_awaited_once_with(cluster_id="k8s-1", region=None)


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(kubernetes.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "kubernetes_delete_cluster" not in names


async def test_delete_managed_cluster(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_cluster.return_value = FakeCluster(id="k8s-1", tags=[MANAGED_TAG])
    async with product_client(kubernetes.product) as client:
        result = await client.call_tool("kubernetes_delete_cluster", {"cluster_id": "k8s-1"})
    assert result.data["deleted"] == "k8s-1"
    fake_api.delete_cluster.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_cluster.return_value = FakeCluster(id="k8s-1", tags=["other"])
    async with product_client(kubernetes.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("kubernetes_delete_cluster", {"cluster_id": "k8s-1"})
    fake_api.delete_cluster.assert_not_awaited()
