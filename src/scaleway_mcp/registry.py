"""Central registry of product modules.

To add a product, implement ``src/scaleway_mcp/products/<name>.py`` exposing a
module-level ``product`` descriptor, then import it here and add it to
``_MODULES``. That is the only wiring needed (see CONTRIBUTING.md).
"""

from __future__ import annotations

from .models import ProductModule
from .products import (
    baremetal,
    billing,
    block_storage,
    cockpit,
    containers,
    databases,
    domains,
    flexible_ip,
    functions,
    iam,
    instances,
    kubernetes,
    load_balancers,
    object_storage,
    public_gateway,
    queues,
    redis_,
    registry_,
    secrets,
    topics_events,
    vpc,
)

# Import order determines the order products appear in `scaleway_list_products`.
_MODULES = [
    # Compute & Containers
    instances,
    baremetal,
    kubernetes,
    containers,
    functions,
    registry_,
    # Storage & Databases
    object_storage,
    block_storage,
    databases,
    redis_,
    # Networking
    vpc,
    load_balancers,
    public_gateway,
    domains,
    flexible_ip,
    # Platform & Ops
    iam,
    secrets,
    cockpit,
    billing,
    # Messaging & Queuing
    queues,
    topics_events,
]


def all_products() -> list[ProductModule]:
    """Return the descriptors for every known product module."""
    return [module.product for module in _MODULES]
