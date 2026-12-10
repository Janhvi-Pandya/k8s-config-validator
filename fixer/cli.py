"""Suggest fixes for flagged workloads in a YAML file.

  python -m fixer K8s/raw/deployment.yaml                 # rule-based fix
  python -m fixer K8s/raw/deployment.yaml --provider llm  # ask Claude (needs ANTHROPIC_API_KEY)
  python -m fixer K8s/raw/deployment.yaml --no-cluster    # only write the fixed file

Steps: find problems -> suggest fix -> guard checks it -> write fixes/<name>.fixed.yaml
-> server-side dry run -> kubectl diff -> apply ONLY if you type 'apply'.
"""
import argparse
import os
import sys

import yaml

from inventory_cli.checks import WORKLOAD_KINDS, inventory_item
from inventory_cli.sources import load_from_files
from fixer import kube
from fixer.suggest import guard, suggest_with_llm, suggest_with_rules


def main(argv=None):
    p = argparse.ArgumentParser(prog="fixer", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", help="YAML file with the workload(s) to fix")
    p.add_argument("--provider", choices=["rules", "llm"], default="rules")
    p.add_argument("--out-dir", default="fixes")
    p.add_argument("--no-cluster", action="store_true", help="skip dry run, diff and apply")
    args = p.parse_args(argv)

    for obj in load_from_files([args.file]):
        if obj.get("kind") not in WORKLOAD_KINDS:
            continue
        item = inventory_item(obj)
        name = item["name"]
        if not item["findings"]:
            print(f"{name}: nothing to fix")
            continue
        print(f"{name}: {len(item['findings'])} problem(s): "
              + ", ".join(f["problem"] for f in item["findings"]))

        # 1. suggest
        try:
            fixed = suggest_with_llm(obj, item["findings"]) if args.provider == "llm" \
                else suggest_with_rules(obj)
        except Exception as e:
            print(f"{name}: could not get a suggestion: {e}", file=sys.stderr)
            return 2

        # 2. guard: never trust the suggestion blindly
        reasons = guard(obj, fixed)
        if reasons:
            print(f"{name}: suggestion rejected: {'; '.join(reasons)}", file=sys.stderr)
            return 1

        # 3. write it down so a human can read it
        os.makedirs(args.out_dir, exist_ok=True)
        path = os.path.join(args.out_dir, f"{name}.fixed.yaml")
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(fixed, f, sort_keys=False)
        print(f"{name}: fix written to {path}")

        if args.no_cluster:
            continue

        # 4. dry run against the real API server: validates, saves nothing
        dry = kube.server_dry_run(path)
        if dry.returncode != 0:
            print(f"{name}: server dry run failed:\n{dry.stderr}", file=sys.stderr)
            return 1
        print(f"dry run ok: {dry.stdout.strip()}")

        # 5. show the exact change
        d = kube.diff(path)
        if d.returncode not in (0, 1):            # 0 = same, 1 = differences, anything else = error
            print(f"{name}: kubectl diff failed:\n{d.stderr}", file=sys.stderr)
            return 1
        print(d.stdout or "(no differences from the live object)")

        # 6. explicit human approval, nothing is applied otherwise
        answer = input(f"Type 'apply' to apply this fix to {name}, anything else to skip: ")
        if answer.strip() == "apply":
            result = kube.apply(path)
            print(result.stdout or result.stderr)
        else:
            print(f"{name}: skipped, nothing changed")
    return 0
