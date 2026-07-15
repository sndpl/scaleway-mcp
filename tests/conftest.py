"""Shared test fixtures.

Every test runs with a clean ``SCW_*`` environment and a dummy Scaleway client
so no test ever builds a real client or touches the network.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import pytest

from scaleway_mcp import client as client_mod
from scaleway_mcp import config


@dataclass
class DummyClient:
    access_key: str | None = "SCWTESTACCESSKEY0"
    secret_key: str | None = "00000000-0000-0000-0000-000000000000"
    default_region: str | None = "fr-par"
    default_zone: str | None = "fr-par-1"
    default_project_id: str | None = "11111111-1111-1111-1111-111111111111"
    default_organization_id: str | None = None


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Isolate each test from ambient SCW_* configuration and cached state."""
    for key in list(os.environ):
        if key.startswith("SCW_"):
            monkeypatch.delenv(key, raising=False)
    config.reset_settings()
    client_mod.reset_client()
    client_mod.set_client(DummyClient())
    yield
    config.reset_settings()
    client_mod.reset_client()


@pytest.fixture
def make_client():
    """Return a factory that builds an in-memory FastMCP client over a fresh server.

    Call after setting env vars and ``config.reset_settings()`` so the server
    reflects the desired configuration.
    """
    from fastmcp.client import Client

    from scaleway_mcp.server import build_server

    def _make():
        return Client(transport=build_server())

    return _make


@pytest.fixture
def product_client():
    """Return a factory that builds a client over a root mounting one product.

    Lets a product be tested in isolation without registering it in the global
    registry. Usage::

        async with product_client(mymodule.product) as client:
            await client.call_tool("<namespace>_<tool>", {...})
    """
    from fastmcp import FastMCP
    from fastmcp.client import Client

    from scaleway_mcp.models import ProductModule
    from scaleway_mcp.server import mount_product

    def _make(product: ProductModule):
        root = FastMCP("test")
        mount_product(root, product, config.get_settings())
        return Client(transport=root)

    return _make
