"""Per-product tool modules.

Each module in this package builds a FastMCP sub-server, registers that
product's tools, and exposes a module-level ``product`` :class:`ProductModule`
descriptor. The registry collects those descriptors; the server mounts them.
"""
