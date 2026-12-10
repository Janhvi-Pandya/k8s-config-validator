"""The checks. Pure functions on plain dicts, so they work the same on
objects read from a live cluster and on objects read from YAML files."""

# workload kinds that contain a Pod template (and so can miss limits/probes)
WORKLOAD_KINDS = {"Deployment", "StatefulSet", "DaemonSet"}


def get_containers(obj):
    """Return the container list from a workload's Pod template."""
    return obj.get("spec", {}).get("template", {}).get("spec", {}).get("containers", []) or []


def check_container(container):
    """Return a list of problems (strings) for one container."""
    problems = []
    resources = container.get("resources") or {}
    limits = resources.get("limits") or {}
    requests = resources.get("requests") or {}

    for key in ("cpu", "memory"):
        if key not in requests:
            problems.append(f"missing {key} request")
        if key not in limits:
            problems.append(f"missing {key} limit")

    if not container.get("livenessProbe"):
        problems.append("missing liveness probe")
    if not container.get("readinessProbe"):
        problems.append("missing readiness probe")
    return problems


def inventory_item(obj):
    """Turn one workload into one inventory row, including its findings."""
    meta = obj.get("metadata", {})
    containers = get_containers(obj)
    findings = []
    for c in containers:
        for problem in check_container(c):
            findings.append({"container": c.get("name", "?"), "problem": problem})
    return {
        "kind": obj.get("kind"),
        "namespace": meta.get("namespace", "default"),
        "name": meta.get("name"),
        "replicas": obj.get("spec", {}).get("replicas"),   # None for DaemonSets
        "images": [c.get("image") for c in containers],
        "findings": findings,
    }


def build_inventory(objects):
    """Keep only workloads and check each one."""
    return [inventory_item(o) for o in objects if o.get("kind") in WORKLOAD_KINDS]
