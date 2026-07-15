# Contributing

Thanks for helping extend `scaleway-mcp`. The server is organised so that
adding a new Scaleway product is a small, mechanical task: one product module
and one test file, following an established pattern.

## Project layout

```
src/scaleway_mcp/
├── server.py         # composes the root server, mounts enabled products
├── registry.py       # the list of product modules
├── config.py         # env-driven settings
├── client.py         # shared Scaleway SDK client factory
├── serialization.py  # to_dict / serialize_list (SDK objects -> JSON)
├── errors.py         # scaleway_tool decorator (error wrapping + redaction)
├── guardrails.py     # managed-tag + delete gating
├── models.py         # ProductModule descriptor
└── products/         # one module per Scaleway product
```

The canonical example is [`products/instances.py`](src/scaleway_mcp/products/instances.py)
with tests in [`tests/products/test_instances.py`](tests/products/test_instances.py).
Read those first.

## Development setup

```bash
uv sync --extra dev
uv run pytest          # run the suite
uv run ruff check .    # lint
uv run mypy            # type-check
```

## Adding a product — the recipe

1. **Find the SDK API.** Products live at
   `scaleway_async.<product>.<version>`. Version submodules differ per product
   (`v1`, `v1beta1`, `v1alpha1`, `v2`, ...). Introspect the real API before
   writing anything:

   ```python
   import inspect
   from scaleway_async.rdb.v1 import RdbV1API
   print([n for n in dir(RdbV1API) if not n.startswith("_")])
   print(inspect.signature(RdbV1API.list_instances))
   ```

   Note whether the API is **zonal** (`zone=`) or **regional** (`region=`),
   which `list_*_all` helpers exist (they return plain lists), and whether
   `get`/`create` return the resource directly or wrapped in a response object
   (e.g. `GetServerResponse.server`).

2. **Create `src/scaleway_mcp/products/<name>.py`.** Mirror `instances.py`:

   ```python
   from __future__ import annotations

   from typing import Any

   from fastmcp import FastMCP
   from scaleway_async.<product>.<version> import <Product>API

   from ..client import get_client
   from ..errors import scaleway_tool
   from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
   from ..models import ProductModule
   from ..serialization import serialize_list, to_dict

   server: FastMCP = FastMCP("Scaleway <Product>")

   def _api() -> <Product>API:
       return <Product>API(get_client())

   @server.tool(tags={"<key>", "read"})
   @scaleway_tool
   async def list_things(region: str | None = None) -> list[dict[str, Any]]:
       """List things. Args: region: ..."""
       return serialize_list(await _api().list_things_all(region=region))

   # ... get_thing, create_thing (inject apply_managed_tag if create takes tags) ...

   @server.tool(tags={"<key>", "write", DESTRUCTIVE_TAG})
   @scaleway_tool
   async def delete_thing(thing_id: str, region: str | None = None) -> dict[str, Any]:
       """Delete a thing. Requires SCW_ENABLE_DELETE=true."""
       api = _api()
       thing = await api.get_thing(thing_id=thing_id, region=region)
       ensure_deletable(getattr(thing, "tags", None), thing_id)
       await api.delete_thing(thing_id=thing_id, region=region)
       return {"deleted": thing_id}

   product = ProductModule(
       key="<key>", namespace="<namespace>", title="<Title>",
       server=server, permission_sets=("<Product>FullAccess",),
       description="...",
   )
   ```

   Rules that keep the codebase consistent:
   - The `@server.tool(...)` decorator goes **above** `@scaleway_tool`.
   - Return JSON-safe data via `to_dict` / `serialize_list` — never Markdown strings.
   - Call SDK methods with keyword arguments (they are keyword-only).
   - Tag delete tools with `DESTRUCTIVE_TAG` and gate them with `ensure_deletable`.
     If the resource has no tags, pass `None` (deletes then require the untagged override).
   - If `create` accepts `tags`, inject the managed tag with `apply_managed_tag`.
     If it does not, say so in the docstring — do not fake a tag.

3. **Register it.** Add the import and the module to `_MODULES` in
   [`registry.py`](src/scaleway_mcp/registry.py). That is the only wiring needed.

4. **Create `tests/products/test_<name>.py`.** Mirror `test_instances.py`: define
   small fake dataclasses, patch `_api` with an `AsyncMock`, and drive the tools
   through the `product_client` fixture. Cover list/get/create (assert the
   managed tag is passed) and the delete gate (hidden when disabled; refuses
   untagged resources when enabled).

5. **Verify.**

   ```bash
   uv run pytest -q
   uv run ruff check .
   uv run mypy
   ```

6. **Regenerate the tool catalog.**

   ```bash
   uv run python scripts/gen_tool_docs.py
   ```

## Conventions

- No emojis in code, comments, or docs.
- Prefer many small, focused modules.
- Every tool needs a docstring with an `Args:` section — it becomes the tool's
  schema description for the agent.
