"""Integration tests for the Secret Manager product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import secrets


@dataclass
class FakeSecret:
    id: str = "scr-1"
    name: str = "test-secret"
    status: str = "ready"
    tags: list[str] = field(default_factory=list)
    version_count: int = 1


@dataclass
class FakeSecretVersion:
    revision: int = 1
    secret_id: str = "scr-1"
    status: str = "enabled"
    latest: bool = True


@dataclass
class FakeAccessResponse:
    secret_id: str = "scr-1"
    revision: int = 1
    data: str = "c2VjcmV0"  # base64 of "secret"
    type_: str = "opaque"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(secrets, "_api", lambda: api)
    return api


async def test_list_secrets(product_client, fake_api):
    fake_api.list_secrets_all.return_value = [
        FakeSecret(id="scr-1"),
        FakeSecret(id="scr-2", name="other"),
    ]
    async with product_client(secrets.product) as client:
        result = await client.call_tool("secrets_list_secrets", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["scr-1", "scr-2"]
    fake_api.list_secrets_all.assert_awaited_once_with(
        region="fr-par", name=None, tags=None, scheduled_for_deletion=False
    )


async def test_get_secret(product_client, fake_api):
    fake_api.get_secret.return_value = FakeSecret(id="scr-9")
    async with product_client(secrets.product) as client:
        result = await client.call_tool("secrets_get_secret", {"secret_id": "scr-9"})
    assert result.data["id"] == "scr-9"


async def test_create_secret_injects_managed_tag(product_client, fake_api):
    fake_api.create_secret.return_value = FakeSecret(
        id="scr-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(secrets.product) as client:
        result = await client.call_tool(
            "secrets_create_secret",
            {"name": "my-secret", "tags": ["env=test"]},
        )
    assert result.data["id"] == "scr-new"
    kwargs = fake_api.create_secret.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["protected"] is False


async def test_list_secret_versions(product_client, fake_api):
    fake_api.list_secret_versions_all.return_value = [
        FakeSecretVersion(revision=1),
        FakeSecretVersion(revision=2, latest=True),
    ]
    async with product_client(secrets.product) as client:
        result = await client.call_tool(
            "secrets_list_secret_versions", {"secret_id": "scr-1"}
        )
    assert [row["revision"] for row in result.data] == [1, 2]
    fake_api.list_secret_versions_all.assert_awaited_once_with(
        secret_id="scr-1", region=None
    )


async def test_access_secret_version(product_client, fake_api):
    fake_api.access_secret_version.return_value = FakeAccessResponse(data="c2VjcmV0")
    async with product_client(secrets.product) as client:
        result = await client.call_tool(
            "secrets_access_secret_version",
            {"secret_id": "scr-1", "revision": "2"},
        )
    assert result.data["data"] == "c2VjcmV0"
    assert fake_api.access_secret_version.await_args.kwargs["revision"] == "2"


async def test_access_secret_version_defaults_to_latest(product_client, fake_api):
    fake_api.access_secret_version.return_value = FakeAccessResponse()
    async with product_client(secrets.product) as client:
        await client.call_tool(
            "secrets_access_secret_version", {"secret_id": "scr-1"}
        )
    assert fake_api.access_secret_version.await_args.kwargs["revision"] == "latest"


async def test_create_secret_version(product_client, fake_api):
    fake_api.create_secret_version.return_value = FakeSecretVersion(revision=2)
    async with product_client(secrets.product) as client:
        result = await client.call_tool(
            "secrets_create_secret_version",
            {"secret_id": "scr-1", "data": "c2VjcmV0"},
        )
    assert result.data["revision"] == 2
    assert fake_api.create_secret_version.await_args.kwargs["data"] == "c2VjcmV0"


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(secrets.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "secrets_delete_secret" not in names


async def test_delete_managed_secret(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_secret.return_value = FakeSecret(id="scr-1", tags=[MANAGED_TAG])
    async with product_client(secrets.product) as client:
        result = await client.call_tool("secrets_delete_secret", {"secret_id": "scr-1"})
    assert result.data["deleted"] == "scr-1"
    fake_api.delete_secret.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_secret.return_value = FakeSecret(id="scr-1", tags=["other"])
    async with product_client(secrets.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("secrets_delete_secret", {"secret_id": "scr-1"})
    fake_api.delete_secret.assert_not_awaited()
