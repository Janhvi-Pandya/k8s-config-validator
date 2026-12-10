"""Command line entry point.

Examples:
  python -m inventory_cli                         # scan the current cluster, print Markdown
  python -m inventory_cli -n dev --format json    # one namespace, JSON
  python -m inventory_cli -f K8s/raw/deployment.yaml --fail-on-findings   # scan files (CI)
  python -m inventory_cli --out reports/inventory  # writes reports/inventory.json and .md
"""
import argparse
import os
import sys

from inventory_cli.checks import build_inventory
from inventory_cli.report import to_json, to_markdown
from inventory_cli.sources import load_from_cluster, load_from_files


def parse_args(argv):
    p = argparse.ArgumentParser(prog="inventory_cli", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-f", "--file", action="append", help="scan YAML file(s) instead of the cluster")
    p.add_argument("-n", "--namespace", help="only this namespace (default: all)")
    p.add_argument("--context", help="kubeconfig context to use (default: current)")
    p.add_argument("--include-system", action="store_true", help="also scan kube-system etc.")
    p.add_argument("--format", choices=["markdown", "json"], default="markdown")
    p.add_argument("--out", help="write OUT.json and OUT.md instead of printing")
    p.add_argument("--fail-on-findings", action="store_true",
                   help="exit with code 1 if anything is flagged (useful in CI)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    try:
        if args.file:
            objects = load_from_files(args.file)
        else:
            objects = load_from_cluster(args.namespace, args.include_system, args.context)
    except Exception as e:   # e.g. cluster unreachable, bad kubeconfig, file missing
        print(f"error: could not load workloads: {e}", file=sys.stderr)
        return 2

    inventory = build_inventory(objects)

    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out + ".json", "w", encoding="utf-8") as f:
            f.write(to_json(inventory))
        with open(args.out + ".md", "w", encoding="utf-8") as f:
            f.write(to_markdown(inventory))
        print(f"wrote {args.out}.json and {args.out}.md")
    else:
        print(to_json(inventory) if args.format == "json" else to_markdown(inventory))

    total = sum(len(i["findings"]) for i in inventory)
    if args.fail_on_findings and total:
        print(f"{total} finding(s)", file=sys.stderr)
        return 1
    return 0
