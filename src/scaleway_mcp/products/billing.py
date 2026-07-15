"""Scaleway Billing and Account (read-only).

Exposes read access to organization billing data (invoices, consumption) and
account projects. This module is READ-ONLY: it creates and deletes nothing, so
it needs no guardrails.

Billing is organization-scoped (global); account projects are also
organization-scoped, defaulting to the configured organization/project.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.account.v3 import AccountV3ProjectAPI
from scaleway_async.billing.v2beta1 import BillingV2Beta1API

from ..client import get_client
from ..errors import scaleway_tool
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Billing & Account")


def _billing() -> BillingV2Beta1API:
    return BillingV2Beta1API(get_client())


def _projects() -> AccountV3ProjectAPI:
    return AccountV3ProjectAPI(get_client())


@server.tool(tags={"billing", "read"})
@scaleway_tool
async def list_invoices(organization_id: str | None = None) -> list[dict[str, Any]]:
    """List invoices for an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
    """
    invoices = await _billing().list_invoices_all(organization_id=organization_id)
    return serialize_list(invoices)


@server.tool(tags={"billing", "read"})
@scaleway_tool
async def list_consumptions(
    organization_id: str | None = None,
    project_id: str | None = None,
    category_name: str | None = None,
    billing_period: str | None = None,
) -> list[dict[str, Any]]:
    """List current consumption (usage) records for an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        project_id: Optional project ID to filter consumption by.
        category_name: Optional product category name to filter by.
        billing_period: Optional billing period in ``YYYY-MM`` format.
    """
    consumptions = await _billing().list_consumptions_all(
        organization_id=organization_id,
        project_id=project_id,
        category_name=category_name,
        billing_period=billing_period,
    )
    return serialize_list(consumptions)


@server.tool(tags={"billing", "read"})
@scaleway_tool
async def list_projects(
    organization_id: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List account projects in an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        name: Optional case-insensitive name filter.
    """
    projects = await _projects().list_projects_all(organization_id=organization_id, name=name)
    return serialize_list(projects)


@server.tool(tags={"billing", "read"})
@scaleway_tool
async def get_project(project_id: str | None = None) -> dict[str, Any]:
    """Get details of a single account project by ID.

    Args:
        project_id: The project ID. Defaults to the configured project.
    """
    project = await _projects().get_project(project_id=project_id)
    return to_dict(project)


product = ProductModule(
    key="billing",
    namespace="billing",
    title="Billing & Account",
    server=server,
    permission_sets=("BillingReadOnly",),
    description=(
        "Scaleway Billing and Account (read-only): organization invoices, "
        "consumption, and account projects."
    ),
)
