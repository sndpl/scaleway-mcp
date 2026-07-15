"""Scaleway Container Registry (Docker image namespaces, images, and tags).

Follows the per-resource pattern established by ``instances.py``. The Registry
API is regional and, unlike Instances, does not support resource-level tags on
create, so namespaces are not marked with the managed tag.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.registry.v1 import RegistryV1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Container Registry")


def _api() -> RegistryV1API:
    return RegistryV1API(get_client())


@server.tool(tags={"registry", "read"})
@scaleway_tool
async def list_namespaces(
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List container registry namespaces in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    namespaces = await _api().list_namespaces_all(region=region, name=name)
    return serialize_list(namespaces)


@server.tool(tags={"registry", "read"})
@scaleway_tool
async def get_namespace(namespace_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single registry namespace by ID.

    Args:
        namespace_id: The namespace ID.
        region: Region. Defaults to the configured region.
    """
    namespace = await _api().get_namespace(namespace_id=namespace_id, region=region)
    return to_dict(namespace)


@server.tool(tags={"registry", "write"})
@scaleway_tool
async def create_namespace(
    name: str,
    description: str | None = None,
    is_public: bool = False,
    region: str | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a container registry namespace.

    The Container Registry API does not support resource-level tags, so unlike
    other products this namespace is not marked with the managed tag.

    Args:
        name: Namespace name (forms part of the image URL, must be unique).
        description: Optional human-readable description.
        is_public: Whether images in the namespace are publicly pullable.
        region: Region. Defaults to the configured region.
        project: Optional project ID. Defaults to the configured project.
    """
    namespace = await _api().create_namespace(
        name=name,
        description=description or "",
        is_public=is_public,
        region=region,
        project_id=project,
    )
    return to_dict(namespace)


@server.tool(tags={"registry", "read"})
@scaleway_tool
async def list_images(
    namespace_id: str | None = None,
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List container images, optionally scoped to a namespace.

    Args:
        namespace_id: Optional namespace ID to list images from.
        region: Region. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    images = await _api().list_images_all(namespace_id=namespace_id, region=region, name=name)
    return serialize_list(images)


@server.tool(tags={"registry", "read"})
@scaleway_tool
async def get_image(image_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single container image by ID.

    Args:
        image_id: The image ID.
        region: Region. Defaults to the configured region.
    """
    image = await _api().get_image(image_id=image_id, region=region)
    return to_dict(image)


@server.tool(tags={"registry", "read"})
@scaleway_tool
async def list_tags(
    image_id: str,
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List the tags of a container image.

    Args:
        image_id: The image ID whose tags to list.
        region: Region. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    tags = await _api().list_tags_all(image_id=image_id, region=region, name=name)
    return serialize_list(tags)


@server.tool(tags={"registry", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_namespace(namespace_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a container registry namespace and all of its images.

    Only available when ``SCW_ENABLE_DELETE=true``. Namespaces carry no tags, so
    deletion requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        namespace_id: The namespace ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    await api.get_namespace(namespace_id=namespace_id, region=region)
    ensure_deletable(None, namespace_id)
    await api.delete_namespace(namespace_id=namespace_id, region=region)
    return {"deleted": namespace_id, "region": region}


@server.tool(tags={"registry", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_image(image_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a container image.

    Only available when ``SCW_ENABLE_DELETE=true``. Registry images carry no
    resource-level tags (``Image.tags`` holds Docker tags, not metadata), so
    deletion requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        image_id: The image ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    await api.get_image(image_id=image_id, region=region)
    ensure_deletable(None, image_id)
    await api.delete_image(image_id=image_id, region=region)
    return {"deleted": image_id, "region": region}


product = ProductModule(
    key="registry",
    namespace="registry",
    title="Container Registry",
    server=server,
    permission_sets=("ContainerRegistryFullAccess",),
    description=(
        "Scaleway Container Registry: Docker image namespaces, images, and tags."
    ),
)
