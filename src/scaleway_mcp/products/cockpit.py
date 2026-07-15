"""Scaleway Cockpit (Observability).

Cockpit exposes metrics, logs, and traces backed by Grafana. This module wraps
the SDK's two Cockpit API surfaces: the regional API (data sources, tokens,
config) and the global API (Grafana users, billing plan).

Raw Loki/Prometheus log querying is intentionally out of scope; only SDK
management operations are exposed.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.cockpit.v1 import (
    CockpitV1GlobalAPI,
    CockpitV1RegionalAPI,
    TokenScope,
)

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Cockpit")


def _regional() -> CockpitV1RegionalAPI:
    return CockpitV1RegionalAPI(get_client())


def _global() -> CockpitV1GlobalAPI:
    return CockpitV1GlobalAPI(get_client())


@server.tool(tags={"cockpit", "read"})
@scaleway_tool
async def list_data_sources(
    region: str | None = None,
    project_id: str | None = None,
) -> list[dict[str, Any]]:
    """List Cockpit data sources (metrics, logs, traces) in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Optional project ID. Defaults to the configured project.
    """
    data_sources = await _regional().list_data_sources_all(region=region, project_id=project_id)
    return serialize_list(data_sources)


@server.tool(tags={"cockpit", "read"})
@scaleway_tool
async def list_tokens(
    region: str | None = None,
    project_id: str | None = None,
) -> list[dict[str, Any]]:
    """List Cockpit tokens in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Optional project ID. Defaults to the configured project.
    """
    tokens = await _regional().list_tokens_all(region=region, project_id=project_id)
    return serialize_list(tokens)


@server.tool(tags={"cockpit", "write"})
@scaleway_tool
async def create_token(
    name: str,
    token_scopes: list[str] | None = None,
    region: str | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Create a Cockpit token.

    The secret key is only returned once, on creation.

    Args:
        name: Token name.
        token_scopes: Optional list of scopes, e.g. ``read_only_metrics``,
            ``write_only_logs``, ``full_access_alert_manager``.
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Optional project ID. Defaults to the configured project.
    """
    scopes = [TokenScope(scope) for scope in token_scopes] if token_scopes else None
    token = await _regional().create_token(
        name=name,
        region=region,
        project_id=project_id,
        token_scopes=scopes,
    )
    return to_dict(token)


@server.tool(tags={"cockpit", "read"})
@scaleway_tool
async def get_config(region: str | None = None) -> dict[str, Any]:
    """Get the Cockpit configuration (data source counts and retention) for a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    config = await _regional().get_config(region=region)
    return to_dict(config)


@server.tool(tags={"cockpit", "read"})
@scaleway_tool
async def list_grafana_users(project_id: str | None = None) -> list[dict[str, Any]]:
    """List Grafana users for a project.

    Args:
        project_id: Optional project ID. Defaults to the configured project.
    """
    users = await _global().list_grafana_users_all(project_id=project_id)
    return serialize_list(users)


@server.tool(tags={"cockpit", "read"})
@scaleway_tool
async def get_current_plan(project_id: str | None = None) -> dict[str, Any]:
    """Get the current Cockpit pricing plan for a project.

    Args:
        project_id: Optional project ID. Defaults to the configured project.
    """
    plan = await _global().get_current_plan(project_id=project_id)
    return to_dict(plan)


@server.tool(tags={"cockpit", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_token(token_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a Cockpit token.

    Only available when ``SCW_ENABLE_DELETE=true``. Cockpit tokens carry no tags,
    so this always refuses unless ``SCW_ALLOW_DELETE_UNTAGGED=true`` is also set.

    Args:
        token_id: The token ID.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    ensure_deletable(None, token_id)
    await _regional().delete_token(token_id=token_id, region=region)
    return {"deleted": token_id, "region": region}


product = ProductModule(
    key="cockpit",
    namespace="cockpit",
    title="Cockpit (Observability)",
    server=server,
    permission_sets=("ObservabilityFullAccess",),
    description=(
        "Scaleway Cockpit observability: metrics/logs/traces data sources, "
        "tokens, Grafana users, and the billing plan."
    ),
)
