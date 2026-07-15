"""Integration tests for the Domains & DNS product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.products import domains


@dataclass
class FakeDNSZone:
    domain: str = "example.com"
    subdomain: str = "www"
    status: str = "active"


@dataclass
class FakeRecord:
    id: str = "rec-1"
    name: str = "www"
    type_: str = "A"
    data: str = "1.2.3.4"


@dataclass
class FakeDomainSummary:
    domain: str = "example.com"
    status: str = "active"


@dataclass
class FakeUpdateResponse:
    records: list[FakeRecord] = field(default_factory=list)


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(domains, "_api", lambda: api)
    return api


@pytest.fixture
def fake_registrar(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(domains, "_registrar_api", lambda: api)
    return api


async def test_list_dns_zones(product_client, fake_api):
    fake_api.list_dns_zones_all.return_value = [
        FakeDNSZone(subdomain="www"),
        FakeDNSZone(subdomain="api"),
    ]
    async with product_client(domains.product) as client:
        result = await client.call_tool("domains_list_dns_zones", {"domain": "example.com"})
    assert [row["subdomain"] for row in result.data] == ["www", "api"]
    fake_api.list_dns_zones_all.assert_awaited_once_with(domain="example.com")


async def test_list_dns_zone_records(product_client, fake_api):
    fake_api.list_dns_zone_records_all.return_value = [
        FakeRecord(id="rec-1"),
        FakeRecord(id="rec-2", name="api"),
    ]
    async with product_client(domains.product) as client:
        result = await client.call_tool(
            "domains_list_dns_zone_records", {"dns_zone": "example.com"}
        )
    assert [row["id"] for row in result.data] == ["rec-1", "rec-2"]
    fake_api.list_dns_zone_records_all.assert_awaited_once_with(dns_zone="example.com", name="")


async def test_list_domains(product_client, fake_registrar):
    fake_registrar.list_domains_all.return_value = [FakeDomainSummary(domain="example.com")]
    async with product_client(domains.product) as client:
        result = await client.call_tool("domains_list_domains", {})
    assert result.data[0]["domain"] == "example.com"
    fake_registrar.list_domains_all.assert_awaited_once_with(domain=None)


async def test_update_dns_zone_records_marshals_changes(product_client, fake_api):
    fake_api.update_dns_zone_records.return_value = FakeUpdateResponse(records=[FakeRecord()])
    changes = [{"add": {"records": [{"name": "www", "type": "A", "data": "1.2.3.4", "ttl": 3600}]}}]
    async with product_client(domains.product) as client:
        result = await client.call_tool(
            "domains_update_dns_zone_records",
            {"dns_zone": "example.com", "changes": changes},
        )
    assert result.data["records"][0]["id"] == "rec-1"
    kwargs = fake_api.update_dns_zone_records.await_args.kwargs
    # The raw changeset dicts are converted into SDK RecordChange objects.
    assert kwargs["dns_zone"] == "example.com"
    assert kwargs["disallow_new_zone_creation"] is True
    assert kwargs["changes"][0].add is not None
    assert kwargs["changes"][0].add.records[0].name == "www"


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(domains.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "domains_delete_dns_zone" not in names


async def test_delete_untagged_blocked_by_default(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    # Deletes enabled, but zones have no tags and untagged deletes are not allowed.
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(domains.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("domains_delete_dns_zone", {"dns_zone": "sub.example.com"})
    fake_api.delete_dns_zone.assert_not_awaited()


async def test_delete_allowed_with_untagged_override(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    async with product_client(domains.product) as client:
        result = await client.call_tool(
            "domains_delete_dns_zone", {"dns_zone": "sub.example.com"}
        )
    assert result.data["deleted"] == "sub.example.com"
    fake_api.delete_dns_zone.assert_awaited_once_with(dns_zone="sub.example.com")
