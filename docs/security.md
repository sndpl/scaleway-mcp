# Security

This server drives a live cloud account. Treat it with the same care as an API
key on your workstation.

## Use a least-privilege IAM key

Create a dedicated [IAM application and API
key](https://www.scaleway.com/en/docs/identity-and-access-management/iam/how-to/create-api-keys/)
for the server rather than reusing an admin key. Scope it to only the products
you enable. The server logs the recommended permission-set names for the
enabled products on startup, for example:

```
INFO:scaleway_mcp:For least privilege, scope your IAM key to these permission sets: InstancesFullAccess, ObjectStorageFullAccess
```

If you only need read access, grant the read-only permission sets and leave
`SCW_ENABLE_DELETE` unset.

## Destructive-operation guardrails

Deletes are gated by two layers:

1. **Opt-in.** Delete tools are not registered at all unless
   `SCW_ENABLE_DELETE=true`. An agent cannot call a tool that is not exposed.
2. **Ownership.** Resources created through this server are tagged
   `created_by=scaleway-mcp`. Delete tools refuse any resource missing that tag
   unless `SCW_ALLOW_DELETE_UNTAGGED=true`.

Some products (e.g. Container Registry namespaces and images, DNS zones, IAM
resources, Cockpit tokens) do not support tags. For those, deletes are always
refused unless `SCW_ALLOW_DELETE_UNTAGGED=true`, so enabling that override is a
deliberate, account-wide decision.

Object Storage objects are not individually taggable, so object deletion is
gated at the bucket level: `object_storage_delete_object` refuses objects in
buckets not created by this server unless `SCW_ALLOW_DELETE_UNTAGGED=true`.

## Sensitive read/create tools

A few tools return or mint credentials even though they are not deletes. Enable
their products only for agents you trust:

- `secrets_access_secret_version` returns secret material.
- `kubernetes_get_cluster_kubeconfig` returns cluster-admin credentials.
- `iam_create_api_key` mints long-lived API keys that persist beyond the session
  and are unaffected by `SCW_ENABLE_DELETE`.

If you do not need these, disable the `secret`, `k8s`, or `iam` products with
`SCW_DISABLED_PRODUCTS` or scope your `SCW_ENABLED_PRODUCTS` allow-list.

## Messaging & Queuing credentials

The Queues/Topics data-plane tools use dedicated MnQ credentials
(`SCW_SQS_*`, `SCW_SNS_*`), separate from your account API key. A single MnQ
credential set grants its permissions across all queues/topics in its project
and region — the project is the only isolation boundary. The secret is returned
only once, at creation. Scope each credential set with the least permissions the
agent needs (`can_publish` / `can_receive` / `can_manage` on
`*_create_credentials`), and prefer a dedicated project.

## Network transport

The HTTP/SSE transport has no built-in authentication. Keep it bound to
localhost (the default `127.0.0.1`) or place it behind an authenticating proxy.
Binding to a non-loopback host exposes full control of your account; the server
logs a warning if you do.

## Logging

The server logs at INFO and never logs credential values. Do not raise the
`scaleway` SDK logger to DEBUG in production: the SDK logs full request and
response bodies at DEBUG, which can include values such as database passwords
and secret payloads.

## Credential handling

- Credentials are read from the environment or `~/.config/scw/config.yaml`;
  they are never written to disk by this server.
- Secret values are redacted from error messages before they surface as tool
  errors.
- The `secrets_access_secret_version` tool returns secret material by design;
  only enable the `secret` product for agents you trust with that data.
- Never commit a real `.env`. Use `.env.example` as a template.

## Reporting a vulnerability

Please open a private security advisory on the GitHub repository rather than a
public issue.
