"""Tests for the Topics & Events (SNS) product: management + data plane."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest

from scaleway_mcp import config
from scaleway_mcp.products import topics_events


@dataclass
class FakeSnsInfo:
    status: str = "enabled"
    sns_endpoint_url: str = "https://sns.mnq.fr-par.scaleway.com"
    project_id: str = "proj-1"
    region: str = "fr-par"


@dataclass
class FakeSnsCredentials:
    id: str = "cred-1"
    name: str = "mnq_sns_key"
    access_key: str = "SCWMNQSNS"
    secret_key: str | None = "sns-secret-once"


class FakeCM:
    def __init__(self, client):
        self._client = client

    async def __aenter__(self):
        return self._client

    async def __aexit__(self, *args):
        return False


@pytest.fixture
def fake_api(monkeypatch):
    api = AsyncMock()
    monkeypatch.setattr(topics_events, "_api", lambda: api)
    return api


@pytest.fixture
def sns(monkeypatch):
    client = AsyncMock()
    monkeypatch.setattr(topics_events, "_sns_client", lambda region: FakeCM(client))
    return client


# --- Management ----------------------------------------------------------------


async def test_get_info(product_client, fake_api):
    fake_api.get_sns_info.return_value = FakeSnsInfo()
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_get_info", {})
    assert result.data["status"] == "enabled"


async def test_create_credentials_returns_secret(product_client, fake_api):
    fake_api.create_sns_credentials.return_value = FakeSnsCredentials()
    async with product_client(topics_events.product) as client:
        result = await client.call_tool(
            "topics_create_credentials", {"name": "mine", "can_publish": False}
        )
    assert result.data["secret_key"] == "sns-secret-once"
    permissions = fake_api.create_sns_credentials.await_args.kwargs["permissions"]
    assert permissions.can_publish is False
    assert permissions.can_receive is True


async def test_list_credentials(product_client, fake_api):
    fake_api.list_sns_credentials_all.return_value = [FakeSnsCredentials(id="c1")]
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_list_credentials", {})
    assert result.data[0]["id"] == "c1"


async def test_activate(product_client, fake_api):
    fake_api.activate_sns.return_value = FakeSnsInfo(status="enabled")
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_activate", {})
    assert result.data["status"] == "enabled"
    fake_api.activate_sns.assert_awaited_once()


async def test_delete_credentials_gating(monkeypatch, product_client, fake_api):
    from fastmcp.exceptions import ToolError

    async with product_client(topics_events.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "topics_delete_credentials" not in names

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(topics_events.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("topics_delete_credentials", {"credentials_id": "cred-1"})
    fake_api.delete_sns_credentials.assert_not_awaited()


# --- Data plane ----------------------------------------------------------------


async def test_list_topics(product_client, sns):
    sns.list_topics.return_value = {"Topics": [{"TopicArn": "arn:a"}, {"TopicArn": "arn:b"}]}
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_list_topics", {})
    assert [t["TopicArn"] for t in result.data["topics"]] == ["arn:a", "arn:b"]


async def test_create_topic(product_client, sns):
    sns.create_topic.return_value = {"TopicArn": "arn:new"}
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_create_topic", {"name": "new"})
    assert result.data == {"name": "new", "topic_arn": "arn:new"}
    sns.create_topic.assert_awaited_once_with(Name="new")


async def test_publish(product_client, sns):
    sns.publish.return_value = {"MessageId": "m-1"}
    async with product_client(topics_events.product) as client:
        result = await client.call_tool(
            "topics_publish", {"topic_arn": "arn:new", "message": "hi"}
        )
    assert result.data["MessageId"] == "m-1"
    sns.publish.assert_awaited_once_with(TopicArn="arn:new", Message="hi")


async def test_subscribe(product_client, sns):
    sns.subscribe.return_value = {"SubscriptionArn": "arn:sub"}
    async with product_client(topics_events.product) as client:
        result = await client.call_tool(
            "topics_subscribe",
            {"topic_arn": "arn:new", "protocol": "https", "endpoint": "https://hook"},
        )
    assert result.data["subscription_arn"] == "arn:sub"
    sns.subscribe.assert_awaited_once_with(
        TopicArn="arn:new", Protocol="https", Endpoint="https://hook"
    )


async def test_list_subscriptions(product_client, sns):
    sns.list_subscriptions_by_topic.return_value = {"Subscriptions": [{"SubscriptionArn": "arn:s"}]}
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_list_subscriptions", {"topic_arn": "arn:new"})
    assert result.data["subscriptions"][0]["SubscriptionArn"] == "arn:s"


async def test_unsubscribe_not_destructive_gated(product_client, sns):
    sns.unsubscribe.return_value = {}
    async with product_client(topics_events.product) as client:
        names = {tool.name for tool in await client.list_tools()}
        assert "topics_unsubscribe" in names
        result = await client.call_tool("topics_unsubscribe", {"subscription_arn": "arn:s"})
    assert result.data["unsubscribed"] == "arn:s"


async def test_delete_topic_gating(monkeypatch, product_client, sns):
    from fastmcp.exceptions import ToolError

    async with product_client(topics_events.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "topics_delete_topic" not in names

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    async with product_client(topics_events.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool("topics_delete_topic", {"topic_arn": "arn:new"})
    sns.delete_topic.assert_not_awaited()


async def test_delete_topic_with_override(monkeypatch, product_client, sns):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    sns.delete_topic.return_value = {}
    async with product_client(topics_events.product) as client:
        result = await client.call_tool("topics_delete_topic", {"topic_arn": "arn:new"})
    assert result.data["deleted"] == "arn:new"
    sns.delete_topic.assert_awaited_once()
