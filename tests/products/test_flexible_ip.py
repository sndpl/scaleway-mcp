"""Integration tests for the Flexible IP product."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.guardrails import MANAGED_TAG
from scaleway_mcp.products import flexible_ip


@dataclass
class FakeFlexibleIP:
    id: str = "fip-1"
    description: str = "test-fip"
    status: str = "ready"
    ip_address: str = "51.15.0.1"
    server_id: str | None = None
    tags: list[str] = field(default_factory=list)


@dataclass
class FakeAttachResponse:
    total_count: int = 1
    flexible_ips: list[FakeFlexibleIP] = field(default_factory=list)


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(flexible_ip, "_api", lambda: api)
    return api


async def test_list_flexible_ips(product_client, fake_api):
    fake_api.list_flexible_i_ps_all.return_value = [
        FakeFlexibleIP(id="fip-1"),
        FakeFlexibleIP(id="fip-2", description="other"),
    ]
    async with product_client(flexible_ip.product) as client:
        result = await client.call_tool(
            "flexible_ip_list_flexible_ips", {"zone": "fr-par-1"}
        )
    assert [row["id"] for row in result.data] == ["fip-1", "fip-2"]
    fake_api.list_flexible_i_ps_all.assert_awaited_once_with(zone="fr-par-1", tags=None)


async def test_get_flexible_ip(product_client, fake_api):
    fake_api.get_flexible_ip.return_value = FakeFlexibleIP(id="fip-9")
    async with product_client(flexible_ip.product) as client:
        result = await client.call_tool(
            "flexible_ip_get_flexible_ip", {"fip_id": "fip-9"}
        )
    assert result.data["id"] == "fip-9"
    fake_api.get_flexible_ip.assert_awaited_once_with(fip_id="fip-9", zone=None)


async def test_create_flexible_ip_injects_managed_tag(product_client, fake_api):
    fake_api.create_flexible_ip.return_value = FakeFlexibleIP(
        id="fip-new", tags=["env=test", MANAGED_TAG]
    )
    async with product_client(flexible_ip.product) as client:
        result = await client.call_tool(
            "flexible_ip_create_flexible_ip",
            {"description": "my ip", "tags": ["env=test"]},
        )
    assert result.data["id"] == "fip-new"
    kwargs = fake_api.create_flexible_ip.await_args.kwargs
    assert MANAGED_TAG in kwargs["tags"]
    assert "env=test" in kwargs["tags"]
    assert kwargs["is_ipv6"] is False


async def test_attach_flexible_ip(product_client, fake_api):
    fake_api.attach_flexible_ip.return_value = FakeAttachResponse(
        flexible_ips=[FakeFlexibleIP(id="fip-1", server_id="srv-1")]
    )
    async with product_client(flexible_ip.product) as client:
        result = await client.call_tool(
            "flexible_ip_attach_flexible_ip",
            {"fip_id": "fip-1", "server_id": "srv-1"},
        )
    assert result.data["flexible_ips"][0]["server_id"] == "srv-1"
    fake_api.attach_flexible_ip.assert_awaited_once_with(
        fips_ids=["fip-1"], server_id="srv-1", zone=None
    )


async def test_detach_flexible_ip(product_client, fake_api):
    fake_api.detach_flexible_ip.return_value = FakeAttachResponse(
        flexible_ips=[FakeFlexibleIP(id="fip-1")]
    )
    async with product_client(flexible_ip.product) as client:
        result = await client.call_tool(
            "flexible_ip_detach_flexible_ip", {"fip_id": "fip-1"}
        )
    assert result.data["total_count"] == 1
    fake_api.detach_flexible_ip.assert_awaited_once_with(fips_ids=["fip-1"], zone=None)


async def test_delete_requires_enable(product_client, fake_api):
    # With deletes disabled, the tool is not even registered.
    async with product_client(flexible_ip.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "flexible_ip_delete_flexible_ip" not in names


async def test_delete_managed_flexible_ip(monkeypatch, product_client, fake_api):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_flexible_ip.return_value = FakeFlexibleIP(id="fip-1", tags=[MANAGED_TAG])
    async with product_client(flexible_ip.product) as client:
        result = await client.call_tool(
            "flexible_ip_delete_flexible_ip", {"fip_id": "fip-1"}
        )
    assert result.data["deleted"] == "fip-1"
    fake_api.delete_flexible_ip.assert_awaited_once()


async def test_delete_untagged_blocked(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    fake_api.get_flexible_ip.return_value = FakeFlexibleIP(id="fip-1", tags=["other"])
    async with product_client(flexible_ip.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool(
                "flexible_ip_delete_flexible_ip", {"fip_id": "fip-1"}
            )
    fake_api.delete_flexible_ip.assert_not_awaited()
