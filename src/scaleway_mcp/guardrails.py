"""Safety guardrails for destructive operations.

Resources created through this server are tagged with :data:`MANAGED_TAG`.
Delete tools are only mounted when ``SCW_ENABLE_DELETE`` is set, and even then
they refuse to remove resources that were not created by this server, unless
``SCW_ALLOW_DELETE_UNTAGGED`` is also set.
"""

from __future__ import annotations

from collections.abc import Sequence

from fastmcp.exceptions import ToolError

from .config import get_settings

MANAGED_TAG = "created_by=scaleway-mcp"

# FastMCP tag applied to every delete tool so the server can hide them wholesale
# when destructive operations are disabled.
DESTRUCTIVE_TAG = "destructive"


def apply_managed_tag(tags: Sequence[str] | None) -> list[str]:
    """Return the tag list with the managed marker appended (deduplicated)."""
    result = list(tags or [])
    if MANAGED_TAG not in result:
        result.append(MANAGED_TAG)
    return result


def is_managed(tags: Sequence[str] | None) -> bool:
    """Return True if the resource carries the managed marker tag."""
    return MANAGED_TAG in (tags or [])


def require_delete_enabled() -> None:
    """Raise if destructive operations are not enabled."""
    if not get_settings().enable_delete:
        raise ToolError(
            "Destructive operations are disabled. Set SCW_ENABLE_DELETE=true to allow them."
        )


def ensure_deletable(tags: Sequence[str] | None, resource_id: str) -> None:
    """Verify a resource may be deleted, honouring the managed-tag guardrail."""
    require_delete_enabled()
    settings = get_settings()
    if not settings.allow_delete_untagged and not is_managed(tags):
        raise ToolError(
            f"Refusing to delete '{resource_id}': it is not tagged '{MANAGED_TAG}' "
            "(not created by this server). Set SCW_ALLOW_DELETE_UNTAGGED=true to override."
        )
