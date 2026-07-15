"""Scaleway Queues (SQS-compatible Messaging & Queuing).

This product has two layers:

* Management (Scaleway SDK, uses the account API key): activate the service and
  manage the dedicated SQS credentials.
* Data plane (aioboto3 against the SQS-compatible endpoint): create queues and
  send/receive messages. The data plane authenticates with MnQ credentials
  (``SCW_SQS_ACCESS_KEY`` / ``SCW_SQS_SECRET_KEY``), which are *not* the account
  API key -- create them with ``create_credentials`` and set them in the
  environment.

Supported regions: ``fr-par``, ``nl-ams``.
"""

from __future__ import annotations

from typing import Any

import aioboto3
from fastmcp import FastMCP
from scaleway_async.mnq.v1beta1 import MnqV1Beta1SqsAPI, SqsPermissions

from ..client import default_region, get_client, get_mnq_credentials
from ..endpoints import sqs_endpoint
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Queues")


def _api() -> MnqV1Beta1SqsAPI:
    return MnqV1Beta1SqsAPI(get_client())


def _sqs_client(region: str):
    """Return the aioboto3 SQS client async context manager for a region.

    Kept as a module-level function so tests can monkeypatch it.
    """
    access_key, secret_key = get_mnq_credentials("SQS")
    session = aioboto3.Session()
    return session.client(
        "sqs",
        endpoint_url=sqs_endpoint(region),
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )


async def _resolve_queue_url(sqs: Any, queue_name: str) -> str:
    response = await sqs.get_queue_url(QueueName=queue_name)
    return response["QueueUrl"]


# --- Management (Scaleway SDK) -------------------------------------------------


@server.tool(tags={"queues", "read"})
@scaleway_tool
async def get_info(region: str | None = None, project_id: str | None = None) -> dict[str, Any]:
    """Get the Queues (SQS) service status and endpoint for a project.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    return to_dict(await _api().get_sqs_info(region=region, project_id=project_id))


@server.tool(tags={"queues", "write"})
@scaleway_tool
async def activate(region: str | None = None, project_id: str | None = None) -> dict[str, Any]:
    """Activate the Queues (SQS) service for a project and region.

    Must be called once before the data-plane tools work.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    return to_dict(await _api().activate_sqs(region=region, project_id=project_id))


@server.tool(tags={"queues", "read"})
@scaleway_tool
async def list_credentials(
    region: str | None = None, project_id: str | None = None
) -> list[dict[str, Any]]:
    """List SQS credentials for a project (secret keys are not returned).

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    creds = await _api().list_sqs_credentials_all(region=region, project_id=project_id)
    return serialize_list(creds)


@server.tool(tags={"queues", "write"})
@scaleway_tool
async def create_credentials(
    name: str | None = None,
    can_publish: bool = True,
    can_receive: bool = True,
    can_manage: bool = True,
    region: str | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Create SQS credentials for the data plane.

    The returned ``secret_key`` is shown only once -- capture it now and set it
    (with ``access_key``) as ``SCW_SQS_SECRET_KEY`` / ``SCW_SQS_ACCESS_KEY`` for
    the data-plane tools. MnQ resources are not taggable, so these are not tagged
    as managed by this server.

    Args:
        name: Optional credential name (auto-generated if omitted).
        can_publish: Allow sending messages.
        can_receive: Allow receiving/deleting messages.
        can_manage: Allow creating/deleting queues.
        region: Region such as ``fr-par``. Defaults to the configured region.
        project_id: Project ID. Defaults to the configured project.
    """
    permissions = SqsPermissions(
        can_publish=can_publish, can_receive=can_receive, can_manage=can_manage
    )
    credentials = await _api().create_sqs_credentials(
        name=name, permissions=permissions, region=region, project_id=project_id
    )
    return to_dict(credentials)


