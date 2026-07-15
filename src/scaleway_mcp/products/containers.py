"""Scaleway Serverless Containers.

Namespaces group containers; each container runs an image from a registry.
Mirrors the Instances reference pattern (see ``instances.py``), but this API is
regional and its get/create/deploy/delete methods return the resource directly
rather than wrapping it in a response object.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.container.v1beta1 import ContainerV1Beta1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Serverless Containers")


def _api() -> ContainerV1Beta1API:
    return ContainerV1Beta1API(get_client())


@server.tool(tags={"container", "read"})
@scaleway_tool
async def list_namespaces(
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List Serverless Containers namespaces in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    namespaces = await _api().list_namespaces_all(region=region, name=name)
    return serialize_list(namespaces)


@server.tool(tags={"container", "read"})
@scaleway_tool
async def get_namespace(namespace_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single namespace by ID.

    Args:
        namespace_id: The namespace ID.
        region: Region. Defaults to the configured region.
    """
    namespace = await _api().get_namespace(namespace_id=namespace_id, region=region)
    return to_dict(namespace)


@server.tool(tags={"container", "write"})
@scaleway_tool
async def create_namespace(
    name: str | None = None,
    description: str | None = None,
    region: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a Serverless Containers namespace.

    The namespace is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        name: Optional namespace name (a random one is generated if omitted).
        description: Optional description.
        region: Region. Defaults to the configured region.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    namespace = await _api().create_namespace(
        name=name,
        description=description,
        region=region,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(namespace)


@server.tool(tags={"container", "read"})
@scaleway_tool
async def list_containers(
    namespace_id: str,
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List containers within a namespace.

    Args:
        namespace_id: The parent namespace ID.
        region: Region. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    containers = await _api().list_containers_all(
        namespace_id=namespace_id, region=region, name=name
    )
    return serialize_list(containers)


@server.tool(tags={"container", "read"})
@scaleway_tool
async def get_container(container_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single container by ID.

    Args:
        container_id: The container ID.
        region: Region. Defaults to the configured region.
    """
    container = await _api().get_container(container_id=container_id, region=region)
    return to_dict(container)


@server.tool(tags={"container", "write"})
@scaleway_tool
async def create_container(
    namespace_id: str,
    name: str,
    registry_image: str | None = None,
    description: str | None = None,
    region: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Create a container within a namespace.

    The container is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        namespace_id: The parent namespace ID.
        name: Container name.
        registry_image: Optional registry image reference to run.
        description: Optional description.
        region: Region. Defaults to the configured region.
        tags: Optional additional tags.
    """
    container = await _api().create_container(
        namespace_id=namespace_id,
        name=name,
        registry_image=registry_image,
        description=description,
        region=region,
        tags=apply_managed_tag(tags),
    )
    return to_dict(container)


@server.tool(tags={"container", "write"})
@scaleway_tool
async def deploy_container(container_id: str, region: str | None = None) -> dict[str, Any]:
    """Deploy (start rolling out) a container.

    Args:
        container_id: The container ID.
        region: Region. Defaults to the configured region.
    """
    container = await _api().deploy_container(container_id=container_id, region=region)
    return to_dict(container)


@server.tool(tags={"container", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_container(container_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a container.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses containers not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        container_id: The container ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_container(container_id=container_id, region=region)
    ensure_deletable(current.tags, container_id)
    await api.delete_container(container_id=container_id, region=region)
    return {"deleted": container_id, "region": region}


@server.tool(tags={"container", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_namespace(namespace_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a namespace (and the containers it holds).

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses namespaces not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        namespace_id: The namespace ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_namespace(namespace_id=namespace_id, region=region)
    ensure_deletable(current.tags, namespace_id)
    await api.delete_namespace(namespace_id=namespace_id, region=region)
    return {"deleted": namespace_id, "region": region}


product = ProductModule(
    key="container",
    namespace="containers",
    title="Serverless Containers",
    server=server,
    permission_sets=("ContainersFullAccess",),
    description=(
        "Scaleway Serverless Containers: namespaces and containers, with deploy "
        "and guarded delete operations."
    ),
)
