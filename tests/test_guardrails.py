"""Tests for the destructive-operation guardrails."""

from __future__ import annotations

import pytest
from fastmcp.exceptions import ToolError

from scaleway_mcp import config
from scaleway_mcp.guardrails import (
    MANAGED_TAG,
    apply_managed_tag,
    ensure_deletable,
    is_managed,
    require_delete_enabled,
)


def test_apply_managed_tag_appends_once():
    assert apply_managed_tag(None) == [MANAGED_TAG]
    assert apply_managed_tag(["a"]) == ["a", MANAGED_TAG]
    assert apply_managed_tag([MANAGED_TAG]) == [MANAGED_TAG]


def test_is_managed():
    assert is_managed([MANAGED_TAG]) is True
    assert is_managed(["other"]) is False
    assert is_managed(None) is False


def test_require_delete_enabled(monkeypatch):
    config.reset_settings()
    with pytest.raises(ToolError, match="disabled"):
        require_delete_enabled()

    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    require_delete_enabled()  # no raise


def test_ensure_deletable_blocks_untagged(monkeypatch):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    with pytest.raises(ToolError, match="not tagged"):
        ensure_deletable(["something-else"], "res-1")


def test_ensure_deletable_allows_managed(monkeypatch):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    ensure_deletable([MANAGED_TAG], "res-1")  # no raise


def test_ensure_deletable_untagged_override(monkeypatch):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "true")
    config.reset_settings()
    ensure_deletable(None, "res-1")  # no raise


def test_ensure_deletable_requires_enable_first(monkeypatch):
    # Even a managed resource cannot be deleted when deletes are disabled.
    config.reset_settings()
    with pytest.raises(ToolError, match="disabled"):
        ensure_deletable([MANAGED_TAG], "res-1")
