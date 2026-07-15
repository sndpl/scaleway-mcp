"""Scaleway Compute Instances (virtual machines).

This module is the reference implementation for the per-resource pattern used
throughout the server. See CONTRIBUTING.md for the step-by-step recipe.
"""

from __future__ import annotations

from typing import Any, Literal

from fastmcp import FastMCP
from scaleway_async.instance.v1 import InstanceV1API, ServerAction

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Instances")


def _api() -> InstanceV1API:
    return InstanceV1API(get_client())


@server.tool(tags={"instance", "read"})
@scaleway_tool
async def list_servers(
    zone: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List compute instances (servers) in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    servers = await _api().list_servers_all(zone=zone, name=name, tags=tags)
    return serialize_list(servers)


@server.tool(tags={"instance", "read"})
@scaleway_tool
async def get_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single compute instance by ID.

    Args:
        server_id: The instance ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    response = await _api().get_server(server_id=server_id, zone=zone)
    return to_dict(response.server)


@server.tool(tags={"instance", "write"})
@scaleway_tool
async def create_server(
    commercial_type: str,
    image: str,
    name: str | None = None,
    zone: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a compute instance.

    The instance is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        commercial_type: Instance type, e.g. ``DEV1-S``, ``GP1-XS``, ``PLAY2-PICO``.
        image: Image ID or label (e.g. ``ubuntu_jammy``).
        name: Optional instance name (a random one is generated if omitted).
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    # scaleway-async 2.x exposes no public create_server on the instance API;
    # _create_server is the only entry point for this endpoint in this SDK line.
    response = await _api()._create_server(
        commercial_type=commercial_type,
        image=image,
        name=name,
        zone=zone,
        project=project,
        tags=apply_managed_tag(tags),
        protected=False,
    )
    return to_dict(response.server)


@server.tool(tags={"instance", "write"})
@scaleway_tool
async def perform_server_action(
    server_id: str,
    action: Literal["poweron", "poweroff", "reboot", "stop_in_place", "backup"],
    zone: str | None = None,
) -> dict[str, Any]:
    """Perform a power or lifecycle action on an instance.

    Args:
        server_id: The instance ID.
        action: One of ``poweron``, ``poweroff``, ``reboot``, ``stop_in_place``,
            ``backup``. Note: ``terminate`` is intentionally not offered here
            because it permanently destroys the server and its volumes; use the
            guarded ``delete_server`` tool for deletion instead.
        zone: Availability zone. Defaults to the configured zone.
    """
    response = await _api().server_action(
        server_id=server_id, zone=zone, action=ServerAction(action)
    )
    return to_dict(response)


@server.tool(tags={"instance", "read"})
@scaleway_tool
async def list_images(zone: str | None = None, public: bool | None = None) -> list[dict[str, Any]]:
    """List instance images available in a zone.

    Args:
        zone: Availability zone. Defaults to the configured zone.
        public: If set, filter to public (True) or private (False) images.
    """
    images = await _api().list_images_all(zone=zone, public=public)
    return serialize_list(images)


@server.tool(tags={"instance", "read"})
@scaleway_tool
async def list_volumes(zone: str | None = None) -> list[dict[str, Any]]:
    """List instance volumes in a zone.

    Args:
        zone: Availability zone. Defaults to the configured zone.
    """
    volumes = await _api().list_volumes_all(zone=zone)
    return serialize_list(volumes)


@server.tool(tags={"instance", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Delete a compute instance.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses instances not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        server_id: The instance ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    current = await api.get_server(server_id=server_id, zone=zone)
    tags = current.server.tags if current.server else None
    ensure_deletable(tags, server_id)
    await api.delete_server(server_id=server_id, zone=zone)
    return {"deleted": server_id, "zone": zone}


product = ProductModule(
    key="instance",
    namespace="instances",
    title="Compute Instances",
    server=server,
    permission_sets=("InstancesFullAccess",),
    description=(
        "Scaleway Compute Instances (virtual machines): servers, images, "
        "volumes, and power actions."
    ),
)
