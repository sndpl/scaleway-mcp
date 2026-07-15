"""Tests for environment-driven configuration."""

from __future__ import annotations

from scaleway_mcp import config


def test_defaults(monkeypatch):
    settings = config.load_settings()
    assert settings.enabled_products is None
    assert settings.disabled_products == frozenset()
    assert settings.enable_delete is False
    assert settings.allow_delete_untagged is False
    assert settings.transport == "stdio"
    assert settings.check_permissions is True


def test_enabled_products_allowlist(monkeypatch):
    monkeypatch.setenv("SCW_ENABLED_PRODUCTS", "Instance, RDB")
    settings = config.load_settings()
    assert settings.enabled_products == frozenset({"instance", "rdb"})
    assert settings.is_product_enabled("instance") is True
    assert settings.is_product_enabled("vpc") is False


def test_disabled_products_denylist(monkeypatch):
    monkeypatch.setenv("SCW_DISABLED_PRODUCTS", "vpc")
    settings = config.load_settings()
    assert settings.is_product_enabled("vpc") is False
    assert settings.is_product_enabled("instance") is True


def test_allowlist_takes_precedence(monkeypatch):
    monkeypatch.setenv("SCW_ENABLED_PRODUCTS", "instance")
    monkeypatch.setenv("SCW_DISABLED_PRODUCTS", "instance")
    settings = config.load_settings()
    assert settings.is_product_enabled("instance") is True


def test_bool_and_transport(monkeypatch):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "TRUE")
    monkeypatch.setenv("SCW_ALLOW_DELETE_UNTAGGED", "yes")
    monkeypatch.setenv("SCW_MCP_TRANSPORT", "HTTP")
    monkeypatch.setenv("SCW_MCP_PORT", "9000")
    monkeypatch.setenv("SCW_MCP_SKIP_PERMISSION_CHECK", "1")
    settings = config.load_settings()
    assert settings.enable_delete is True
    assert settings.allow_delete_untagged is True
    assert settings.transport == "http"
    assert settings.port == 9000
    assert settings.check_permissions is False


def test_settings_cache(monkeypatch):
    monkeypatch.setenv("SCW_ENABLE_DELETE", "true")
    config.reset_settings()
    first = config.get_settings()
    monkeypatch.setenv("SCW_ENABLE_DELETE", "false")
    # cached until reset
    assert config.get_settings() is first
    config.reset_settings()
    assert config.get_settings().enable_delete is False
