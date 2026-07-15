"""Scaleway Domains & DNS.

Two Scaleway APIs live behind this one product. DNS zones and records are
managed through :class:`DomainV2Beta1API`; the domain registrar (the list of
registered domain names) lives on :class:`DomainV2Beta1RegistrarAPI`. Both are
global services: unlike Instances, their methods take no region or zone.

DNS zones, DNS records and registered domains have no ``tags`` field, so this
product does not apply the ``created_by=scaleway-mcp`` managed tag. As a
consequence the guarded ``delete_dns_zone`` tool can only ever treat a zone as
untagged, and therefore refuses to delete unless ``SCW_ALLOW_DELETE_UNTAGGED``
is set (in addition to ``SCW_ENABLE_DELETE``).
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.domain.v2beta1 import DomainV2Beta1API, DomainV2Beta1RegistrarAPI
from scaleway_async.domain.v2beta1.marshalling import unmarshal_RecordChange

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Domains & DNS")


def _api() -> DomainV2Beta1API:
    return DomainV2Beta1API(get_client())


def _registrar_api() -> DomainV2Beta1RegistrarAPI:
    return DomainV2Beta1RegistrarAPI(get_client())


@server.tool(tags={"domain", "read"})
@scaleway_tool
async def list_dns_zones(domain: str) -> list[dict[str, Any]]:
    """List the DNS zones (subdomains) managed under a domain.

    This is a global service, so no region or zone applies.

    Args:
        domain: The parent domain name, e.g. ``example.com``.
    """
    zones = await _api().list_dns_zones_all(domain=domain)
    return serialize_list(zones)


@server.tool(tags={"domain", "read"})
@scaleway_tool
async def list_dns_zone_records(dns_zone: str, name: str = "") -> list[dict[str, Any]]:
    """List the DNS records in a DNS zone.

    This is a global service, so no region or zone applies.

    Args:
        dns_zone: The DNS zone to list records for, e.g. ``example.com`` or
            ``sub.example.com``.
        name: Optional record name filter (e.g. ``www``). Empty lists every
            record in the zone.
    """
    records = await _api().list_dns_zone_records_all(dns_zone=dns_zone, name=name)
    return serialize_list(records)


@server.tool(tags={"domain", "read"})
@scaleway_tool
async def list_domains(domain: str | None = None) -> list[dict[str, Any]]:
    """List the domain names registered in the account (registrar).

    This is a global service, so no region or zone applies.

    Args:
        domain: Optional exact domain-name filter, e.g. ``example.com``.
    """
    domains = await _registrar_api().list_domains_all(domain=domain)
    return serialize_list(domains)


@server.tool(tags={"domain", "write"})
@scaleway_tool
async def update_dns_zone_records(
    dns_zone: str,
    changes: list[dict[str, Any]],
    disallow_new_zone_creation: bool = True,
    return_all_records: bool | None = None,
) -> dict[str, Any]:
    """Apply a changeset to the records of a DNS zone.

    Records have no tags, so nothing created here carries the managed marker.

    Each entry in ``changes`` is a Scaleway record-change object with exactly one
    of the keys ``add``, ``set``, ``delete`` or ``clear``. For example::

        [{"add": {"records": [
            {"name": "www", "type": "A", "data": "1.2.3.4", "ttl": 3600}
        ]}}]

    Args:
        dns_zone: The DNS zone to modify, e.g. ``example.com``.
        changes: List of record-change objects (see above).
        disallow_new_zone_creation: If True (default), fail rather than
            implicitly create the zone when it does not exist yet.
        return_all_records: If True, the response includes every record in the
            zone rather than only those affected.
    """
    record_changes = [unmarshal_RecordChange(change) for change in changes]
    response = await _api().update_dns_zone_records(
        dns_zone=dns_zone,
        changes=record_changes,
        disallow_new_zone_creation=disallow_new_zone_creation,
        return_all_records=return_all_records,
    )
    return to_dict(response)


@server.tool(tags={"domain", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_dns_zone(dns_zone: str) -> dict[str, Any]:
    """Delete a DNS zone and all of its records.

    Only available when ``SCW_ENABLE_DELETE=true``. DNS zones have no tags, so
    they can never carry the ``created_by=scaleway-mcp`` marker; this tool
    therefore always treats the zone as untagged and refuses unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true`` is also set.

    Args:
        dns_zone: The DNS zone to delete, e.g. ``sub.example.com``.
    """
    ensure_deletable(None, dns_zone)
    await _api().delete_dns_zone(dns_zone=dns_zone)
    return {"deleted": dns_zone}


product = ProductModule(
    key="domain",
    namespace="domains",
    title="Domains & DNS",
    server=server,
    permission_sets=("DomainsDNSFullAccess",),
    description=(
        "Scaleway Domains & DNS: registered domains, DNS zones, and DNS "
        "records (a global service with no tags support)."
    ),
)