@server.tool(tags={"queues", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_credentials(credentials_id: str, region: str | None = None) -> dict[str, Any]:
    """Delete SQS credentials.

    Only available when ``SCW_ENABLE_DELETE=true``. MnQ resources carry no tags,
    so deletion also requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        credentials_id: The SQS credentials ID.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    ensure_deletable(None, credentials_id)
    await _api().delete_sqs_credentials(sqs_credentials_id=credentials_id, region=region)
    return {"deleted": credentials_id}


# --- Data plane (aioboto3, SQS-compatible) -------------------------------------


@server.tool(tags={"queues", "read"})
@scaleway_tool
async def list_queues(region: str | None = None) -> dict[str, Any]:
    """List queue URLs in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        response = await sqs.list_queues()
    return {"queue_urls": to_dict(response.get("QueueUrls", []))}


@server.tool(tags={"queues", "write"})
@scaleway_tool
async def create_queue(name: str, region: str | None = None) -> dict[str, Any]:
    """Create a queue.

    Args:
        name: Queue name (suffix ``.fifo`` for a FIFO queue).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        response = await sqs.create_queue(QueueName=name)
    return {"name": name, "queue_url": response.get("QueueUrl")}


@server.tool(tags={"queues", "read"})
@scaleway_tool
async def get_queue_url(name: str, region: str | None = None) -> dict[str, Any]:
    """Resolve a queue name to its URL.

    Args:
        name: Queue name.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        return {"name": name, "queue_url": await _resolve_queue_url(sqs, name)}


@server.tool(tags={"queues", "write"})
@scaleway_tool
async def send_message(queue_name: str, body: str, region: str | None = None) -> dict[str, Any]:
    """Send a message to a queue.

    Args:
        queue_name: Queue name.
        body: Message body.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        queue_url = await _resolve_queue_url(sqs, queue_name)
        response = await sqs.send_message(QueueUrl=queue_url, MessageBody=body)
    return to_dict(response)


@server.tool(tags={"queues", "read"})
@scaleway_tool
async def receive_messages(
    queue_name: str,
    max_messages: int = 1,
    wait_time_seconds: int = 0,
    region: str | None = None,
) -> dict[str, Any]:
    """Receive messages from a queue.

    Each returned message includes a ``ReceiptHandle`` needed to delete it after
    processing (see ``delete_message``).

    Args:
        queue_name: Queue name.
        max_messages: Maximum messages to return (1-10).
        wait_time_seconds: Long-poll wait time in seconds (0-20).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        queue_url = await _resolve_queue_url(sqs, queue_name)
        response = await sqs.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=max_messages,
            WaitTimeSeconds=wait_time_seconds,
        )
    return {"messages": to_dict(response.get("Messages", []))}


@server.tool(tags={"queues", "write"})
@scaleway_tool
async def delete_message(
    queue_name: str, receipt_handle: str, region: str | None = None
) -> dict[str, Any]:
    """Delete (acknowledge) a received message.

    This is the normal end of the receive/process/delete cycle, not an
    infrastructure delete, so it is not gated by ``SCW_ENABLE_DELETE``.

    Args:
        queue_name: Queue name.
        receipt_handle: The ReceiptHandle from ``receive_messages``.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        queue_url = await _resolve_queue_url(sqs, queue_name)
        await sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
    return {"deleted": True, "queue_name": queue_name}


@server.tool(tags={"queues", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def purge_queue(queue_name: str, region: str | None = None) -> dict[str, Any]:
    """Delete all messages in a queue.

    Only available when ``SCW_ENABLE_DELETE=true``. Queues carry no tags, so this
    also requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        queue_name: Queue name.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    ensure_deletable(None, queue_name)
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        queue_url = await _resolve_queue_url(sqs, queue_name)
        await sqs.purge_queue(QueueUrl=queue_url)
    return {"purged": queue_name}


@server.tool(tags={"queues", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_queue(queue_name: str, region: str | None = None) -> dict[str, Any]:
    """Delete a queue and all of its messages.

    Only available when ``SCW_ENABLE_DELETE=true``. Queues carry no tags, so this
    also requires ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        queue_name: Queue name.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    ensure_deletable(None, queue_name)
    region = region or default_region()
    async with _sqs_client(region) as sqs:
        queue_url = await _resolve_queue_url(sqs, queue_name)
        await sqs.delete_queue(QueueUrl=queue_url)
    return {"deleted": queue_name}


product = ProductModule(
    key="queues",
    namespace="queues",
    title="Queues (SQS)",
    server=server,
    permission_sets=("MessagingAndQueuingFullAccess",),
    description=(
        "Scaleway Queues (SQS-compatible): activate the service, manage credentials, "
        "and create queues and send/receive messages."
    ),
)
