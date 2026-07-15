"""Tests for region validation and MnQ endpoint construction."""

from __future__ import annotations

import pytest

from scaleway_mcp.endpoints import sns_endpoint, sqs_endpoint, validate_region


def test_validate_region_accepts_valid():
    assert validate_region("fr-par") == "fr-par"
    assert validate_region("nl-ams") == "nl-ams"


def test_validate_region_rejects_injection():
    for bad in ["evil.com#", "foo.evil.com/", "fr-par/", "..", "fr_par", ""]:
        with pytest.raises(ValueError, match="Invalid region"):
            validate_region(bad)


def test_sqs_endpoint():
    assert sqs_endpoint("fr-par") == "https://sqs.mnq.fr-par.scaleway.com"


def test_sns_endpoint():
    assert sns_endpoint("nl-ams") == "https://sns.mnq.nl-ams.scaleway.com"


def test_endpoint_builders_validate_region():
    with pytest.raises(ValueError, match="Invalid region"):
        sqs_endpoint("evil.com#")
    with pytest.raises(ValueError, match="Invalid region"):
        sns_endpoint("bad/region")
