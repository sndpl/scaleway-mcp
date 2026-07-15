"""FastMCP server assembly and entry point.

``build_server`` composes the root server from the product registry, applying
product filtering and the destructive-operation guardrail. ``main`` is the
console-script entry point.
"""

from __future__ import annotations

import logging

from fastmcp import FastMCP

from .config import Settings, get_settings
from .guardrails import DESTRUCTIVE_TAG
from .models import ProductModule
from .registry import all_products

logger = logging.getLogger("scaleway_mcp")

INSTRUCTIONS = """\
This server exposes the Scaleway cloud platform as MCP tools, grouped by
product. Tool names are namespaced per product (for example
`instances_list_servers`, `object_storage_list_buckets`).

Call `scaleway_list_products` to discover which products are enabled. Most
tools accept an optional `zone` (e.g. `fr-par-1`) or `region` (e.g. `fr-par`)
argument and fall back to the server's configured default when omitted.

Destructive operations (deletes) are only available when the operator has
enabled them, and only apply to resources this server created.
"""


def mount_product(mcp: FastMCP, product: ProductModule, settings: Settings) -> None:
    """Mount a product sub-server under its namespace, applying the delete gate.

    Re-applying ``enable`` first makes this idempotent across repeated calls,
    since product sub-servers are module-level singletons.
    """
    product.server.enable(tags={DESTRUCTIVE_TAG})
    if not settings.enable_delete:
        product.server.disable(tags={DESTRUCTIVE_TAG})
    mcp.mount(product.server, namespace=product.namespace)


def build_server(settings: Settings | None = None) -> FastMCP:
    """Compose the root FastMCP server from the enabled product modules."""
    settings = settings or get_settings()
    mcp: FastMCP = FastMCP(name="Scaleway", instructions=INSTRUCTIONS)

    products = all_products()

    @mcp.tool(name="scaleway_list_products", tags={"meta"})
    async def scaleway_list_products() -> list[dict[str, object]]:
        """List the Scaleway products this server exposes and whether each is enabled."""
        return [
            {
                "key": product.key,
                "namespace": product.namespace,
                "title": product.title,
                "enabled": settings.is_product_enabled(product.key),
                "description": product.description,
            }
            for product in products
        ]

    for product in products:
        if settings.is_product_enabled(product.key):
            mount_product(mcp, product, settings)

    return mcp


def _run_startup_checks(settings: Settings) -> None:
    """Best-effort, non-fatal startup diagnostics logged to stderr."""
    try:
        from .client import get_scw_credentials

        access_key, secret_key = get_scw_credentials()
    except Exception as exc:  # noqa: BLE001 - startup diagnostics must never crash
        logger.warning("Could not initialise the Scaleway client: %s", exc)
        return

    if not (access_key and secret_key):
        logger.warning(
            "Scaleway credentials not found. Set SCW_ACCESS_KEY and SCW_SECRET_KEY, "
            "or configure a profile in ~/.config/scw/config.yaml."
        )

    permission_sets = sorted(
        {
            perm
            for product in all_products()
            if settings.is_product_enabled(product.key)
            for perm in product.permission_sets
        }
    )
    if permission_sets:
        logger.info(
            "For least privilege, scope your IAM key to these permission sets: %s",
            ", ".join(permission_sets),
        )

    if settings.enable_delete:
        logger.warning(
            "Destructive operations are ENABLED (SCW_ENABLE_DELETE=true). "
            "Delete tools are exposed for MCP-created resources."
        )


def main() -> None:
    """Console-script entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
    settings = get_settings()
    mcp = build_server(settings)

    if settings.check_permissions:
        _run_startup_checks(settings)

    if settings.transport in ("http", "sse"):
        if settings.host not in ("127.0.0.1", "localhost", "::1"):
            logger.warning(
                "Serving %s on non-loopback host %s with no authentication. This exposes "
                "full control of your Scaleway account. Bind to localhost or place it behind "
                "an authenticating proxy.",
                settings.transport,
                settings.host,
            )
        if settings.transport == "http":
            mcp.run(transport="http", host=settings.host, port=settings.port)
        else:
            mcp.run(transport="sse", host=settings.host, port=settings.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
