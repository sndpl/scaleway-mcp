"""Integration tests for the Serverless Functions product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import functions


@dataclass
class FakeNamespace:
    id: str = "ns-1"
    name: str = "test-namespace"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeFunction:
    id: str = "fn-1"
    name: str = "test-function"
    namespace_id: str = "ns-1"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeRuntime:
    name: str = "python311"
    language: str = "Python"
    version: str = "3.11"


@dataclass
class FakeRuntimesResponse:
    runtimes: list[FakeRuntime]
    total_count: int = 0


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(functions, "_api", lambda: api)
    return api


async def test_list_namespaces(product_client, fake_api):
    fake_api.list_namespaces_all.return_value = [
        FakeNamespace(id="ns-1"),
        FakeNamespace(id="ns-2", name="other"),
    ]
    async with product_client(functions.product) as client:
        result = await client.call_tool("functions_list_namespaces", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["ns-1", "ns-2"]
    fake_api.list_namespaces_all.assert_awaited_once_with(
        region="fr-par", name=None, project_id=None
    )


async def test_get_namespace(product_client, fake_api):
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-9")
    async with product_client(functions.product) as client:
        result = await client.call_tool("functions_get_namespace", {"namespace_id": "ns-9"})
    assert result.data["id"] == "ns-9"


async def test_create_namespace_injects_managed_tag(product_client, fake_api):
    fake_api.create_namespace.return_value = FakeNamespace(
        id="ns-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(functions.product) as client:
        result = await client.call_tool(
            "functions_create_namespace",
            {"name": "my-namespace", "tags": ["env=test"]},
        )
    assert result.data["id"] == "ns-new"
    kwargs = fake_api.create_namespace.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["name"] == "my-namespace"


async def test_list_functions(product_client, fake_api):
    fake_api.list_functions_all.return_value = [FakeFunction(id="fn-1")]
    async with product_client(functions.product) as client:
        result = await client.call_tool(
            "functions_list_functions", {"namespace_id": "ns-1"}
        )
    assert result.data[0]["id"] == "fn-1"
    fake_api.list_functions_all.assert_awaited_once_with(
        namespace_id="ns-1", region=None, name=None
    )


async def test_get_function(product_client, fake_api):
    fake_api.get_function.return_value = FakeFunction(id="fn-9")
    async with product_client(functions.product) as client:
        result = await client.call_tool("functions_get_function", {"function_id": "fn-9"})
    assert result.data["id"] == "fn-9"


async def test_list_runtimes(product_client, fake_api):
    fake_api.list_function_runtimes.return_value = FakeRuntimesResponse(
        runtimes=[FakeRuntime(name="node22"), FakeRuntime(name="python311")]
    )
    async with product_client(functions.product) as client:
        result = await client.call_tool("functions_list_runtimes", {"region": "fr-par"})
    assert [row["name"] for row in result.data] == ["node22", "python311"]
    fake_api.list_function_runtimes.assert_awaited_once_with(region="fr-par")


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the delete tools are not even registered.
    async with product_client(functions.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "functions_delete_function" not in names
    assert "functions_delete_namespace" not in names


async def test_delete_managed_function(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_function.return_value = FakeFunction(id="fn-1", tags=[MANAGED_TAG])
    async with product_client(functions.product) as client:
        result = await client.call_tool("functions_delete_function", {"function_id": "fn-1"})
    assert result.data["deleted"] == "fn-1"
    fake_api.delete_function.assert_awaited_once()


async def test_delete_untagged_function_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_function.return_value = FakeFunction(id="fn-1", tags=["other"])
    async with product_client(functions.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("functions_delete_function", {"function_id": "fn-1"})
    fake_api.delete_function.assert_not_awaited()


async def test_delete_managed_namespace(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_namespace.return_value = FakeNamespace(id="ns-1", tags=[MANAGED_TAG])
    async with product_client(functions.product) as client:
        result = await client.call_tool(
            "functions_delete_namespace", {"namespace_id": "ns-1"}
        )
    assert result.data["deleted"] == "ns-1"
    fake_api.delete_namespace.assert_awaited_once()
