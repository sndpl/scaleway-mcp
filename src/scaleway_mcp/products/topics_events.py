"""Scaleway Topics & Events (SNS-compatible Messaging & Queuing).

Two layers, like Queues:

* Management (Scaleway SDK, uses the account API key): activate the service and
  manage the dedicated SNS credentials.
* Data plane (aioboto3 against the SNS-compatible endpoint): create topics,
  publish messages, and manage subscriptions. The data plane authenticates with
  MnQ credentials (``SCW_SNS_ACCESS_KEY`` / ``SCW_SNS_SECRET_KEY``), which are
  *not* the account API key -- create them with ``create_credentials`` and set
  them in the environment.

Supported regions: ``fr-par``, ``nl-ams``.
"""

from __future__ import annotations

from typing import Any

import aioboto3
from fastmcp import FastMCP
from scaleway_async.mnq.v1beta1 import MnqV1Beta1SnsAPI, SnsPermissions

from ..client import default_region, get_client, get_mnq_credentials
from ..endpoints import sns_endpoint
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Topics & Events")


def _api() -> MnqV1Beta1SnsAPI:
    return MnqV1Beta1SnsAPI(get_client())


def _sns_client(region: str):
    """Return the aioboto3 SNS client async context manager for a region.

    Kept as a module-level function so tests can monkeypatch it.
    """
    access_key, secret_key = get_mnq_credentials("SNS")
    session = aioboto3.Session()
    return session.client(
        "sns",
        endpoint_url=sns_endpoint(region),
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )


# --- Management (Scaleway SDK) -------------------------------------------------


@server.tool(tags={"topics", "read"})
@scaleway_tool
async def get_info(region: str | None = None, project_id: str | None = None) -> dict[str, Any]:
    """Get the Topics & Events (SNS) service status and endpoint for a project.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    return to_dict(await _api().get_sns_info(region=region, project_id=project_id))


@server.tool(tags={"topics", "write"})
@scaleway_tool
async def activate(region: str | None = None, project_id: str | None = None) -> dict[str, Any]:
    """Activate the Topics & Events (SNS) service for a project and region.

    Must be called once before the data-plane tools work.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    return to_dict(await _api().activate_sns(region=region, project_id=project_id))


@server.tool(tags={"topics", "read"})
@scaleway_tool
async def list_credentials(
    region: str | None = None, project_id: str | None = None
) -> list[dict[str, Any]]:
    """List SNS credentials for a project (secret keys are not returned).

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    creds = await _api().list_sns_credentials_all(region=region, project_id=project_id)
    return serialize_list(creds)


@server.tool(tags={"topics", "write"})
@scaleway_tool
async def create_credentials(
    name: str | None = None,
    can_publish: bool = True,
    can_receive: bool = True,
    can_manage: bool = True,
    region: str | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Create SNS credentials for the data plane.

    The returned ``secret_key`` is shown only once -- capture it now and set it
    (with ``access_key``) as ``SCW_SNS_SECRET_KEY`` / ``SCW_SNS_ACCESS_KEY`` for
    the data-plane tools. MnQ resources are not taggable, so these are not tagged
    as managed by this server.

    Args:
        name: Optional credential name (auto-generated if omitted).
        can_publish: Allow publishing messages.
        can_receive: Allow receiving messages / managing subscriptions.
        can_manage: Allow creating/deleting topics.
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    permissions = SnsPermissions(
        can_publish=can_publish, can_receive=can_receive, can_manage=can_manage
    )
    credentials = await _api().create_sns_credentials(
        name=name, permissions=permissions, region=region, project_id=project_id
    )
    return to_dict(credentials)


@server.tool(tags={"topics", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_credentials(credentials_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete SNS credentials.

    Only available when ``SCW_ENABLE_DELETE=true``. MnQ resources carry no tags,
    so deletion also requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        credentials_id: The SNS credentials ID.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    ensure_deletable(None, credentials_id)
    await _api().delete_sns_credentials(sns_credentials_id=credentials_id, region=region)
    return {"deleted": credentials_id}


# --- Data plane (aioboto3, SNS-compatible) -------------------------------------


@server.tool(tags={"topics", "read"})
@scaleway_tool
async def list_topics(region: str | None = None) -> dict[str, Any]:
    """List topic ARNs in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sns_client(region) as sns:
        response = await sns.list_topics()
    return {"topics": to_dict(response.get("Topics", []))}


@server.tool(tags={"topics", "write"})
@scaleway_tool
async def create_topic(name: str, region: str | None = None) -> dict[str, Any]:
    """Create a topic.

    Args:
        name: Topic name (suffix ``.fifo`` for a FIFO topic).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sns_client(region) as sns:
        response = await sns.create_topic(Name=name)
    return {"name": name, "topic_arn": response.get("TopicArn")}


@server.tool(tags={"topics", "write"})
@scaleway_tool
async def publish(topic_arn: str, message: str, region: str | None = None) -> dict[str, Any]:
    """Publish a message to a topic.

    Note: SNS silently drops messages published to a topic with no subscribers.

    Args:
        topic_arn: The topic ARN (from ``create_topic`` or ``list_topics``).
        message: Message body.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sns_client(region) as sns:
        response = await sns.publish(TopicArn=topic_arn, Message=message)
    return to_dict(response)


@server.tool(tags={"topics", "write"})
@scaleway_tool
async def subscribe(
    topic_arn: str, protocol: str, endpoint: str, region: str | None = None
) -> dict[str, Any]:
    """Subscribe an endpoint to a topic.

    Args:
        topic_arn: The topic ARN.
        protocol: One of ``http``, ``https``, ``sqs``, ``lambda``.
        endpoint: The endpoint to receive notifications (URL, queue ARN, ...).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sns_client(region) as sns:
        response = await sns.subscribe(TopicArn=topic_arn, Protocol=protocol, Endpoint=endpoint)
    return {"subscription_arn": response.get("SubscriptionArn")}


@server.tool(tags={"topics", "read"})
@scaleway_tool
async def list_subscriptions(topic_arn: str, region: str | None = None) -> dict[str, Any]:
    """List the subscriptions of a topic.

    Args:
        topic_arn: The topic ARN.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sns_client(region) as sns:
        response = await sns.list_subscriptions_by_topic(TopicArn=topic_arn)
    return {"subscriptions": to_dict(response.get("Subscriptions", []))}


@server.tool(tags={"topics", "write"})
@scaleway_tool
async def unsubscribe(subscription_arn: str, region: str | None = None) -> dict[str, Any]:
    """Remove a subscription.

    Args:
        subscription_arn: The subscription ARN (from ``list_subscriptions``).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sns_client(region) as sns:
        await sns.unsubscribe(SubscriptionArn=subscription_arn)
    return {"unsubscribed": subscription_arn}


@server.tool(tags={"topics", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_topic(topic_arn: str, region: str | None = None) -> dict[str, Any]:
    """Delete a topic and all of its subscriptions.

    Only available when ``SCW_ENABLE_DELETE=true``. Topics carry no tags, so this
    also requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        topic_arn: The topic ARN.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    ensure_deletable(None, topic_arn)
    region = region or default_region()
    async with _sns_client(region) as sns:
        await sns.delete_topic(TopicArn=topic_arn)
    return {"deleted": topic_arn}


product = ProductModule(
    key="topics",
    namespace="topics",
    title="Topics & Events (SNS)",
    server=server,
    permission_sets=("MessagingAndQueuingFullAccess",),
    description=(
        "Scaleway Topics & Events (SNS-compatible): activate the service, manage "
        "credentials, and create topics, publish messages, and manage subscriptions."
    ),
)
