"""Scaleway Serverless Functions.

Namespaces group functions and hold shared configuration; functions are the
deployed units of code. This module mirrors the per-resource pattern documented
in CONTRIBUTING.md (see ``instances.py`` for the reference implementation).
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.function.v1beta1 import FunctionV1Beta1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Serverless Functions")


def _api() -> FunctionV1Beta1API:
    return FunctionV1Beta1API(get_client())


@server.tool(tags={"function", "read"})
@scaleway_tool
async def list_namespaces(
    region: str | None = None,
    name: str | None = None,
    project_id: str | None = None,
) -> list[dict[str, Any]]:
    """List Serverless Functions namespaces in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
        project_id: Optional project ID to filter by. Defaults to all projects.
    """
    namespaces = await _api().list_namespaces_all(
        region=region, name=name, project_id=project_id
    )
    return serialize_list(namespaces)


@server.tool(tags={"function", "read"})
@scaleway_tool
async def get_namespace(namespace_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single namespace by ID.

    Args:
        namespace_id: The namespace ID.
        region: Region. Defaults to the configured region.
    """
    namespace = await _api().get_namespace(namespace_id=namespace_id, region=region)
    return to_dict(namespace)


@server.tool(tags={"function", "write"})
@scaleway_tool
async def create_namespace(
    name: str,
    region: str | None = None,
    description: str | None = None,
    tags: list[str] | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Create a Serverless Functions namespace.

    The namespace is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server.

    Args:
        name: Namespace name.
        region: Region. Defaults to the configured region.
        description: Optional human-readable description.
        tags: Optional additional tags.
        project_id: Optional project ID. Defaults to the configured project.
    """
    namespace = await _api().create_namespace(
        name=name,
        region=region,
        description=description,
        tags=apply_managed_tag(tags),
        project_id=project_id,
    )
    return to_dict(namespace)


@server.tool(tags={"function", "read"})
@scaleway_tool
async def list_functions(
    namespace_id: str,
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List functions within a namespace.

    Args:
        namespace_id: The namespace ID to list functions from.
        region: Region. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    functions = await _api().list_functions_all(
        namespace_id=namespace_id, region=region, name=name
    )
    return serialize_list(functions)


@server.tool(tags={"function", "read"})
@scaleway_tool
async def get_function(function_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single function by ID.

    Args:
        function_id: The function ID.
        region: Region. Defaults to the configured region.
    """
    function = await _api().get_function(function_id=function_id, region=region)
    return to_dict(function)


@server.tool(tags={"function", "read"})
@scaleway_tool
async def list_runtimes(region: str | None = None) -> list[dict[str, Any]]:
    """List function runtimes available in a region.

    Args:
        region: Region. Defaults to the configured region.
    """
    response = await _api().list_function_runtimes(region=region)
    return serialize_list(response.runtimes)


@server.tool(tags={"function", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_function(function_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a function.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses functions not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        function_id: The function ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_function(function_id=function_id, region=region)
    ensure_deletable(current.tags if current else None, function_id)
    await api.delete_function(function_id=function_id, region=region)
    return {"deleted": function_id, "region": region}


@server.tool(tags={"function", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_namespace(namespace_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a namespace and all functions it contains.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses namespaces not
    created by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        namespace_id: The namespace ID.
        region: Region. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_namespace(namespace_id=namespace_id, region=region)
    ensure_deletable(current.tags if current else None, namespace_id)
    await api.delete_namespace(namespace_id=namespace_id, region=region)
    return {"deleted": namespace_id, "region": region}


product = ProductModule(
    key="function",
    namespace="functions",
    title="Serverless Functions",
    server=server,
    permission_sets=("FunctionsFullAccess",),
    description=(
        "Scaleway Serverless Functions: namespaces, functions, available "
        "runtimes, and lifecycle management."
    ),
)
