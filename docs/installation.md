# Installation

`scaleway-mcp` is a Python package that runs as an MCP server over stdio (for
local clients) or HTTP (for a network service). The recommended runner is
[`uv`](https://docs.astral.sh/uv/), which needs no pre-existing virtualenv.

## With uvx (recommended)

Once published to PyPI:

```bash
uvx scaleway-mcp
```

`uvx` downloads the package into an isolated environment and runs the
`scaleway-mcp` command. MCP clients use this as the `command`.

Pin a version:

```bash
uvx scaleway-mcp@0.1.0
```

## From a local checkout

```bash
git clone https://github.com/sndpl/scaleway-mcp
cd scaleway-mcp
uv sync
uvx --from . scaleway-mcp
```

## From git

```bash
uvx --from git+https://github.com/sndpl/scaleway-mcp scaleway-mcp
```

## With pip

```bash
pip install scaleway-mcp
scaleway-mcp
```

## Requirements

- Python 3.10 or newer.
- A Scaleway API key (access key + secret key). See
  [configuration.md](./configuration.md).

## Transports

- **stdio** (default): the client spawns the process per session. Used by Claude
  Desktop, Claude Code, Cursor, etc.
- **HTTP**: run as a shared network service.

  ```bash
  SCW_MCP_TRANSPORT=http SCW_MCP_PORT=8000 uvx scaleway-mcp
  # served at http://127.0.0.1:8000/mcp
  ```

## Verifying it runs

```bash
SCW_ACCESS_KEY=... SCW_SECRET_KEY=... uvx scaleway-mcp
```

The server logs startup diagnostics (credential presence, recommended IAM
permission sets) to stderr, then waits for an MCP client on stdin. Use your MCP
client, or the [MCP Inspector](https://github.com/modelcontextprotocol/inspector),
to list tools and confirm it loaded.
