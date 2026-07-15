"""Integration tests for the Managed Databases (RDB) product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import databases


@dataclass
class FakeInstance:
    id: str = "rdb-1"
    name: str = "test-db"
    status: str = "ready"
    engine: str = "PostgreSQL-15"
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeDatabase:
    name: str = "main"
    owner: str = "admin"
    managed: bool = True
    size: int = 1024


@dataclass
class FakeUser:
    name: str = "admin"
    is_admin: bool = True


@dataclass
class FakeBackup:
    id: str = "bkp-1"
    database_name: str = "main"
    status: str = "ready"


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(databases, "_api", lambda: api)
    return api


async def test_list_instances(product_client, fake_api):
    fake_api.list_instances_all.return_value = [
        FakeInstance(id="rdb-1"),
        FakeInstance(id="rdb-2", name="other"),
    ]
    async with product_client(databases.product) as client:
        result = await client.call_tool("databases_list_instances", {"region": "fr-par"})
    assert [row["id"] for row in result.data] == ["rdb-1", "rdb-2"]
    fake_api.list_instances_all.assert_awaited_once_with(region="fr-par", name=None, tags=None)


async def test_get_instance(product_client, fake_api):
    fake_api.get_instance.return_value = FakeInstance(id="rdb-9")
    async with product_client(databases.product) as client:
        result = await client.call_tool("databases_get_instance", {"instance_id": "rdb-9"})
    assert result.data["id"] == "rdb-9"


async def test_create_instance_injects_managed_tag(product_client, fake_api):
    fake_api.create_instance.return_value = FakeInstance(
        id="rdb-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(databases.product) as client:
        result = await client.call_tool(
            "databases_create_instance",
            {
                "engine": "PostgreSQL-15",
                "user_name": "admin",
                "password": "s3cret-passw0rd",
                "node_type": "DB-DEV-S",
                "tags": ["env=test"],
            },
        )
    assert result.data["id"] == "rdb-new"
    kwargs = fake_api.create_instance.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["disable_backup"] is False


async def test_list_databases(product_client, fake_api):
    fake_api.list_databases_all.return_value = [FakeDatabase(name="main")]
    async with product_client(databases.product) as client:
        result = await client.call_tool(
            "databases_list_databases", {"instance_id": "rdb-1"}
        )
    assert result.data[0]["name"] == "main"
    fake_api.list_databases_all.assert_awaited_once_with(instance_id="rdb-1", region=None)


async def test_list_users(product_client, fake_api):
    fake_api.list_users_all.return_value = [FakeUser(name="admin")]
    async with product_client(databases.product) as client:
        result = await client.call_tool("databases_list_users", {"instance_id": "rdb-1"})
    assert result.data[0]["name"] == "admin"
    fake_api.list_users_all.assert_awaited_once_with(instance_id="rdb-1", region=None)


async def test_create_backup(product_client, fake_api):
    fake_api.create_database_backup.return_value = FakeBackup(id="bkp-9")
    async with product_client(databases.product) as client:
        result = await client.call_tool(
            "databases_create_backup",
            {"instance_id": "rdb-1", "database_name": "main"},
        )
    assert result.data["id"] == "bkp-9"
    fake_api.create_database_backup.assert_awaited_once_with(
        instance_id="rdb-1", database_name="main", name=None, region=None
    )


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(databases.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "databases_delete_instance" not in names


async def test_delete_managed_instance(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_instance.return_value = FakeInstance(id="rdb-1", tags=[MANAGED_TAG])
    async with product_client(databases.product) as client:
        result = await client.call_tool(
            "databases_delete_instance", {"instance_id": "rdb-1"}
        )
    assert result.data["deleted"] == "rdb-1"
    fake_api.delete_instance.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_instance.return_value = FakeInstance(id="rdb-1", tags=["other"])
    async with product_client(databases.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("databases_delete_instance", {"instance_id": "rdb-1"})
    fake_api.delete_instance.assert_not_awaited()
