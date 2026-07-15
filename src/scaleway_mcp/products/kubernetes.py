"""Scaleway Kubernetes (Kapsule) managed clusters.

Kapsule is a regional product: tools accept a ``region`` (e.g. ``fr-par``)
rather than a zone, falling back to the configured default when omitted.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from scaleway_async.k8s.v1 import CNI, K8SV1API

from ..client import get_client
from ..errors import scaleway_tool
from ..guardrails import DESTRUCTIVE_TAG, apply_managed_tag, ensure_deletable
from ..models import ProductModule
from ..serialization import serialize_list, to_dict

server: FastMCP = FastMCP("Scaleway Kubernetes")


def _api() -> K8SV1API:
    return K8SV1API(get_client())


@server.tool(tags={"k8s", "read"})
@scaleway_tool
async def list_clusters(
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List Kubernetes (Kapsule) clusters in a region.

    Args:
        region: Region such as ``fr-par``. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    clusters = await _api().list_clusters_all(region=region, name=name)
    return serialize_list(clusters)


@server.tool(tags={"k8s", "read"})
@scaleway_tool
async def get_cluster(cluster_id: str, region: str | None = None) -> dict[str, Any]:
    """Get details of a single Kubernetes cluster by ID.

    Args:
        cluster_id: The cluster ID.
        region: Region. Defaults to the configured region.
    """
    cluster = await _api().get_cluster(cluster_id=cluster_id, region=region)
    return to_dict(cluster)


@server.tool(tags={"k8s", "write"})
@scaleway_tool
async def create_cluster(
    type_: str,
    version: str,
    cni: str = "cilium",
    name: str | None = None,
    description: str = "",
    region: str | None = None,
    tags: list[str] | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Create a Kubernetes (Kapsule) cluster.

    The cluster is tagged ``created_by=scaleway-mcp`` so it can later be
    identified and safely deleted by this server. Pools are added separately
    once the cluster exists.

    Args:
        type_: Cluster type, e.g. ``kapsule`` or ``multicloud``.
        version: Kubernetes version, e.g. ``1.30.2`` (see ``list_cluster_versions``).
        cni: Container Network Interface plugin, e.g. ``cilium`` (default),
            ``calico``, ``flannel``.
        name: Optional cluster name (a random one is generated if omitted).
        description: Optional cluster description.
        region: Region. Defaults to the configured region.
        tags: Optional additional tags.
        project: Optional project ID. Defaults to the configured project.
    """
    cluster = await _api().create_cluster(
        type_=type_,
        version=version,
        cni=CNI(cni),
        name=name,
        description=description,
        region=region,
        project_id=project,
        tags=apply_managed_tag(tags),
    )
    return to_dict(cluster)


@server.tool(tags={"k8s", "read"})
@scaleway_tool
async def list_cluster_versions(region: str | None = None) -> list[dict[str, Any]]:
    """List the Kubernetes versions available for new clusters in a region.

    Args:
        region: Region. Defaults to the configured region.
    """
    response = await _api().list_versions(region=region)
    return serialize_list(response.versions)


@server.tool(tags={"k8s", "read"})
@scaleway_tool
async def list_pools(
    cluster_id: str,
    region: str | None = None,
    name: str | None = None,
) -> list[dict[str, Any]]:
    """List the node pools of a Kubernetes cluster.

    Args:
        cluster_id: The cluster ID.
        region: Region. Defaults to the configured region.
        name: Optional case-insensitive name filter.
    """
    pools = await _api().list_pools_all(cluster_id=cluster_id, region=region, name=name)
    return serialize_list(pools)


@server.tool(tags={"k8s", "read"})
@scaleway_tool
async def get_cluster_kubeconfig(cluster_id: str, region: str | None = None) -> dict[str, Any]:
    """Get the kubeconfig file for a Kubernetes cluster.

    Returns the Scaleway file descriptor whose ``content`` is the base64-encoded
    kubeconfig YAML.

    Sensitive: the kubeconfig contains cluster-admin credentials. Only expose
    the ``k8s`` product to agents you trust with full control of the cluster.

    Args:
        cluster_id: The cluster ID.
        region: Region. Defaults to the configured region.
    """
    # scaleway-async 2.x exposes only the private accessor for this endpoint.
    kubeconfig = await _api()._get_cluster_kube_config(cluster_id=cluster_id, region=region)
    return to_dict(kubeconfig)


@server.tool(tags={"k8s", "write", DESTRUCTIVE_TAG})
@scaleway_tool
async def delete_cluster(
    cluster_id: str,
    region: str | None = None,
    with_additional_resources: bool = False,
) -> dict[str, Any]:
    """Delete a Kubernetes cluster.

    Only available when ``SCW_ENABLE_DELETE=true``. Refuses clusters not created
    by this server (missing the ``created_by=scaleway-mcp`` tag) unless
    ``SCW_ALLOW_DELETE_UNTAGGED=true``.

    Args:
        cluster_id: The cluster ID.
        region: Region. Defaults to the configured region.
        with_additional_resources: Also delete volumes and load balancers
            provisioned by the cluster.
    """
    api = _api()
    current = await api.get_cluster(cluster_id=cluster_id, region=region)
    ensure_deletable(current.tags, cluster_id)
    await api.delete_cluster(
        cluster_id=cluster_id,
        region=region,
        with_additional_resources=with_additional_resources,
    )
    return {"deleted": cluster_id, "region": region}


product = ProductModule(
    key="k8s",
    namespace="kubernetes",
    title="Kubernetes (Kapsule)",
    server=server,
    permission_sets=("KubernetesFullAccess",),
    description=(
        "Scaleway Kubernetes Kapsule: managed clusters, node pools, available "
        "versions, and kubeconfig retrieval."
    ),
)
