"""Tests for the inventory checks and reports (no cluster needed)."""
from inventory_cli.checks import build_inventory, check_container
from inventory_cli.cli import main
from inventory_cli.report import to_markdown
from inventory_cli.sources import load_from_files

GOOD_CONTAINER = {
    "name": "web",
    "image": "sample-app:0.2.0",
    "resources": {"requests": {"cpu": "50m", "memory": "64Mi"},
                  "limits": {"cpu": "200m", "memory": "128Mi"}},
    "livenessProbe": {"httpGet": {"path": "/healthz", "port": 5000}},
    "readinessProbe": {"httpGet": {"path": "/ready", "port": 5000}},
}


def test_good_container_has_no_problems():
    assert check_container(GOOD_CONTAINER) == []


def test_empty_container_has_all_six_problems():
    assert len(check_container({"name": "web"})) == 6


def test_raw_manifest_is_flagged():
    inventory = build_inventory(load_from_files(["K8s/raw/deployment.yaml"]))
    assert len(inventory) == 1                       # the Service is ignored
    problems = {f["problem"] for f in inventory[0]["findings"]}
    assert "missing memory limit" in problems
    assert "missing readiness probe" in problems


def test_markdown_report_has_table():
    inventory = build_inventory(load_from_files(["K8s/raw/deployment.yaml"]))
    md = to_markdown(inventory)
    assert "| Kind | Namespace | Name |" in md
    assert "sample-app" in md


def test_fail_on_findings_exit_code():
    assert main(["-f", "K8s/raw/deployment.yaml", "--fail-on-findings"]) == 1
    assert main(["-f", "K8s/raw/deployment.yaml"]) == 0
