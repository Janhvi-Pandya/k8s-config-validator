"""Where workloads come from: the live cluster or YAML files."""
import yaml

# namespaces Kubernetes and kind create for themselves; skipped by default
SYSTEM_NAMESPACES = {"kube-system", "kube-public", "kube-node-lease", "local-path-storage"}


def load_from_files(paths):
    """Read every YAML document in the given files (multi-document files are fine)."""
    objects = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for doc in yaml.safe_load_all(f):
                if isinstance(doc, dict):          # skip empty documents
                    objects.append(doc)
    return objects


def load_from_cluster(namespace=None, include_system=False, context=None):
    """Ask the API server for Deployments, StatefulSets and DaemonSets.

    Uses the same kubeconfig and current context as kubectl.
    Only needs read permission: get/list on those three kinds.
    """
    from kubernetes import client, config   # imported here so file mode works without a cluster

    config.load_kube_config(context=context)
    apps = client.AppsV1Api()
    to_dict = client.ApiClient().sanitize_for_serialization   # model object -> plain dict (camelCase keys)

    if namespace:
        calls = {
            "Deployment": lambda: apps.list_namespaced_deployment(namespace),
            "StatefulSet": lambda: apps.list_namespaced_stateful_set(namespace),
            "DaemonSet": lambda: apps.list_namespaced_daemon_set(namespace),
        }
    else:
        calls = {
            "Deployment": apps.list_deployment_for_all_namespaces,
            "StatefulSet": apps.list_stateful_set_for_all_namespaces,
            "DaemonSet": apps.list_daemon_set_for_all_namespaces,
        }

    objects = []
    for kind, call in calls.items():
        for item in call().items:
            obj = to_dict(item)
            obj["kind"] = kind                     # list results don't include kind, so add it
            ns = obj.get("metadata", {}).get("namespace")
            if not namespace and not include_system and ns in SYSTEM_NAMESPACES:
                continue
            objects.append(obj)
    return objects
