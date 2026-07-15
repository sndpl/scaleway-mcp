"""Scaleway Load Balancers.

Managed Layer-4/7 load balancers, their backends, frontends, and flexible IPs.
Follows the per-resource pattern documented in CONTRIBUTING.md; see
``instances.py`` for the reference implementation.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.lb.v1 import LbV1ZonedAPI

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Load Balancers")


def _api() -> LbV1ZonedAPI:
    return LbV1ZonedAPI(get_client())


@server.tool(tags={"lb", "read"})
@scaleway_tool
async def list_lbs(
    zone: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List load balancers in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    lbs = await _api().list_lbs_all(zone=zone, name=name, tags=tags)
    return serialize_list(lbs)


@server.tool(tags={"lb", "read"})
@scaleway_tool
async def get_lb(lb_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single load balancer by ID.

    Args:
        lb_id: The load balancer ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    lb = await _api().get_lb(lb_id=lb_id, zone=zone)
    return to_dict(lb)


@server.tool(tags={"lb", "write"})
@scaleway_tool
async def create_lb(
    name: str,
    type_: str,
    description: str | None = None,
    zone: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a load balancer.

    The load balancer is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        name: Load balancer name.
        type_: Commercial offer type, e.g. ``LB-S``, ``LB-GP-M``.
        description: Optional description.
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    lb = await _api().create_lb(
        name=name,
        type_=type_,
        description=description or "",
        zone=zone,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(lb)


@server.tool(tags={"lb", "read"})
@scaleway_tool
async def list_backends(lb_id: str, zone: str | None = None) -> list[dict[str, Any]]:
    """List the backends of a load balancer.

    Args:
        lb_id: The load balancer ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    backends = await _api().list_backends_all(lb_id=lb_id, zone=zone)
    return serialize_list(backends)


@server.tool(tags={"lb", "read"})
@scaleway_tool
async def list_frontends(lb_id: str, zone: str | None = None) -> list[dict[str, Any]]:
    """List the frontends of a load balancer.

    Args:
        lb_id: The load balancer ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    frontends = await _api().list_frontends_all(lb_id=lb_id, zone=zone)
    return serialize_list(frontends)


@server.tool(tags={"lb", "read"})
@scaleway_tool
async def list_ips(zone: str | None = None) -> list[dict[str, Any]]:
    """List load balancer flexible IPs in a zone.

    Args:
        zone: Availability zone. Defaults to the configured zone.
    """
    ips = await _api().list_i_ps_all(zone=zone)
    return serialize_list(ips)


@server.tool(tags={"lb", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_lb(
    lb_id: str,
    zone: str | None = None,
    release_ip: bool = False,
) -> dict[str, Any]:
    """Delete a load balancer.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses load balancers not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        lb_id: The load balancer ID.
        zone: Availability zone. Defaults to the configured zone.
        release_ip: If True, also release the attached flexible IP(s).
    """
    api = _api()
    current = await api.get_lb(lb_id=lb_id, zone=zone)
    ensure_deletable(current.tags, lb_id)
    await api.delete_lb(lb_id=lb_id, zone=zone, release_ip=release_ip)
    return {"deleted": lb_id, "zone": zone}


product = ProductModule(
    key="lb",
    namespace="load_balancers",
    title="Load Balancers",
    server=server,
    permission_sets=("LoadBalancersFullAccess",),
    description=(
        "Scaleway Load Balancers: managed load balancers, their backends, "
        "frontends, and flexible IPs."
    ),
)
