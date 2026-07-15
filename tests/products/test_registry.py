"""Integration tests for the Container Registry product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import registry_


@dataclass
class FakeNamespace:
    id: str = "ns-1"
    name: str = "test-namespace"
    description: str = ""
    is_public: bool = False
    status: str = "ready"


@dataclass
class FakeImage:
    id: str = "img-1"
    name: str = "test-image"
    namespace_id: str = "ns-1"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeTag:
    id: str = "tag-1"
    name: str = "latest"
    image_id: str = "img-1"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(registry_, "_api", lambda: api)
    return api


async def test_list_namespaces(product_client, fake_api):
    fake_api.list_namespaces_all.return_value = [
        FakeNamespace(id="ns-1"),
        FakeNamespace(id="ns-2", name="other"),
    ]
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_list_namespaces", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["ns-1", "ns-2"]
    fake_api.list_namespaces_all.assert_awaited_once_with(region="fr-par", name=None)


async def test_get_namespace(product_client, fake_api):
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-9")
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_get_namespace", {"namespace_id": "ns-9"})
    assert result.data["id"] == "ns-9"
    fake_api.get_namespace.assert_awaited_once_with(namespace_id="ns-9", region=None)


async def test_create_namespace(product_client, fake_api):
    fake_api.create_namespace.return_value = FakeNamespace(id="ns-new", name="my-ns")
    async with product_client(registry_.product) as client:
        result = await client.call_tool(
            "registry_create_namespace",
            {"name": "my-ns", "description": "hello", "is_public": True},
        )
    assert result.data["id"] == "ns-new"
    kwargs = fake_api.create_namespace.await_args.kwargs
    assert kwargs["name"] == "my-ns"
    assert kwargs["description"] == "hello"
    assert kwargs["is_public"] is True
    assert kwargs["project_id"] is None
    # The Registry API has no resource tags, so no managed tag is applied.
    assert "tags" not in kwargs


async def test_list_images(product_client, fake_api):
    fake_api.list_images_all.return_value = [FakeImage(id="img-1")]
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_list_images", {"namespace_id": "ns-1"})
    assert result.data[0]["id"] == "img-1"
    fake_api.list_images_all.assert_awaited_once_with(
        namespace_id="ns-1", region=None, name=None
    )


async def test_get_image(product_client, fake_api):
    fake_api.get_image.return_value = FakeImage(id="img-9")
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_get_image", {"image_id": "img-9"})
    assert result.data["id"] == "img-9"
    fake_api.get_image.assert_awaited_once_with(image_id="img-9", region=None)


async def test_list_tags(product_client, fake_api):
    fake_api.list_tags_all.return_value = [FakeTag(id="tag-1"), FakeTag(id="tag-2", name="v1")]
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_list_tags", {"image_id": "img-1"})
    assert [row["id"] for row in result.data] == ["tag-1", "tag-2"]
    fake_api.list_tags_all.assert_awaited_once_with(image_id="img-1", region=None, name=None)


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the destructive tools are not registered.
    async with product_client(registry_.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "registry_delete_namespace" not in names
    assert "registry_delete_image" not in names


async def test_delete_image_requires_untagged_override(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    # Registry images carry no resource tags, so deletion is refused without the override,
    # even for an image whose Docker tags happen to include the managed marker.
    fake_api.get_image.return_value = FakeImage(id="img-1", tags=[MANAGED_TAG])
    async with product_client(registry_.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("registry_delete_image", {"image_id": "img-1"})
    fake_api.delete_image.assert_not_awaited()


async def test_delete_image_with_untagged_override(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    fake_api.get_image.return_value = FakeImage(id="img-1")
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_delete_image", {"image_id": "img-1"})
    assert result.data["deleted"] == "img-1"
    fake_api.delete_image.assert_awaited_once_with(image_id="img-1", region=None)


async def test_delete_namespace_requires_untagged_override(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-1")
    # Namespaces carry no tags, so deletion is refused without the override.
    async with product_client(registry_.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("registry_delete_namespace", {"namespace_id": "ns-1"})
    fake_api.delete_namespace.assert_not_awaited()


async def test_delete_namespace_with_untagged_override(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-1")
    async with product_client(registry_.product) as client:
        result = await client.call_tool("registry_delete_namespace", {"namespace_id": "ns-1"})
    assert result.data["deleted"] == "ns-1"
    fake_api.delete_namespace.assert_awaited_once_with(namespace_id="ns-1", region=None)
