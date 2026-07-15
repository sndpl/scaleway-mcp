"""Scaleway Managed Databases (RDB: PostgreSQL / MySQL).

Follows the per-resource pattern documented in CONTRIBUTING.md and demonstrated
by :mod:`scaleway_mcp.products.instances`. This is a regional product, so tools
take a ``region`` argument (defaulting to the configured region).
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.rdb.v1 import RdbV1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Managed Databases")


def _api() -> RdbV1API:
    return RdbV1API(get_client())


@server.tool(tags={"rdb", "read"})
@scaleway_tool
async def list_instances(
    region: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List Managed Database instances in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    instances = await _api().list_instances_all(region=region, name=name, tags=tags)
    return serialize_list(instances)


@server.tool(tags={"rdb", "read"})
@scaleway_tool
async def get_instance(instance_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single Managed Database instance by ID.

    Args:
        instance_id: The database instance ID.
        region: Region. Defaults to the configured region.
    """
    instance = await _api().get_instance(instance_id=instance_id, region=region)
    return to_dict(instance)


@server.tool(tags={"rdb", "write"})
@scaleway_tool
async def create_instance(
    engine: str,
    user_name: str,
    password: str,
    node_type: str,
    name: str | None = None,
    is_ha_cluster: bool = False,
    volume_size: int = 5_000_000_000,
    region: str | None = None,
    tags: list[str] | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Create a Managed Database instance.

    The instance is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        engine: Database engine version, e.g. ``PostgreSQL-15`` or ``MySQL-8``.
        user_name: Name of the initial admin user to create.
        password: Password for the initial admin user.
        node_type: Node type, e.g. ``DB-DEV-S`` or ``DB-GP-XS``.
        name: Optional instance name (a random one is generated if omitted).
        is_ha_cluster: Whether to provision a high-availability cluster.
        volume_size: Block storage volume size in bytes (default 5 GB).
        region: Region. Defaults to the configured region.
        tags: Optional additional tags.
        project_id: Optional project ID. Defaults to the configured project.
    """
    instance = await _api().create_instance(
        engine=engine,
        user_name=user_name,
        password=password,
        node_type=node_type,
        name=name,
        is_ha_cluster=is_ha_cluster,
        volume_size=volume_size,
        disable_backup=False,
        backup_same_region=False,
        region=region,
        project_id=project_id,
        tags=apply_managed_tag(tags),
    )
    return to_dict(instance)


@server.tool(tags={"rdb", "read"})
@scaleway_tool
async def list_databases(instance_id: str, region: str | None = None) -> list[dict[str, Any]]:
    """List logical databases within a Managed Database instance.

    Args:
        instance_id: The database instance ID.
        region: Region. Defaults to the configured region.
    """
    databases = await _api().list_databases_all(instance_id=instance_id, region=region)
    return serialize_list(databases)


@server.tool(tags={"rdb", "read"})
@scaleway_tool
async def list_users(instance_id: str, region: str | None = None) -> list[dict[str, Any]]:
    """List users of a Managed Database instance.

    Args:
        instance_id: The database instance ID.
        region: Region. Defaults to the configured region.
    """
    users = await _api().list_users_all(instance_id=instance_id, region=region)
    return serialize_list(users)


@server.tool(tags={"rdb", "write"})
@scaleway_tool
async def create_backup(
    instance_id: str,
    database_name: str,
    name: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    """Create a manual backup of a database in a Managed Database instance.

    Args:
        instance_id: The database instance ID.
        database_name: Name of the logical database to back up.
        name: Optional backup name (a random one is generated if omitted).
        region: Region. Defaults to the configured region.
    """
    backup = await _api().create_database_backup(
        instance_id=instance_id,
        database_name=database_name,
        name=name,
        region=region,
    )
    return to_dict(backup)


@server.tool(tags={"rdb", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_instance(instance_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a Managed Database instance.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses instances not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        instance_id: The database instance ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_instance(instance_id=instance_id, region=region)
    ensure_deletable(current.tags, instance_id)
    await api.delete_instance(instance_id=instance_id, region=region)
    return {"deleted": instance_id, "region": region}


product = ProductModule(
    key="rdb",
    namespace="databases",
    title="Managed Databases (RDB)",
    server=server,
    permission_sets=("RelationalDatabasesFullAccess",),
    description=(
        "Scaleway Managed Databases (RDB): PostgreSQL and MySQL instances, "
        "logical databases, users, and backups."
    ),
)
