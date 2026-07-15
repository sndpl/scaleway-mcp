"""Scaleway Elastic Metal (Bare Metal) dedicated servers.

Mirrors the per-resource pattern established in :mod:`.instances`. The Elastic
Metal API is zonal, so every tool accepts an optional ``zone`` argument.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.baremetal.v1 import BaremetalV1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Elastic Metal")


def _api() -> BaremetalV1API:
    return BaremetalV1API(get_client())


@server.tool(tags={"baremetal", "read"})
@scaleway_tool
async def list_servers(
    zone: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List Elastic Metal servers in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    servers = await _api().list_servers_all(zone=zone, name=name, tags=tags)
    return serialize_list(servers)


@server.tool(tags={"baremetal", "read"})
@scaleway_tool
async def get_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single Elastic Metal server by ID.

    Args:
        server_id: The server ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    result = await _api().get_server(server_id=server_id, zone=zone)
    return to_dict(result)


@server.tool(tags={"baremetal", "read"})
@scaleway_tool
async def list_offers(
    zone: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List available Elastic Metal offers (server hardware configurations).

    Args:
        zone: Availability zone. Defaults to the configured zone.
        name: Optional case-insensitive name filter.
    """
    offers = await _api().list_offers_all(zone=zone, name=name)
    return serialize_list(offers)


@server.tool(tags={"baremetal", "write"})
@scaleway_tool
async def create_server(
    offer_id: str,
    name: str,
    description: str = "",
    zone: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
    protected: bool = False,
) -> dict[str, Any]:
    """Create (order) an Elastic Metal server.

    The server is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        offer_id: The offer ID to order (see ``list_offers``).
        name: Server name.
        description: Optional free-form description.
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
        protected: If True, protect the server against accidental deletion.
    """
    result = await _api().create_server(
        offer_id=offer_id,
        name=name,
        description=description,
        protected=protected,
        zone=zone,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(result)


@server.tool(tags={"baremetal", "write"})
@scaleway_tool
async def start_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Start (power on) an Elastic Metal server.

    Args:
        server_id: The server ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    result = await _api().start_server(server_id=server_id, zone=zone)
    return to_dict(result)


@server.tool(tags={"baremetal", "write"})
@scaleway_tool
async def stop_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Stop (power off) an Elastic Metal server.

    Args:
        server_id: The server ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    result = await _api().stop_server(server_id=server_id, zone=zone)
    return to_dict(result)


@server.tool(tags={"baremetal", "write"})
@scaleway_tool
async def reboot_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Reboot an Elastic Metal server.

    Args:
        server_id: The server ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    result = await _api().reboot_server(server_id=server_id, zone=zone)
    return to_dict(result)


@server.tool(tags={"baremetal", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_server(server_id: str, zone: str | None = None) -> dict[str, Any]:
    """Delete an Elastic Metal server.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses servers not created
    by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        server_id: The server ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    current = await api.get_server(server_id=server_id, zone=zone)
    ensure_deletable(current.tags, server_id)
    await api.delete_server(server_id=server_id, zone=zone)
    return {"deleted": server_id, "zone": zone}


product = ProductModule(
    key="baremetal",
    namespace="baremetal",
    title="Elastic Metal",
    server=server,
    permission_sets=("BareMetalFullAccess",),
    description=(
        "Scaleway Elastic Metal (Bare Metal): dedicated physical servers, "
        "hardware offers, and power actions."
    ),
)
