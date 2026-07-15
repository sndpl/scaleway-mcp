"""Scaleway Secret Manager.

Store, access, version, and manage sensitive data such as passwords, API keys
and certificates. Follows the per-resource pattern documented in CONTRIBUTING.md
(see ``instances.py`` for the reference implementation).
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.secret.v1beta1 import SecretV1Beta1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Secret Manager")


def _api() -> SecretV1Beta1API:
    return SecretV1Beta1API(get_client())


@server.tool(tags={"secret", "read"})
@scaleway_tool
async def list_secrets(
    region: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """List secrets in a region.

    Only secrets that are not scheduled for deletion are returned.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional secret name filter.
        tags: Optional list of tags to filter by.
    """
    secrets = await _api().list_secrets_all(
        region=region, name=name, tags=tags, scheduled_for_deletion=False
    )
    return serialize_list(secrets)


@server.tool(tags={"secret", "read"})
@scaleway_tool
async def get_secret(secret_id: str, region: str | None = None) -> dict[str, Any]:
    """Get metadata of a single secret by ID.

    This returns metadata only (name, tags, version count, ...), never the
    stored secret value. Use ``access_secret_version`` to read a value.

    Args:
        secret_id: The secret ID.
        region: Region to target. Defaults to the configured region.
    """
    response = await _api().get_secret(secret_id=secret_id, region=region)
    return to_dict(response)


@server.tool(tags={"secret", "write"})
@scaleway_tool
async def create_secret(
    name: str,
    region: str | None = None,
    tags: list[str] | None = None,
    description: str | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a secret.

    The secret is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server. Creating a secret only
    provisions the container; add a value with ``create_secret_version``.

    Args:
        name: Name of the secret.
        region: Region to target. Defaults to the configured region.
        tags: Optional additional tags.
        description: Optional description of the secret.
        project: Optional project ID. Defaults to the configured project.
    """
    response = await _api().create_secret(
        name=name,
        protected=False,
        region=region,
        project_id=project,
        tags=apply_managed_tag(tags),
        description=description,
    )
    return to_dict(response)


@server.tool(tags={"secret", "read"})
@scaleway_tool
async def list_secret_versions(
    secret_id: str, region: str | None = None
) -> list[dict[str, Any]]:
    """List the versions of a secret.

    Returns version metadata (revision, status, timestamps) only, never the
    stored values.

    Args:
        secret_id: The secret ID.
        region: Region to target. Defaults to the configured region.
    """
    versions = await _api().list_secret_versions_all(secret_id=secret_id, region=region)
    return serialize_list(versions)


@server.tool(tags={"secret", "read"})
@scaleway_tool
async def access_secret_version(
    secret_id: str,
    revision: str = "latest",
    region: str | None = None,
) -> dict[str, Any]:
    """Access the value stored in a secret's version.

    WARNING: this returns SENSITIVE DATA. The ``data`` field of the result is
    the base64-encoded secret payload. Handle and log the result with care.

    Args:
        secret_id: The secret ID.
        revision: Version to read: a revision number, ``latest`` (default), or
            ``latest_enabled``.
        region: Region to target. Defaults to the configured region.
    """
    response = await _api().access_secret_version(
        secret_id=secret_id, revision=revision, region=region
    )
    return to_dict(response)


@server.tool(tags={"secret", "write"})
@scaleway_tool
async def create_secret_version(
    secret_id: str,
    data: str,
    region: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Add a new version (value) to an existing secret.

    Args:
        secret_id: The secret ID.
        data: The base64-encoded secret payload of the new version.
        region: Region to target. Defaults to the configured region.
        description: Optional description of the version.
    """
    response = await _api().create_secret_version(
        secret_id=secret_id, data=data, region=region, description=description
    )
    return to_dict(response)


@server.tool(tags={"secret", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_secret(secret_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete a secret and all of its versions.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses secrets not created
    by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        secret_id: The secret ID.
        region: Region to target. Defaults to the configured region.
    """
    api = _api()
    current = await api.get_secret(secret_id=secret_id, region=region)
    ensure_deletable(current.tags, secret_id)
    await api.delete_secret(secret_id=secret_id, region=region)
    return {"deleted": secret_id, "region": region}


product = ProductModule(
    key="secret",
    namespace="secrets",
    title="Secret Manager",
    server=server,
    permission_sets=("SecretManagerFullAccess",),
    description=(
        "Scaleway Secret Manager: store, version, and access sensitive data "
        "such as passwords, API keys, and certificates."
    ),
)
