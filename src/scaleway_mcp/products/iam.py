"""Scaleway IAM (Identity and Access Management).

IAM is a global product: users, applications, groups, policies, API keys and
SSH keys are organization-scoped, not region/zone-scoped, so no ``zone`` or
``region`` argument is exposed here.

Unlike most Scaleway resources, IAM resources are not tagged by this server.
Create tools therefore do not inject the ``created_by=scaleway-mcp`` managed
tag, and delete tools have no tag to inspect: they call
:func:`ensure_deletable` with ``None`` tags, which refuses every deletion
unless ``SCW_ALLOW_DELETE_UNTAGGED=true`` (in addition to ``SCW_ENABLE_DELETE``).
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.iam.v1alpha1 import IamV1Alpha1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway IAM")


def _api() -> IamV1Alpha1API:
    return IamV1Alpha1API(get_client())


@server.tool(tags={"iam", "read"})
@scaleway_tool
async def list_users(
    organization_id: str | None = None,
    tag: str | None = None,
) -> list[dict[str, Any]]:
    """List IAM users in an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        tag: Optional single tag to filter by.
    """
    users = await _api().list_users_all(organization_id=organization_id, tag=tag)
    return serialize_list(users)


@server.tool(tags={"iam", "read"})
@scaleway_tool
async def list_applications(
    organization_id: str | None = None,
    name: str | None = None,
    tag: str | None = None,
) -> list[dict[str, Any]]:
    """List IAM applications in an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        name: Optional name filter.
        tag: Optional single tag to filter by.
    """
    applications = await _api().list_applications_all(
        organization_id=organization_id, name=name, tag=tag
    )
    return serialize_list(applications)


@server.tool(tags={"iam", "read"})
@scaleway_tool
async def list_groups(
    organization_id: str | None = None,
    name: str | None = None,
    tag: str | None = None,
) -> list[dict[str, Any]]:
    """List IAM groups in an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        name: Optional name filter.
        tag: Optional single tag to filter by.
    """
    groups = await _api().list_groups_all(organization_id=organization_id, name=name, tag=tag)
    return serialize_list(groups)


@server.tool(tags={"iam", "read"})
@scaleway_tool
async def list_policies(
    organization_id: str | None = None,
    policy_name: str | None = None,
    tag: str | None = None,
) -> list[dict[str, Any]]:
    """List IAM policies in an organization.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        policy_name: Optional policy name filter.
        tag: Optional single tag to filter by.
    """
    policies = await _api().list_policies_all(
        organization_id=organization_id, policy_name=policy_name, tag=tag
    )
    return serialize_list(policies)


@server.tool(tags={"iam", "read"})
@scaleway_tool
async def list_api_keys(
    organization_id: str | None = None,
    application_id: str | None = None,
    user_id: str | None = None,
) -> list[dict[str, Any]]:
    """List IAM API keys.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        application_id: Optionally filter to keys owned by this application.
        user_id: Optionally filter to keys owned by this user.
    """
    api_keys = await _api().list_api_keys_all(
        organization_id=organization_id, application_id=application_id, user_id=user_id
    )
    return serialize_list(api_keys)


@server.tool(tags={"iam", "read"})
@scaleway_tool
async def list_ssh_keys(
    organization_id: str | None = None,
    name: str | None = None,
    project_id: str | None = None,
) -> list[dict[str, Any]]:
    """List IAM SSH keys.

    Args:
        organization_id: Organization ID. Defaults to the configured organization.
        name: Optional name filter.
        project_id: Optionally filter to SSH keys in this project.
    """
    ssh_keys = await _api().list_ssh_keys_all(
        organization_id=organization_id, name=name, project_id=project_id
    )
    return serialize_list(ssh_keys)


@server.tool(tags={"iam", "write"})
@scaleway_tool
async def create_application(
    description: str,
    name: str | None = None,
    organization_id: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Create an IAM application.

    Unlike compute resources, this server does not inject a managed tag onto
    IAM applications; any ``tags`` you pass are stored verbatim. As a result,
    ``delete_application`` cannot recognise applications as server-created and
    requires ``SCW_ALLOW_DELETE_UNTAGGED=true`` to remove them.

    Args:
        description: Description of the application (max 200 characters).
        name: Optional application name (max 64 characters).
        organization_id: Organization ID. Defaults to the configured organization.
        tags: Optional tags stored on the application (maximum of 10).
    """
    response = await _api().create_application(
        description=description,
        name=name,
        organization_id=organization_id,
        tags=tags,
    )
    return to_dict(response)


@server.tool(tags={"iam", "write"})
@scaleway_tool
async def create_api_key(
    description: str,
    application_id: str | None = None,
    user_id: str | None = None,
    default_project_id: str | None = None,
) -> dict[str, Any]:
    """Create an IAM API key for an application or a user.

    Sensitive and persistent: this mints long-lived credentials that outlive the
    session and are not removed by disabling deletes. The secret key is returned
    only once in the response. Only expose the ``iam`` product to trusted agents.

    Exactly one of ``application_id`` or ``user_id`` identifies the bearer.

    API keys carry no tags, so ``delete_api_key`` requires
    ``SCW_ALLOW_DELETE_UNTAGGED=true`` to remove them.

    Args:
        description: Description of the API key (max 200 characters).
        application_id: ID of the owning application (mutually exclusive with ``user_id``).
        user_id: ID of the owning user (mutually exclusive with ``application_id``).
        default_project_id: Default project ID to use with Object Storage.
    """
    response = await _api().create_api_key(
        description=description,
        application_id=application_id,
        user_id=user_id,
        default_project_id=default_project_id,
    )
    return to_dict(response)


@server.tool(tags={"iam", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_application(application_id: str) -> dict[str, Any]:
    """Delete an IAM application.

    WARNING: this affects access control. Deleting an application is
    irreversible and automatically deletes the application's API keys; policies
    granting access through it stop applying.

    Only available when ``SCW_ENABLE_DELETE=true``. IAM applications are not
    tagged by this server, so deletion is additionally refused unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        application_id: The application ID.
    """
    ensure_deletable(None, application_id)
    await _api().delete_application(application_id=application_id)
    return {"deleted": application_id}


@server.tool(tags={"iam", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_api_key(access_key: str) -> dict[str, Any]:
    """Delete an IAM API key.

    WARNING: this affects access control. Deleting an API key is irreversible;
    any integration still using it will lose access immediately.

    Only available when ``SCW_ENABLE_DELETE=true``. IAM API keys carry no tags,
    so deletion is additionally refused unless ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        access_key: The access key of the API key to delete.
    """
    ensure_deletable(None, access_key)
    await _api().delete_api_key(access_key=access_key)
    return {"deleted": access_key}


product = ProductModule(
    key="iam",
    namespace="iam",
    title="IAM",
    server=server,
    permission_sets=("IAMManager",),
    description=(
        "Scaleway Identity and Access Management (global): users, applications, "
        "groups, policies, API keys, and SSH keys."
    ),
)
