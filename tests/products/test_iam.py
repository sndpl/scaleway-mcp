"""Integration tests for the IAM product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.products import iam


@dataclass
class FakeUser:
    id: str = "user-1"
    email: str = "user@example.com"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeApplication:
    id: str = "app-1"
    name: str = "test-app"
    description: str = "desc"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeApiKey:
    access_key: str = "SCWXXXXXXXXXXXXXXXXX"
    secret_key: str = "00000000-0000-0000-0000-000000000000"
    application_id: str | None = "app-1"


@dataclass
class FakeSshKey:
    id: str = "ssh-1"
    name: str = "laptop"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(iam, "_api", lambda: api)
    return api


async def test_list_users(product_client, fake_api):
    fake_api.list_users_all.return_value = [
        FakeUser(id="user-1"),
        FakeUser(id="user-2", email="two@example.com"),
    ]
    async with product_client(iam.product) as client:
        result = await client.call_tool("iam_list_users", {"organization_id": "org-1"})
    assert [row["id"] for row in result.data] == ["user-1", "user-2"]
    fake_api.list_users_all.assert_awaited_once_with(organization_id="org-1", tag=None)


async def test_list_applications(product_client, fake_api):
    fake_api.list_applications_all.return_value = [FakeApplication(id="app-9")]
    async with product_client(iam.product) as client:
        result = await client.call_tool("iam_list_applications", {"name": "test-app"})
    assert result.data[0]["id"] == "app-9"
    fake_api.list_applications_all.assert_awaited_once_with(
        organization_id=None, name="test-app", tag=None
    )


async def test_list_ssh_keys(product_client, fake_api):
    fake_api.list_ssh_keys_all.return_value = [FakeSshKey(id="ssh-1")]
    async with product_client(iam.product) as client:
        result = await client.call_tool("iam_list_ssh_keys", {"project_id": "proj-1"})
    assert result.data[0]["id"] == "ssh-1"
    fake_api.list_ssh_keys_all.assert_awaited_once_with(
        organization_id=None, name=None, project_id="proj-1"
    )


async def test_create_application_no_managed_tag(product_client, fake_api):
    # IAM resources are not tagged by this server: tags pass through verbatim.
    fake_api.create_application.return_value = FakeApplication(id="app-new", tags=["team=core"])
    async with product_client(iam.product) as client:
        result = await client.call_tool(
            "iam_create_application",
            {"description": "svc account", "name": "svc", "tags": ["team=core"]},
        )
    assert result.data["id"] == "app-new"
    kwargs = fake_api.create_application.await_args.kwargs
    assert kwargs["tags"] == ["team=core"]
    assert "created_by=scaleway-mcp" not in (kwargs["tags"] or [])
    assert kwargs["description"] == "svc account"


async def test_create_api_key(product_client, fake_api):
    fake_api.create_api_key.return_value = FakeApiKey(access_key="SCWNEWKEY")
    async with product_client(iam.product) as client:
        result = await client.call_tool(
            "iam_create_api_key",
            {"description": "ci key", "application_id": "app-1"},
        )
    assert result.data["access_key"] == "SCWNEWKEY"
    kwargs = fake_api.create_api_key.await_args.kwargs
    assert kwargs["application_id"] == "app-1"
    assert kwargs["description"] == "ci key"


async def test_delete_hidden_when_disabled(product_client, fake_api):
    # With deletes disabled, the destructive tools are not registered.
    async with product_client(iam.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "iam_delete_application" not in names
    assert "iam_delete_api_key" not in names


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    # Deletes enabled, but untagged override is not: refused (IAM has no tags).
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(iam.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("iam_delete_application", {"application_id": "app-1"})
    fake_api.delete_application.assert_not_awaited()


async def test_delete_application_allowed_when_untagged_override(
    monkeypatch, product_client, fake_api
):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    async with product_client(iam.product) as client:
        result = await client.call_tool("iam_delete_application", {"application_id": "app-1"})
    assert result.data["deleted"] == "app-1"
    fake_api.delete_application.assert_awaited_once_with(application_id="app-1")


async def test_delete_api_key_allowed_when_untagged_override(
    monkeypatch, product_client, fake_api
):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    async with product_client(iam.product) as client:
        result = await client.call_tool("iam_delete_api_key", {"access_key": "SCWKEY"})
    assert result.data["deleted"] == "SCWKEY"
    fake_api.delete_api_key.assert_awaited_once_with(access_key="SCWKEY")
