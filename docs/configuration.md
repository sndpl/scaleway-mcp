# Configuration

All configuration is via environment variables. The server also reads the
standard Scaleway CLI config file (`~/.config/scw/config.yaml`) when present,
with environment variables taking precedence.

## Credentials

The server authenticates exactly like the `scw` CLI and the official SDK.

| Variable | Description |
| --- | --- |
| `SCW_ACCESS_KEY` | API access key (starts with `SCW`). |
| `SCW_SECRET_KEY` | API secret key (UUID). |
| `SCW_DEFAULT_PROJECT_ID` | Default project for project-scoped operations. |
| `SCW_DEFAULT_ORGANIZATION_ID` | Default organization for org-scoped operations (IAM, billing). |
| `SCW_DEFAULT_REGION` | Default region (e.g. `fr-par`, `nl-ams`, `pl-waw`). |
| `SCW_DEFAULT_ZONE` | Default zone (e.g. `fr-par-1`). |
| `SCW_PROFILE` | Named profile to load from `~/.config/scw/config.yaml`. |

If a config file exists it is loaded first and the `SCW_*` variables override
it. In a container with no config file, the `SCW_*` variables are used
directly.

Most tools accept an optional `region` or `zone` argument and fall back to the
configured default when it is omitted.

## Product filtering

By default every product is enabled. Narrow the exposed tool set with either
list (comma-separated product **keys**, case-insensitive):

| Variable | Behaviour |
| --- | --- |
| `SCW_ENABLED_PRODUCTS` | Allow-list. Only these products are mounted. |
| `SCW_DISABLED_PRODUCTS` | Deny-list. Everything except these is mounted. |

`SCW_ENABLED_PRODUCTS` wins if both are set. Call the `scaleway_list_products`
tool to see every product key and whether it is enabled.

Product keys: `instance`, `baremetal`, `k8s`, `container`, `function`,
`registry`, `object_storage`, `block`, `rdb`, `redis`, `vpc`, `lb`, `vpcgw`,
`domain`, `flexibleip`, `iam`, `secret`, `cockpit`, `billing`, `queues`,
`topics`.

## Messaging & Queuing data-plane credentials

The management tools for Queues (`queues_*`) and Topics & Events (`topics_*`)
use your normal API key. The message operations, however (send/receive,
publish/subscribe), talk to the SQS/SNS-compatible endpoints, which require
**dedicated MnQ credentials** that are *not* your Scaleway API key.

Create them once with `queues_create_credentials` / `topics_create_credentials`
(the secret is returned only that once), then set:

| Variable | Used by |
| --- | --- |
| `SCW_SQS_ACCESS_KEY` / `SCW_SQS_SECRET_KEY` | Queues data-plane tools |
| `SCW_SNS_ACCESS_KEY` / `SCW_SNS_SECRET_KEY` | Topics & Events data-plane tools |

Without them, the management tools still work but the data-plane tools return a
clear error. Messaging & Queuing is available in `fr-par` and `nl-ams`.

## Destructive operations

Delete tools are **not exposed** unless you opt in.

| Variable | Default | Effect |
| --- | --- | --- |
| `SCW_ENABLE_DELETE` | `false` | When `true`, delete tools are registered. |
| `SCW_ALLOW_DELETE_UNTAGGED` | `false` | When `true`, deletes are allowed even for resources not created by this server. |

Resources created through this server are tagged `created_by=scaleway-mcp`.
With `SCW_ENABLE_DELETE=true` but `SCW_ALLOW_DELETE_UNTAGGED=false` (the
recommended combination), the server will only delete resources carrying that
tag. See [security.md](./security.md).

## Transport

| Variable | Default | Notes |
| --- | --- | --- |
| `SCW_MCP_TRANSPORT` | `stdio` | `stdio` for local clients, `http` for a network service. |
| `SCW_MCP_HOST` | `127.0.0.1` | Bind host for `http`. |
| `SCW_MCP_PORT` | `8000` | Bind port for `http` (served at `/mcp`). |

## Diagnostics

| Variable | Default | Effect |
| --- | --- | --- |
| `SCW_MCP_SKIP_PERMISSION_CHECK` | `false` | Skip the startup credential/permission diagnostics logged to stderr. |

Truthy values for all booleans: `1`, `true`, `yes`, `on` (case-insensitive).
