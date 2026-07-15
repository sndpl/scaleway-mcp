"""Descriptor tying a product module to its FastMCP sub-server."""

from __future__ import annotations

from dataclasses import dataclass, field

from fastmcp import FastMCP


@dataclass(frozen=True)
class ProductModule:
    """Metadata for one Scaleway product exposed by the server.

    Attributes:
        key: Stable identifier used for enable/disable filtering (e.g. ``instance``).
        namespace: Tool-name prefix under which the sub-server is mounted
            (e.g. ``instances`` -> ``instances_list_servers``).
        title: Human-readable product name.
        server: The FastMCP sub-server holding this product's tools.
        permission_sets: IAM permission-set names recommended for this product,
            used by the least-privilege startup check.
        description: One-line description for docs.
    """

    key: str
    namespace: str
    title: str
    server: FastMCP
    permission_sets: tuple[str, ...] = field(default_factory=tuple)
    description: str = ""
