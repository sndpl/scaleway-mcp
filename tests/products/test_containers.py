"""Integration tests for the Serverless Containers product.

The container product is not in the global registry, so these tests mount it in
isolation via the ``product_client`` fixture from ``conftest.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import containers


@dataclass
class FakeNamespace:
    id: str = "ns-1"
    name: str = "test-namespace"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeContainer:
    id: str = "ctr-1"
    name: str = "test-container"
    namespace_id: str = "ns-1"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(containers, "_api", lambda: api)
    return api


async def test_list_namespaces(product_client, fake_api):
    fake_api.list_namespaces_all.return_value = [
        FakeNamespace(id="ns-1"),
        FakeNamespace(id="ns-2", name="other"),
    ]
    async with product_client(containers.product) as client:
        result = await client.call_tool("containers_list_namespaces", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["ns-1", "ns-2"]
    fake_api.list_namespaces_all.assert_awaited_once_with(region="fr-par", name=None)


async def test_get_namespace(product_client, fake_api):
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-9")
    async with product_client(containers.product) as client:
        result = await client.call_tool("containers_get_namespace", {"namespace_id": "ns-9"})
    assert result.data["id"] == "ns-9"


async def test_create_namespace_injects_managed_tag(product_client, fake_api):
    fake_api.create_namespace.return_value = FakeNamespace(
        id="ns-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(containers.product) as client:
        result = await client.call_tool(
            "containers_create_namespace",
            {"name": "demo", "tags": ["env=test"]},
        )
    assert result.data["id"] == "ns-new"
    kwargs = fake_api.create_namespace.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]


async def test_list_containers(product_client, fake_api):
    fake_api.list_containers_all.return_value = [FakeContainer(id="ctr-1")]
    async with product_client(containers.product) as client:
        result = await client.call_tool(
            "containers_list_containers", {"namespace_id": "ns-1"}
        )
    assert result.data[0]["id"] == "ctr-1"
    fake_api.list_containers_all.assert_awaited_once_with(
        namespace_id="ns-1", region=None, name=None
    )


async def test_get_container(product_client, fake_api):
    fake_api.get_container.return_value = FakeContainer(id="ctr-9")
    async with product_client(containers.product) as client:
        result = await client.call_tool("containers_get_container", {"container_id": "ctr-9"})
    assert result.data["id"] == "ctr-9"


async def test_create_container_injects_managed_tag(product_client, fake_api):
    fake_api.create_container.return_value = FakeContainer(
        id="ctr-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(containers.product) as client:
        result = await client.call_tool(
            "containers_create_container",
            {"namespace_id": "ns-1", "name": "app", "tags": ["env=test"]},
        )
    assert result.data["id"] == "ctr-new"
    kwargs = fake_api.create_container.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]


async def test_deploy_container(product_client, fake_api):
    fake_api.deploy_container.return_value = FakeContainer(id="ctr-1", status="pending")
    async with product_client(containers.product) as client:
        result = await client.call_tool(
            "containers_deploy_container", {"container_id": "ctr-1"}
        )
    assert result.data["status"] == "pending"
    fake_api.deploy_container.assert_awaited_once_with(container_id="ctr-1", region=None)


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the destructive tools are not registered.
    async with product_client(containers.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "containers_delete_container" not in names
    assert "containers_delete_namespace" not in names


async def test_delete_managed_container(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_container.return_value = FakeContainer(id="ctr-1", tags=[MANAGED_TAG])
    async with product_client(containers.product) as client:
        result = await client.call_tool(
            "containers_delete_container", {"container_id": "ctr-1"}
        )
    assert result.data["deleted"] == "ctr-1"
    fake_api.delete_container.assert_awaited_once()


async def test_delete_container_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_container.return_value = FakeContainer(id="ctr-1", tags=["other"])
    async with product_client(containers.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("containers_delete_container", {"container_id": "ctr-1"})
    fake_api.delete_container.assert_not_awaited()


async def test_delete_managed_namespace(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-1", tags=[MANAGED_TAG])
    async with product_client(containers.product) as client:
        result = await client.call_tool(
            "containers_delete_namespace", {"namespace_id": "ns-1"}
        )
    assert result.data["deleted"] == "ns-1"
    fake_api.delete_namespace.assert_awaited_once()
