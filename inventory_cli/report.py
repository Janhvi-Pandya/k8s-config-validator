"""Turn the inventory into JSON or Markdown text."""
import json


def to_json(inventory):
    return json.dumps(inventory, indent=2)


def to_markdown(inventory):
    total = sum(len(i["findings"]) for i in inventory)
    lines = [
        "# Workload inventory",
        "",
        f"Workloads: {len(inventory)}. Findings: {total}.",
        "",
        "| Kind | Namespace | Name | Replicas | Images | Findings |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for i in inventory:
        findings = "<br>".join(f"{f['container']}: {f['problem']}" for f in i["findings"]) or "none"
        replicas = "-" if i["replicas"] is None else i["replicas"]
        lines.append(
            f"| {i['kind']} | {i['namespace']} | {i['name']} | {replicas} "
            f"| {', '.join(i['images'])} | {findings} |"
        )
    return "\n".join(lines) + "\n"
