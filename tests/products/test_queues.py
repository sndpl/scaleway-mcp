"""Tests for the Queues (SQS) product: management + data plane."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.products import queues


@dataclass
class FakeSqsInfo:
    status: str = "enabled"
    sqs_endpoint_url: str = "https://sqs.mnq.fr-par.scaleway.com"
    project_id: str = "proj-1"
    region: str = "fr-par"


@dataclass
class FakeSqsCredentials:
    id: str = "cred-1"
    name: str = "mnq_sqs_key"
    access_key: str = "SCWMNQSQS"
    secret_key: str | None = "sqs-secret-once"


class FakeCM:
    """Minimal async context manager yielding a mock client."""

    def __init__(self, client):
        self._client = client

    async def __aenter__(self):
        return self._client

    async def __aexit__(self, *args):
        return False


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(queues, "_api", lambda: api)
    return api


@pytest.fixture
def sqs(monkeypatch):
    client = AsyncMock()
    client.get_queue_url.return_value = {"QueueUrl": "https://sqs.mnq.fr-par.scaleway.com/q"}
    monkeypatch.setattr(queues, "_sqs_client", lambda region: FakeCM(client))
    return client


# --- Management ----------------------------------------------------------------


async def test_get_info(product_client, fake_api):
    fake_api.get_sqs_info.return_value = FakeSqsInfo()
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_get_info", {})
    assert result.data["status"] == "enabled"


async def test_activate(product_client, fake_api):
    fake_api.activate_sqs.return_value = FakeSqsInfo(status="enabled")
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_activate", {})
    assert result.data["status"] == "enabled"
    fake_api.activate_sqs.assert_awaited_once()


async def test_create_credentials_returns_secret(product_client, fake_api):
    fake_api.create_sqs_credentials.return_value = FakeSqsCredentials()
    async with product_client(queues.product) as client:
        result = await client.call_tool(
            "queues_create_credentials", {"name": "mine", "can_manage": False}
        )
    assert result.data["secret_key"] == "sqs-secret-once"
    permissions = fake_api.create_sqs_credentials.await_args.kwargs["permissions"]
    assert permissions.can_publish is True
    assert permissions.can_manage is False


async def test_list_credentials(product_client, fake_api):
    fake_api.list_sqs_credentials_all.return_value = [FakeSqsCredentials(id="c1")]
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_list_credentials", {})
    assert result.data[0]["id"] == "c1"


async def test_delete_credentials_hidden_by_default(product_client, fake_api):
    async with product_client(queues.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "queues_delete_credentials" not in names


async def test_delete_credentials_requires_untagged_override(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(queues.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("queues_delete_credentials", {"credentials_id": "cred-1"})
    fake_api.delete_sqs_credentials.assert_not_awaited()


# --- Data plane ----------------------------------------------------------------


async def test_list_queues(product_client, sqs):
    sqs.list_queues.return_value = {"QueueUrls": ["https://.../a", "https://.../b"]}
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_list_queues", {})
    assert result.data["queue_urls"] == ["https://.../a", "https://.../b"]


async def test_create_queue(product_client, sqs):
    sqs.create_queue.return_value = {"QueueUrl": "https://.../new"}
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_create_queue", {"name": "new"})
    assert result.data == {"name": "new", "queue_url": "https://.../new"}
    sqs.create_queue.assert_awaited_once_with(QueueName="new")


async def test_get_queue_url(product_client, sqs):
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_get_queue_url", {"name": "q"})
    assert result.data == {"name": "q", "queue_url": "https://sqs.mnq.fr-par.scaleway.com/q"}
    sqs.get_queue_url.assert_awaited_once_with(QueueName="q")


async def test_send_message_resolves_url(product_client, sqs):
    sqs.send_message.return_value = {"MessageId": "m-1"}
    async with product_client(queues.product) as client:
        result = await client.call_tool(
            "queues_send_message", {"queue_name": "q", "body": "hello"}
        )
    assert result.data["MessageId"] == "m-1"
    sqs.get_queue_url.assert_awaited_once_with(QueueName="q")
    sqs.send_message.assert_awaited_once_with(
        QueueUrl="https://sqs.mnq.fr-par.scaleway.com/q", MessageBody="hello"
    )


async def test_receive_messages(product_client, sqs):
    sqs.receive_message.return_value = {"Messages": [{"MessageId": "m-1", "ReceiptHandle": "rh"}]}
    async with product_client(queues.product) as client:
        result = await client.call_tool(
            "queues_receive_messages", {"queue_name": "q", "max_messages": 5}
        )
    assert result.data["messages"][0]["ReceiptHandle"] == "rh"
    assert sqs.receive_message.await_args.kwargs["MaxNumberOfMessages"] == 5


async def test_delete_message_not_destructive_gated(product_client, sqs):
    # delete_message is a routine consume ack, always available (no SCW_ENABLE_DELETE).
    sqs.delete_message.return_value = {}
    async with product_client(queues.product) as client:
        names = {tool.name for tool in await client.list_tools()}
        assert "queues_delete_message" in names
        result = await client.call_tool(
            "queues_delete_message", {"queue_name": "q", "receipt_handle": "rh"}
        )
    assert result.data["deleted"] is True
    sqs.delete_message.assert_awaited_once_with(
        QueueUrl="https://sqs.mnq.fr-par.scaleway.com/q", ReceiptHandle="rh"
    )


async def test_delete_queue_gating(monkeypatch, product_client, sqs):
    from fastmcp.exceptions import ToolError

    # Hidden without enable.
    async with product_client(queues.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "queues_delete_queue" not in names
    assert "queues_purge_queue" not in names

    # Enabled but no tags -> refused without the untagged override.
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(queues.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("queues_delete_queue", {"queue_name": "q"})
    sqs.delete_queue.assert_not_awaited()


async def test_delete_queue_with_override(monkeypatch, product_client, sqs):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    sqs.delete_queue.return_value = {}
    async with product_client(queues.product) as client:
        result = await client.call_tool("queues_delete_queue", {"queue_name": "q"})
    assert result.data["deleted"] == "q"
    sqs.delete_queue.assert_awaited_once()
