"""Scaleway Flexible IP (portable IP addresses for Elastic Metal servers).

Follows the per-resource pattern established by :mod:`.instances`.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.flexibleip.v1alpha1 import FlexibleipV1Alpha1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Flexible IP")


def _api() -> FlexibleipV1Alpha1API:
    return FlexibleipV1Alpha1API(get_client())


@server.tool(tags={"flexibleip", "read"})
@scaleway_tool
async def list_flexible_ips(
    zone: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List flexible IPs in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        tags: Optional list of tags to filter by.
    """
    flexible_ips = await _api().list_flexible_i_ps_all(zone=zone, tags=tags)
    return serialize_list(flexible_ips)


@server.tool(tags={"flexibleip", "read"})
@scaleway_tool
async def get_flexible_ip(fip_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single flexible IP by ID.

    Args:
        fip_id: The flexible IP ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    response = await _api().get_flexible_ip(fip_id=fip_id, zone=zone)
    return to_dict(response)


@server.tool(tags={"flexibleip", "write"})
@scaleway_tool
async def create_flexible_ip(
    description: str,
    is_ipv6: bool = False,
    zone: str | None = None,
    tags: list[str] | None = None,
    server_id: str | None = None,
    reverse: str | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Create a flexible IP.

    The IP is tagged ``created_by=scaleway-mcp`` so it can later be identified
    and safely deleted by this server.

    Args:
        description: Human-readable description for the flexible IP.
        is_ipv6: If True, allocate an IPv6 address instead of IPv4.
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        server_id: Optional Elastic Metal server ID to attach the IP to on creation.
        reverse: Optional reverse DNS to set on the IP.
        project_id: Optional project ID. Defaults to the configured project.
    """
    response = await _api().create_flexible_ip(
        description=description,
        is_ipv6=is_ipv6,
        zone=zone,
        tags=apply_managed_tag(tags),
        server_id=server_id,
        reverse=reverse,
        project_id=project_id,
    )
    return to_dict(response)


@server.tool(tags={"flexibleip", "write"})
@scaleway_tool
async def attach_flexible_ip(
    fip_id: str,
    server_id: str,
    zone: str | None = None,
) -> dict[str, Any]:
    """Attach a flexible IP to an Elastic Metal server.

    Args:
        fip_id: The flexible IP ID.
        server_id: The Elastic Metal server ID to attach the IP to.
        zone: Availability zone. Defaults to the configured zone.
    """
    response = await _api().attach_flexible_ip(
        fips_ids=[fip_id], server_id=server_id, zone=zone
    )
    return to_dict(response)


@server.tool(tags={"flexibleip", "write"})
@scaleway_tool
async def detach_flexible_ip(fip_id: str, zone: str | None = None) -> dict[str, Any]:
    """Detach a flexible IP from its server.

    Args:
        fip_id: The flexible IP ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    response = await _api().detach_flexible_ip(fips_ids=[fip_id], zone=zone)
    return to_dict(response)


@server.tool(tags={"flexibleip", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_flexible_ip(fip_id: str, zone: str | None = None) -> dict[str, Any]:
    """Delete a flexible IP.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses IPs not created by
    this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        fip_id: The flexible IP ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    current = await api.get_flexible_ip(fip_id=fip_id, zone=zone)
    ensure_deletable(current.tags if current else None, fip_id)
    await api.delete_flexible_ip(fip_id=fip_id, zone=zone)
    return {"deleted": fip_id, "zone": zone}


product = ProductModule(
    key="flexibleip",
    namespace="flexible_ip",
    title="Flexible IP",
    server=server,
    permission_sets=("FlexibleIPFullAccess",),
    description=(
        "Scaleway Flexible IP: portable IP addresses that can be attached to "
        "and detached from Elastic Metal servers."
    ),
)
