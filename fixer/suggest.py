"""Make a fixed copy of a workload, either with simple rules or with an LLM.

Whatever produces the fix, guard() checks it before anyone sees it:
same object, only allowed fields changed, and the checks now pass."""
import copy
import os

import yaml

from inventory_cli.checks import check_container, get_containers

# the only container fields a fix is allowed to touch
ALLOWED_FIELDS = ("resources", "livenessProbe", "readinessProbe")

DEFAULT_RESOURCES = {
    "requests": {"cpu": "50m", "memory": "64Mi"},
    "limits": {"cpu": "200m", "memory": "128Mi"},
}


def suggest_with_rules(obj):
    """Fill in safe defaults for whatever is missing. No network, always the same answer."""
    fixed = copy.deepcopy(obj)
    for c in get_containers(fixed):
        res = c.setdefault("resources", {}) or {}
        c["resources"] = res
        for section, values in DEFAULT_RESOURCES.items():
            res.setdefault(section, {})
            for key, val in values.items():
                res[section].setdefault(key, val)
        port = (c.get("ports") or [{}])[0].get("containerPort", 8080)
        c.setdefault("livenessProbe", {"httpGet": {"path": "/healthz", "port": port},
                                       "initialDelaySeconds": 5, "periodSeconds": 10})
        c.setdefault("readinessProbe", {"httpGet": {"path": "/ready", "port": port},
                                        "initialDelaySeconds": 2, "periodSeconds": 5})
    return fixed


PROMPT = """You fix Kubernetes workload manifests.
Problems found: {problems}
Add only what is missing: resources (requests and limits for cpu and memory),
livenessProbe and readinessProbe. Use the container's port. The app serves
/healthz (liveness) and /ready (readiness). Do not change anything else.
Reply with only the full corrected YAML, no explanation.

{manifest}"""


def suggest_with_llm(obj, findings):
    """Ask Claude for a fix. Needs ANTHROPIC_API_KEY. Model can be set with FIXER_MODEL."""
    import anthropic

    problems = "; ".join(f"{f['container']}: {f['problem']}" for f in findings)
    msg = anthropic.Anthropic().messages.create(
        model=os.environ.get("FIXER_MODEL", "claude-sonnet-5-5"),
        max_tokens=2000,
        messages=[{"role": "user", "content": PROMPT.format(
            problems=problems, manifest=yaml.safe_dump(obj, sort_keys=False))}],
    )
    text = msg.content[0].text.strip()
    if text.startswith("```"):                     # strip a ```yaml ... ``` fence if present
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return yaml.safe_load(text)


def _without_allowed(obj):
    """Copy of obj with the allowed container fields removed, for comparing."""
    o = copy.deepcopy(obj)
    for c in get_containers(o):
        for field in ALLOWED_FIELDS:
            c.pop(field, None)
    return o


def guard(original, fixed):
    """Return a list of reasons to reject the fix (empty list = fix is acceptable)."""
    if not isinstance(fixed, dict):
        return ["fix is not a YAML object"]
    reasons = []
    for key in ("kind",):
        if original.get(key) != fixed.get(key):
            reasons.append(f"{key} changed")
    if original.get("metadata", {}).get("name") != fixed.get("metadata", {}).get("name"):
        reasons.append("name changed")
    if _without_allowed(original) != _without_allowed(fixed):
        reasons.append("changed fields outside resources/probes")
    for c in get_containers(fixed):
        for problem in check_container(c):
            reasons.append(f"still {problem} in {c.get('name')}")
    return reasons
