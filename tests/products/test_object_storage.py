"""Integration tests for the Object Storage (S3) product."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from botocore.exceptions import ClientError

from scaleway_mcp import config
from scaleway_mcp.products import object_storage


class FakeS3CM:
    """Minimal async context manager yielding a mock S3 client."""

    def __init__(self, s3):
        self._s3 = s3

    async def __aenter__(self):
        return self._s3

    async def __aexit__(self, *args):
        return False


@pytest.fixture
def s3(monkeypatch):
    """Return an AsyncMock S3 client and patch ``_s3_client`` to yield it."""
    client = AsyncMock()
    monkeypatch.setattr(object_storage, "_s3_client", lambda region: FakeS3CM(client))
    return client


async def test_list_buckets(product_client, s3):
    s3.list_buckets.return_value = {"Buckets": [{"Name": "a"}, {"Name": "b"}]}
    async with product_client(object_storage.product) as client:
        result = await client.call_tool("object_storage_list_buckets", {"region": "fr-par"})
    assert [row["Name"] for row in result.data] == ["a", "b"]
    s3.list_buckets.assert_awaited_once()


async def test_list_objects(product_client, s3):
    s3.list_objects_v2.return_value = {
        "Contents": [{"Key": "one.txt"}, {"Key": "two.txt"}],
        "IsTruncated": True,
        "NextContinuationToken": "tok-123",
    }
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_list_objects",
            {"bucket": "my-bucket", "prefix": "docs/", "max_keys": 50},
        )
    assert [row["Key"] for row in result.data["objects"]] == ["one.txt", "two.txt"]
    assert result.data["is_truncated"] is True
    assert result.data["next_continuation_token"] == "tok-123"
    kwargs = s3.list_objects_v2.await_args.kwargs
    assert kwargs["Bucket"] == "my-bucket"
    assert kwargs["Prefix"] == "docs/"
    assert kwargs["MaxKeys"] == 50


async def test_get_object_metadata(product_client, s3):
    s3.head_object.return_value = {"ContentLength": 12, "ContentType": "text/plain"}
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_get_object_metadata",
            {"bucket": "my-bucket", "key": "one.txt"},
        )
    assert result.data["ContentLength"] == 12
    s3.head_object.assert_awaited_once_with(Bucket="my-bucket", Key="one.txt")


async def test_create_bucket_tags_managed(product_client, s3):
    s3.create_bucket.return_value = {}
    s3.put_bucket_tagging.return_value = {}
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_create_bucket",
            {"bucket": "new-bucket", "region": "nl-ams"},
        )
    assert result.data == {"bucket": "new-bucket", "region": "nl-ams"}
    s3.create_bucket.assert_awaited_once_with(Bucket="new-bucket")
    tagging = s3.put_bucket_tagging.await_args.kwargs["Tagging"]
    assert {"Key": "created_by", "Value": "scaleway-mcp"} in tagging["TagSet"]


async def test_put_object(product_client, s3):
    s3.put_object.return_value = {"ETag": '"abc123"'}
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_put_object",
            {"bucket": "my-bucket", "key": "hello.txt", "content": "hi there"},
        )
    assert result.data["ETag"] == '"abc123"'
    kwargs = s3.put_object.await_args.kwargs
    assert kwargs["Bucket"] == "my-bucket"
    assert kwargs["Key"] == "hello.txt"
    assert kwargs["Body"] == b"hi there"


async def test_generate_presigned_url(product_client, s3):
    # boto3 returns the URL synchronously; model that with a MagicMock.
    s3.generate_presigned_url = MagicMock(
        return_value="https://s3.fr-par.scw.cloud/my-bucket/hello.txt?sig=x"
    )
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_generate_presigned_url",
            {"bucket": "my-bucket", "key": "hello.txt", "expires_in": 120},
        )
    assert result.data["url"].startswith("https://s3.fr-par.scw.cloud/")
    assert result.data["expires_in"] == 120
    kwargs = s3.generate_presigned_url.call_args.kwargs
    assert kwargs["Params"] == {"Bucket": "my-bucket", "Key": "hello.txt"}
    assert kwargs["ExpiresIn"] == 120


async def test_delete_object_hidden_without_enable(product_client, s3):
    async with product_client(object_storage.product) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "object_storage_delete_object" not in names
    assert "object_storage_delete_bucket" not in names


async def test_delete_object_managed_bucket(monkeypatch, product_client, s3):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    s3.get_bucket_tagging.return_value = {
        "TagSet": [{"Key": "created_by", "Value": "scaleway-mcp"}]
    }
    s3.delete_object.return_value = {}
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_delete_object",
            {"bucket": "managed-bucket", "key": "gone.txt"},
        )
    assert result.data["deleted"] == "gone.txt"
    s3.delete_object.assert_awaited_once_with(Bucket="managed-bucket", Key="gone.txt")


async def test_delete_object_untagged_bucket_refused(monkeypatch, product_client, s3):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    s3.get_bucket_tagging.return_value = {"TagSet": [{"Key": "env", "Value": "prod"}]}
    async with product_client(object_storage.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool(
                "object_storage_delete_object",
                {"bucket": "foreign-bucket", "key": "gone.txt"},
            )
    s3.delete_object.assert_not_awaited()


async def test_delete_bucket_managed(monkeypatch, product_client, s3):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    s3.get_bucket_tagging.return_value = {
        "TagSet": [{"Key": "created_by", "Value": "scaleway-mcp"}]
    }
    s3.delete_bucket.return_value = {}
    async with product_client(object_storage.product) as client:
        result = await client.call_tool(
            "object_storage_delete_bucket",
            {"bucket": "managed-bucket"},
        )
    assert result.data["deleted"] == "managed-bucket"
    s3.delete_bucket.assert_awaited_once_with(Bucket="managed-bucket")


async def test_delete_bucket_untagged_refused(monkeypatch, product_client, s3):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    s3.get_bucket_tagging.return_value = {"TagSet": [{"Key": "env", "Value": "prod"}]}
    async with product_client(object_storage.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool(
                "object_storage_delete_bucket",
                {"bucket": "foreign-bucket"},
            )
    s3.delete_bucket.assert_not_awaited()


async def test_delete_bucket_no_tagset_refused(monkeypatch, product_client, s3):
    from fastmcp.exceptions import ToolError

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    s3.get_bucket_tagging.side_effect = ClientError(
        {"Error": {"Code": "NoSuchTagSet", "Message": "The TagSet does not exist"}},
        "GetBucketTagging",
    )
    async with product_client(object_storage.product) as client:
        with pytest.raises(ToolError, match="not tagged"):
            await client.call_tool(
                "object_storage_delete_bucket",
                {"bucket": "untagged-bucket"},
            )
    s3.delete_bucket.assert_not_awaited()
