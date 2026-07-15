"""Integration tests for the Billing & Account product (read-only)."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp.products import billing


@dataclass
class FakeInvoice:
    id: str = "inv-1"
    organization_id: str = "org-1"
    total_taxed: str = "10.00"


@dataclass
class FakeConsumption:
    project_id: str = "proj-1"
    category_name: str = "compute"
    value: str = "5.00"


@dataclass
class FakeProject:
    id: str = "proj-1"
    name: str = "default"
    organization_id: str = "org-1"


@pytest.fixture
def bapi(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(billing, "_billing", lambda: api)
    return api


@pytest.fixture
def papi(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(billing, "_projects", lambda: api)
    return api


async def test_list_invoices(product_client, bapi):
    bapi.list_invoices_all.return_value = [FakeInvoice(id="inv-1"), FakeInvoice(id="inv-2")]
    async with product_client(billing.product) as client:
        result = await client.call_tool("billing_list_invoices", {})
    assert [row["id"] for row in result.data] == ["inv-1", "inv-2"]
    bapi.list_invoices_all.assert_awaited_once_with(organization_id=None)


async def test_list_invoices_with_org(product_client, bapi):
    bapi.list_invoices_all.return_value = [FakeInvoice(id="inv-9", organization_id="org-42")]
    async with product_client(billing.product) as client:
        result = await client.call_tool("billing_list_invoices", {"organization_id": "org-42"})
    assert result.data[0]["id"] == "inv-9"
    bapi.list_invoices_all.assert_awaited_once_with(organization_id="org-42")


async def test_list_consumptions(product_client, bapi):
    bapi.list_consumptions_all.return_value = [FakeConsumption(category_name="compute")]
    async with product_client(billing.product) as client:
        result = await client.call_tool(
            "billing_list_consumptions", {"category_name": "compute"}
        )
    assert result.data[0]["category_name"] == "compute"
    bapi.list_consumptions_all.assert_awaited_once_with(
        organization_id=None,
        project_id=None,
        category_name="compute",
        billing_period=None,
    )


async def test_list_projects(product_client, papi):
    papi.list_projects_all.return_value = [FakeProject(id="proj-1"), FakeProject(id="proj-2")]
    async with product_client(billing.product) as client:
        result = await client.call_tool("billing_list_projects", {})
    assert [row["id"] for row in result.data] == ["proj-1", "proj-2"]
    papi.list_projects_all.assert_awaited_once_with(organization_id=None, name=None)


async def test_get_project(product_client, papi):
    papi.get_project.return_value = FakeProject(id="proj-9", name="prod")
    async with product_client(billing.product) as client:
        result = await client.call_tool("billing_get_project", {"project_id": "proj-9"})
    assert result.data["id"] == "proj-9"
    assert result.data["name"] == "prod"
    papi.get_project.assert_awaited_once_with(project_id="proj-9")
