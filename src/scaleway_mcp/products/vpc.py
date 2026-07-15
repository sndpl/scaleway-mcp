"""Scaleway VPC (Virtual Private Clouds and Private Networks).

Follows the per-resource pattern established by ``instances.py``. The VPC API is
regional and supports resource-level tags on create, so both VPCs and Private
Networks are marked with the managed tag when created through this server.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.vpc.v2 import VpcV2API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway VPC")


def _api() -> VpcV2API:
    return VpcV2API(get_client())


@server.tool(tags={"vpc", "read"})
@scaleway_tool
async def list_vpcs(
    region: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List Virtual Private Clouds in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
    """
    vpcs = await _api().list_vp_cs_all(region=region, name=name, tags=tags)
    return serialize_list(vpcs)


@server.tool(tags={"vpc", "read"})
@scaleway_tool
async def get_vpc(vpc_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single Virtual Private Cloud by ID.

    Args:
        vpc_id: The VPC ID.
        region: Region. Defaults to the configured region.
    """
    vpc = await _api().get_vpc(vpc_id=vpc_id, region=region)
    return to_dict(vpc)


@server.tool(tags={"vpc", "write"})
@scaleway_tool
async def create_vpc(
    name: str | None = None,
    enable_routing: bool = True,
    region: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a Virtual Private Cloud.

    The VPC is tagged ``created_by=scaleway-mcp`` so it can later be identified
    and safely deleted by this server.

    Args:
        name: Optional VPC name (a random one is generated if omitted).
        enable_routing: Whether to enable routing between Private Networks in the
            VPC. Cannot be disabled after creation. Defaults to ``True``.
        region: Region. Defaults to the configured region.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    vpc = await _api().create_vpc(
        enable_routing=enable_routing,
        name=name,
        region=region,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(vpc)


@server.tool(tags={"vpc", "read"})
@scaleway_tool
async def list_private_networks(
    region: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
    vpc_id: str | None = None,
) -> list[dict[str, Any]]:
    """List Private Networks in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
        tags: Optional list of tags to filter by.
        vpc_id: Optional VPC ID to scope the listing to a single VPC.
    """
    networks = await _api().list_private_networks_all(
        region=region, name=name, tags=tags, vpc_id=vpc_id
    )
    return serialize_list(networks)


@server.tool(tags={"vpc", "read"})
@scaleway_tool
async def get_private_network(
    private_network_id: str, region: str | None = None
) -> dict[str, Any]:
    """Get details of a single Private Network by ID.

    Args:
        private_network_id: The Private Network ID.
        region: Region. Defaults to the configured region.
    """
    network = await _api().get_private_network(
        private_network_id=private_network_id, region=region
    )
    return to_dict(network)


@server.tool(tags={"vpc", "write"})
@scaleway_tool
async def create_private_network(
    name: str | None = None,
    vpc_id: str | None = None,
    subnets: list[str] | None = None,
    default_route_propagation_enabled: bool = True,
    region: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a Private Network.

    The Private Network is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        name: Optional Private Network name (a random one is generated if omitted).
        vpc_id: Optional VPC ID to attach the Private Network to. Defaults to the
            project's default VPC.
        subnets: Optional list of CIDR subnets to associate with the network.
        default_route_propagation_enabled: Whether the default route is propagated
            to the Private Network. Defaults to ``True``.
        region: Region. Defaults to the configured region.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    network = await _api().create_private_network(
        default_route_propagation_enabled=default_route_propagation_enabled,
        name=name,
        vpc_id=vpc_id,
        subnets=subnets,
        region=region,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(network)


@server.tool(tags={"vpc", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_vpc(vpc_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a Virtual Private Cloud.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses VPCs not created by
    this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        vpc_id: The VPC ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_vpc(vpc_id=vpc_id, region=region)
    ensure_deletable(current.tags, vpc_id)
    await api.delete_vpc(vpc_id=vpc_id, region=region)
    return {"deleted": vpc_id, "region": region}


@server.tool(tags={"vpc", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_private_network(
    private_network_id: str, region: str | None = None
) -> dict[str, Any]:
    """Delete a Private Network.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses Private Networks not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        private_network_id: The Private Network ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_private_network(
        private_network_id=private_network_id, region=region
    )
    ensure_deletable(current.tags, private_network_id)
    await api.delete_private_network(private_network_id=private_network_id, region=region)
    return {"deleted": private_network_id, "region": region}


product = ProductModule(
    key="vpc",
    namespace="vpc",
    title="VPC",
    server=server,
    permission_sets=("VPCFullAccess",),
    description=(
        "Scaleway Virtual Private Cloud: VPCs and Private Networks for isolated, "
        "software-defined networking."
    ),
)
