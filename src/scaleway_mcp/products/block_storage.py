"""Scaleway Block Storage (block volumes and snapshots).

Follows the per-resource pattern established in ``instances.py``. See
CONTRIBUTING.md for the step-by-step recipe.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.block.v1 import BlockV1API, CreateVolumeRequestFromEmpty

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Block Storage")


def _api() -> BlockV1API:
    return BlockV1API(get_client())


@server.tool(tags={"block", "read"})
@scaleway_tool
async def list_volumes(
    zone: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List block volumes in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        name: Optional name filter.
        tags: Optional list of tags to filter by.
    """
    volumes = await _api().list_volumes_all(
        zone=zone, name=name, tags=tags, include_deleted=False
    )
    return serialize_list(volumes)


@server.tool(tags={"block", "read"})
@scaleway_tool
async def get_volume(volume_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single block volume by ID.

    Args:
        volume_id: The volume ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    volume = await _api().get_volume(volume_id=volume_id, zone=zone)
    return to_dict(volume)


@server.tool(tags={"block", "write"})
@scaleway_tool
async def create_volume(
    size: int,
    name: str | None = None,
    zone: str | None = None,
    perf_iops: int | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create an empty block volume.

    The volume is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        size: Volume size in bytes.
        name: Optional volume name (a random one is generated if omitted).
        zone: Availability zone. Defaults to the configured zone.
        perf_iops: Optional provisioned IOPS for the volume.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    volume = await _api().create_volume(
        name=name,
        zone=zone,
        perf_iops=perf_iops,
        project_id=project,
        from_empty=CreateVolumeRequestFromEmpty(size=size),
        tags=apply_managed_tag(tags),
    )
    return to_dict(volume)


@server.tool(tags={"block", "read"})
@scaleway_tool
async def list_snapshots(
    zone: str | None = None,
    volume_id: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List block snapshots in a zone.

    Args:
        zone: Availability zone. Defaults to the configured zone.
        volume_id: Optional volume ID to filter snapshots for a single volume.
        name: Optional name filter.
        tags: Optional list of tags to filter by.
    """
    snapshots = await _api().list_snapshots_all(
        zone=zone, volume_id=volume_id, name=name, tags=tags, include_deleted=False
    )
    return serialize_list(snapshots)


@server.tool(tags={"block", "write"})
@scaleway_tool
async def create_snapshot(
    volume_id: str,
    name: str | None = None,
    zone: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a snapshot of a block volume.

    The snapshot is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        volume_id: The ID of the volume to snapshot.
        name: Optional snapshot name (a random one is generated if omitted).
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    snapshot = await _api().create_snapshot(
        volume_id=volume_id,
        name=name,
        zone=zone,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(snapshot)


@server.tool(tags={"block", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_volume(volume_id: str, zone: str | None = None) -> dict[str, Any]:
    """Delete a block volume.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses volumes not created
    by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        volume_id: The volume ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    volume = await api.get_volume(volume_id=volume_id, zone=zone)
    ensure_deletable(volume.tags or None, volume_id)
    await api.delete_volume(volume_id=volume_id, zone=zone)
    return {"deleted": volume_id, "zone": zone}


@server.tool(tags={"block", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_snapshot(snapshot_id: str, zone: str | None = None) -> dict[str, Any]:
    """Delete a block snapshot.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses snapshots not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        snapshot_id: The snapshot ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    snapshot = await api.get_snapshot(snapshot_id=snapshot_id, zone=zone)
    ensure_deletable(snapshot.tags or None, snapshot_id)
    await api.delete_snapshot(snapshot_id=snapshot_id, zone=zone)
    return {"deleted": snapshot_id, "zone": zone}


product = ProductModule(
    key="block",
    namespace="block_storage",
    title="Block Storage",
    server=server,
    permission_sets=("BlockStorageFullAccess",),
    description=(
        "Scaleway Block Storage: block volumes and snapshots, including "
        "creation, listing, and guarded deletion."
    ),
)
