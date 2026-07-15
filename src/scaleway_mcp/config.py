"""Runtime configuration derived from environment variables.

All settings are read once and cached. Tests can call :func:`reset_settings`
to force a reload after mutating the environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

_TRUE_VALUES = {"1", "true", "yes", "on"}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUE_VALUES


def _env_set(name: str) -> frozenset[str] | None:
    """Parse a comma-separated env var into a lowercased set, or None if unset."""
    raw = os.environ.get(name)
    if not raw:
        return None
    return frozenset(item.strip().lower() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    """Immutable snapshot of the server configuration."""

    enabled_products: frozenset[str] | None
    disabled_products: frozenset[str]
    enable_delete: bool
    allow_delete_untagged: bool
    transport: str
    host: str
    port: int
    profile: str | None
    check_permissions: bool

    def is_product_enabled(self, key: str) -> bool:
        """Return True if the given product key should be mounted.

        An explicit allow-list (``SCW_ENABLED_PRODUCTS``) takes precedence;
        otherwise everything not in the deny-list is enabled.
        """
        key = key.lower()
        if self.enabled_products is not None:
            return key in self.enabled_products
        return key not in self.disabled_products


def load_settings() -> Settings:
    """Build a :class:`Settings` from the current environment."""
    return Settings(
        enabled_products=_env_set("SCW_ENABLED_PRODUCTS"),
        disabled_products=_env_set("SCW_DISABLED_PRODUCTS") or frozenset(),
        enable_delete=_env_bool("SCW_ENABLE_DELETE"),
        allow_delete_untagged=_env_bool("SCW_ALLOW_DELETE_UNTAGGED"),
        transport=os.environ.get("SCW_MCP_TRANSPORT", "stdio").strip().lower(),
        host=os.environ.get("SCW_MCP_HOST", "127.0.0.1"),
        port=int(os.environ.get("SCW_MCP_PORT", "8000")),
        profile=os.environ.get("SCW_PROFILE"),
        check_permissions=not _env_bool("SCW_MCP_SKIP_PERMISSION_CHECK"),
    )


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return the cached settings, loading them on first use."""
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings


def reset_settings() -> None:
    """Clear the cached settings (used by tests)."""
    global _settings
    _settings = None
