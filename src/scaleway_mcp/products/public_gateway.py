"""Scaleway Public Gateway (VPC Gateway).

Public Gateways provide NAT, DHCP and bastion services in front of Private
Networks. This module follows the per-resource pattern; see
``products/instances.py`` for the reference implementation.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.vpcgw.v2 import VpcgwV2API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Public Gateway")


def _api() -> VpcgwV2API:
    return VpcgwV2API(get_client())


@server.tool(tags={"vpcgw", "read"})
@scaleway_tool
async def list_gateways(
    zone: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List Public Gateways in a zone.

    Args:
        zone: Availability zone such as ``fr-par-1``. Defaults to the configured zone.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    gateways = await _api().list_gateways_all(zone=zone, name=name, tags=tags)
    return serialize_list(gateways)


@server.tool(tags={"vpcgw", "read"})
@scaleway_tool
async def get_gateway(gateway_id: str, zone: str | None = None) -> dict[str, Any]:
    """Get details of a single Public Gateway by ID.

    Args:
        gateway_id: The gateway ID.
        zone: Availability zone. Defaults to the configured zone.
    """
    gateway = await _api().get_gateway(gateway_id=gateway_id, zone=zone)
    return to_dict(gateway)


@server.tool(tags={"vpcgw", "write"})
@scaleway_tool
async def create_gateway(
    type_: str,
    enable_smtp: bool = False,
    enable_bastion: bool = False,
    name: str | None = None,
    zone: str | None = None,
    tags: list[str] | None = None,
    project_id: str | None = None,
    ip_id: str | None = None,
    bastion_port: int | None = None,
) -> dict[str, Any]:
    """Create a Public Gateway.

    The gateway is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        type_: Gateway commercial type, e.g. ``VPC-GW-S``, ``VPC-GW-M``.
        enable_smtp: Allow SMTP traffic to pass through the gateway.
        enable_bastion: Enable the SSH bastion on the gateway.
        name: Optional gateway name (a random one is generated if omitted).
        zone: Availability zone. Defaults to the configured zone.
        tags: Optional additional tags.
        project_id: Optional project ID. Defaults to the configured project.
        ip_id: Optional existing flexible IP ID to attach.
        bastion_port: Optional port to expose the SSH bastion on.
    """
    gateway = await _api().create_gateway(
        type_=type_,
        enable_smtp=enable_smtp,
        enable_bastion=enable_bastion,
        name=name,
        zone=zone,
        project_id=project_id,
        ip_id=ip_id,
        bastion_port=bastion_port,
        tags=apply_managed_tag(tags),
    )
    return to_dict(gateway)


@server.tool(tags={"vpcgw", "read"})
@scaleway_tool
async def list_gateway_networks(zone: str | None = None) -> list[dict[str, Any]]:
    """List gateway-to-Private-Network attachments (gateway networks) in a zone.

    Args:
        zone: Availability zone. Defaults to the configured zone.
    """
    networks = await _api().list_gateway_networks_all(zone=zone)
    return serialize_list(networks)


@server.tool(tags={"vpcgw", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_gateway(
    gateway_id: str,
    delete_ip: bool = False,
    zone: str | None = None,
) -> dict[str, Any]:
    """Delete a Public Gateway.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses gateways not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        gateway_id: The gateway ID.
        delete_ip: Also release the gateway's flexible IP.
        zone: Availability zone. Defaults to the configured zone.
    """
    api = _api()
    current = await api.get_gateway(gateway_id=gateway_id, zone=zone)
    ensure_deletable(current.tags, gateway_id)
    await api.delete_gateway(gateway_id=gateway_id, delete_ip=delete_ip, zone=zone)
    return {"deleted": gateway_id, "zone": zone}


product = ProductModule(
    key="vpcgw",
    namespace="public_gateway",
    title="Public Gateway",
    server=server,
    permission_sets=("PublicGatewaysFullAccess",),
    description=(
        "Scaleway Public Gateways (VPC Gateway): NAT, DHCP and SSH bastion "
        "gateways fronting Private Networks."
    ),
)
