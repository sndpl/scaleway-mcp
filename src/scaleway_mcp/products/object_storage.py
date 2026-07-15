"""Scaleway Object Storage (S3-compatible).

Object Storage is not part of the Scaleway SDK; it speaks the S3 API. This
module wraps :mod:`aioboto3` against the regional endpoint
``https://s3.{region}.scw.cloud`` using the same access-key/secret-key pair the
rest of the server uses.
"""

from __future__ import annotations

import inspect
from typing import Any

import aioboto3
from botocore.exceptions import ClientError
from fastmcp import FastMCP

from ..client import default_region, get_scw_credentials
from ..endpoints import validate_region
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, MANAGED_TAG, ensure_deletable
from ..models import ProductModule
from ..serialization import to_dict

server: FastMCP = FastMCP("Scaleway Object Storage")

# Split the managed marker into the Key/Value pair the S3 tagging API expects.
_MANAGED_KEY, _, _MANAGED_VALUE = MANAGED_TAG.partition("=")


def _s3_client(region: str):
    """Return the aioboto3 S3 client async context manager for a region.

    Kept as a module-level function so tests can monkeypatch it.
    """
    region = validate_region(region)
    access_key, secret_key = get_scw_credentials()
    session = aioboto3.Session()
    return session.client(
        "s3",
        endpoint_url=f"https://s3.{region}.scw.cloud",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )


async def _bucket_tag_strings(s3: Any, bucket: str) -> list[str]:
    """Return a bucket's tags as ``key=value`` strings (empty if untagged)."""
    try:
        tagging = await s3.get_bucket_tagging(Bucket=bucket)
        tag_set = tagging.get("TagSet", [])
    except ClientError as exc:
        # A bucket with no tags at all raises NoSuchTagSet; treat as untagged.
        if exc.response.get("Error", {}).get("Code") == "NoSuchTagSet":
            tag_set = []
        else:
            raise
    return [f"{tag['Key']}={tag['Value']}" for tag in tag_set]


@server.tool(tags={"object_storage", "read"})
@scaleway_tool
async def list_buckets(region: str | None = None) -> list[dict[str, Any]]:
    """List Object Storage buckets in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        response = await s3.list_buckets()
    return to_dict(response.get("Buckets", []))


@server.tool(tags={"object_storage", "read"})
@scaleway_tool
async def list_objects(
    bucket: str,
    prefix: str | None = None,
    max_keys: int = 1000,
    continuation_token: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    """List objects in a bucket (one page).

    S3 returns at most 1000 objects per page. When the result is truncated,
    ``is_truncated`` is true and ``next_continuation_token`` can be passed back
    in to fetch the next page.

    Args:
        bucket: Bucket name.
        prefix: Optional key prefix to filter by.
        max_keys: Maximum number of objects to return in this page (default 1000).
        continuation_token: Token from a previous call to fetch the next page.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    params: dict[str, Any] = {"Bucket": bucket, "MaxKeys": max_keys}
    if prefix is not None:
        params["Prefix"] = prefix
    if continuation_token is not None:
        params["ContinuationToken"] = continuation_token
    async with _s3_client(region) as s3:
        response = await s3.list_objects_v2(**params)
    return {
        "objects": to_dict(response.get("Contents", [])),
        "is_truncated": bool(response.get("IsTruncated", False)),
        "next_continuation_token": response.get("NextContinuationToken"),
    }


@server.tool(tags={"object_storage", "read"})
@scaleway_tool
async def get_object_metadata(bucket: str, key: str, region: str | None = None) -> dict[str, Any]:
    """Get metadata for a single object (HEAD request).

    Args:
        bucket: Bucket name.
        key: Object key.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        response = await s3.head_object(Bucket=bucket, Key=key)
    return to_dict(response)


@server.tool(tags={"object_storage", "write"})
@scaleway_tool
async def create_bucket(bucket: str, region: str | None = None) -> dict[str, Any]:
    """Create a bucket and tag it ``created_by=scaleway-mcp``.

    The managed tag lets this server safely delete the bucket later.

    Args:
        bucket: Bucket name.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        await s3.create_bucket(Bucket=bucket)
        await s3.put_bucket_tagging(
            Bucket=bucket,
            Tagging={"TagSet": [{"Key": _MANAGED_KEY, "Value": _MANAGED_VALUE}]},
        )
    return {"bucket": bucket, "region": region}


@server.tool(tags={"object_storage", "write"})
@scaleway_tool
async def put_object(
    bucket: str, key: str, content: str, region: str | None = None
) -> dict[str, Any]:
    """Upload a text object to a bucket.

    Args:
        bucket: Bucket name.
        key: Object key.
        content: Object body as text (encoded as UTF-8).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        response = await s3.put_object(Bucket=bucket, Key=key, Body=content.encode())
    return to_dict(response)


@server.tool(tags={"object_storage", "read"})
@scaleway_tool
async def generate_presigned_url(
    bucket: str, key: str, expires_in: int = 3600, region: str | None = None
) -> dict[str, Any]:
    """Generate a temporary presigned GET URL for an object.

    Args:
        bucket: Bucket name.
        key: Object key.
        expires_in: URL lifetime in seconds (default 3600).
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        # aioboto3 exposes generate_presigned_url as a coroutine; plain boto3
        # returns the URL directly. Await only when we actually got an awaitable.
        result = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )
        if inspect.isawaitable(result):
            result = await result
    return {"url": result, "bucket": bucket, "key": key, "expires_in": expires_in}


@server.tool(tags={"object_storage", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_object(bucket: str, key: str, region: str | None = None) -> dict[str, Any]:
    """Delete an object from a bucket.

    Only available when ``SCW_ENABLE_DELETE=true``. Objects are not individually
    taggable, so ownership is enforced at the bucket level: the object's bucket
    must be tagged ``created_by=scaleway-mcp`` (created by this server) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        bucket: Bucket name.
        key: Object key.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        tags = await _bucket_tag_strings(s3, bucket)
        ensure_deletable(tags or None, f"{bucket}/{key}")
        await s3.delete_object(Bucket=bucket, Key=key)
    return {"deleted": key, "bucket": bucket, "region": region}


@server.tool(tags={"object_storage", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_bucket(bucket: str, region: str | None = None) -> dict[str, Any]:
    """Delete a bucket.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses buckets not tagged
    ``created_by=scaleway-mcp`` (not created by this server) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        bucket: Bucket name.
        region: Region such as ``fr-par``. Defaults to the configured region.
    """
    region = region or default_region()
    async with _s3_client(region) as s3:
        tags = await _bucket_tag_strings(s3, bucket)
        ensure_deletable(tags or None, bucket)
        await s3.delete_bucket(Bucket=bucket)
    return {"deleted": bucket, "region": region}


product = ProductModule(
    key="object_storage",
    namespace="object_storage",
    title="Object Storage (S3)",
    server=server,
    permission_sets=("ObjectStorageFullAccess",),
    description="S3-compatible Object Storage: buckets and objects.",
)
