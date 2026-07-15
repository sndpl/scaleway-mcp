"""Region validation and endpoint construction for S3-style APIs.

The region is interpolated into endpoint hostnames, so it must be validated to
prevent an agent from redirecting requests to an attacker-controlled host (for
example ``region="evil.com#"``). Scaleway regions look like ``fr-par``,
``nl-ams``.
"""

from __future__ import annotations

import re

_REGION_RE = re.compile(r"^[a-z]{2}-[a-z]{2,}$")


def validate_region(region: str) -> str:
    """Return the region unchanged, or raise ValueError if it is malformed."""
    if not _REGION_RE.fullmatch(region):
        raise ValueError(
            f"Invalid region {region!r}; expected a Scaleway region such as 'fr-par'."
        )
    return region


def sqs_endpoint(region: str) -> str:
    """Return the Scaleway Queues (SQS) endpoint for a region."""
    return f"https://sqs.mnq.{validate_region(region)}.scaleway.com"


def sns_endpoint(region: str) -> str:
    """Return the Scaleway Topics & Events (SNS) endpoint for a region."""
    return f"https://sns.mnq.{validate_region(region)}.scaleway.com"
