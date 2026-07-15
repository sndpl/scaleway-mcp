# Adding scaleway-mcp to your AI agent

All MCP clients use the same shape: a `command` to launch the server, `args`,
and an `env` map with your Scaleway credentials. Below are copy-paste configs
for the common clients.

You need a Scaleway [API
key](https://www.scaleway.com/en/docs/identity-and-access-management/iam/how-to/create-api-keys/):
an access key (`SCW...`) and a secret key (UUID). A default project ID is
recommended. See [configuration.md](./configuration.md) for every option.

## Claude Code

```bash
claude mcp add scaleway \
  -e SCW_ACCESS_KEY=SCWXXXXXXXXXXXXXXXXX \
  -e SCW_SECRET_KEY=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx \
  -e SCW_DEFAULT_PROJECT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx \
  -- uvx scaleway-mcp
```

Add `--scope user` to make it available in every project. Verify with
`claude mcp list`.

## Claude Desktop

Edit `claude_desktop_config.json`:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "scaleway": {
      "command": "uvx",
      "args": ["scaleway-mcp"],
      "env": {
        "SCW_ACCESS_KEY": "SCWXXXXXXXXXXXXXXXXX",
        "SCW_SECRET_KEY": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
        "SCW_DEFAULT_PROJECT_ID": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      }
    }
  }
}
```

Restart Claude Desktop and look for the tools (hammer) icon.

## Cursor / Windsurf / VS Code

These use the same `{command, args, env}` object. In Cursor, add to
`~/.cursor/mcp.json` (or the project `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "scaleway": {
      "command": "uvx",
      "args": ["scaleway-mcp"],
      "env": {
        "SCW_ACCESS_KEY": "SCWXXXXXXXXXXXXXXXXX",
        "SCW_SECRET_KEY": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      }
    }
  }
}
```

## Using an existing scw profile

If you already use the Scaleway CLI, you can omit the credentials from `env` and
let the server read `~/.config/scw/config.yaml`:

```json
{
  "mcpServers": {
    "scaleway": {
      "command": "uvx",
      "args": ["scaleway-mcp"],
      "env": { "SCW_PROFILE": "my-profile" }
    }
  }
}
```

## Recommended starting configuration

- Enable only the products you need: `"SCW_ENABLED_PRODUCTS": "instance,object_storage,rdb"`.
- Leave deletes off (the default). Turn them on deliberately with
  `"SCW_ENABLE_DELETE": "true"` once you trust the workflow.
- Use a least-privilege IAM key. See [security.md](./security.md).

## HTTP transport (remote server)

Run the server once as a shared HTTP service and point clients at the URL:

```bash
SCW_MCP_TRANSPORT=http SCW_MCP_HOST=0.0.0.0 SCW_MCP_PORT=8000 uvx scaleway-mcp
```

```json
{
  "mcpServers": {
    "scaleway": { "url": "http://your-host:8000/mcp", "type": "http" }
  }
}
```

## Troubleshooting

- **No tools appear:** confirm `uvx scaleway-mcp` runs in a terminal and check
  the client's MCP logs. The server logs a warning to stderr if credentials are
  missing.
- **Delete tools missing:** that is intentional. Set `SCW_ENABLE_DELETE=true`.
- **Permission errors from Scaleway:** your IAM key lacks a permission set for
  that product; the server logs the recommended sets on startup.
