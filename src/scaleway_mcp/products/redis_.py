"""Scaleway Managed Redis clusters.

Mirrors the reference pattern in ``instances.py`` for a zonal, single-resource
product. The module is named ``redis_`` (trailing underscore) to avoid shadowing
the ``redis`` PyPI package name.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.redis.v1 import RedisV1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Redis")


def _api() -> RedisV1API:
    return RedisV1API(get_client())


@server.tool(tags={"redis", "read"})
@scaleway_tool
async def list_clusters(
    zone: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List Managed Redis clusters in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    clusters = await _api().list_clusters_all(zone=zone, name=name, tags=tags)
    return serialize_list(clusters)


@server.tool(tags={"redis", "read"})
@scaleway_tool
async def get_cluster(cluster_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single Managed Redis cluster by ID.

    Args:
        cluster_id: The Redis cluster ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    cluster = await _api().get_cluster(cluster_id=cluster_id, zone=zone)
    return to_dict(cluster)


@server.tool(tags={"redis", "write"})
@scaleway_tool
async def create_cluster(
    name: str,
    version: str,
    node_type: str,
    user_name: str,
    password: str,
    cluster_size: int = 1,
    tls_enabled: bool = True,
    zone: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a Managed Redis cluster.

    The cluster is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        name: Cluster name.
        version: Redis engine version, e.g. ``7.0.5``.
        node_type: Node type, e.g. ``RED1-MICRO``.
        user_name: Name of the initial (admin) user.
        password: Password for the initial user.
        cluster_size: Number of nodes (1 for standalone, >=3 for a cluster). Defaults to 1.
        tls_enabled: Whether to enable TLS on the cluster. Defaults to True.
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    cluster = await _api().create_cluster(
        name=name,
        version=version,
        node_type=node_type,
        user_name=user_name,
        password=password,
        cluster_size=cluster_size,
        tls_enabled=tls_enabled,
        zone=zone,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(cluster)


@server.tool(tags={"redis", "read"})
@scaleway_tool
async def list_node_types(
    zone: str | None = None,
    include_disabled: bool = False,
) -> list[dict[str, Any]]:
    """List Redis node types available in a zone.

    Args:
        zone: Availability zone. Defaults to the configured zone.
        include_disabled: If True, also include disabled (no longer offered) node types.
    """
    node_types = await _api().list_node_types_all(
        zone=zone, include_disabled_types=include_disabled
    )
    return serialize_list(node_types)


@server.tool(tags={"redis", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_cluster(cluster_id: str, zone: str | None = None) -> dict[str, Any]:
    """Delete a Managed Redis cluster.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses clusters not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        cluster_id: The Redis cluster ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    current = await api.get_cluster(cluster_id=cluster_id, zone=zone)
    ensure_deletable(current.tags, cluster_id)
    await api.delete_cluster(cluster_id=cluster_id, zone=zone)
    return {"deleted": cluster_id, "zone": zone}


product = ProductModule(
    key="redis",
    namespace="redis",
    title="Redis",
    server=server,
    permission_sets=("RedisFullAccess",),
    description=(
        "Scaleway Managed Redis: create, inspect, and manage Redis clusters, "
        "and list available node types."
    ),
)
