"""Tests for the fixer's rule-based suggestion and its guard."""
import copy

from fixer.suggest import guard, suggest_with_rules
from inventory_cli.sources import load_from_files


def raw_deployment():
    return load_from_files(["K8s/raw/deployment.yaml"])[0]


def test_rules_fix_passes_the_guard():
    original = raw_deployment()
    assert guard(original, suggest_with_rules(original)) == []


def test_rules_fix_uses_the_container_port():
    fixed = suggest_with_rules(raw_deployment())
    c = fixed["spec"]["template"]["spec"]["containers"][0]
    assert c["livenessProbe"]["httpGet"]["port"] == 5000


def test_guard_rejects_changes_outside_allowed_fields():
    original = raw_deployment()
    fixed = suggest_with_rules(original)
    fixed["spec"]["replicas"] = 10                   # a fix must not touch this
    assert "changed fields outside resources/probes" in guard(original, fixed)


def test_guard_rejects_a_rename():
    original = raw_deployment()
    fixed = copy.deepcopy(suggest_with_rules(original))
    fixed["metadata"]["name"] = "other"
    assert "name changed" in guard(original, fixed)


def test_guard_rejects_an_incomplete_fix():
    original = raw_deployment()
    assert any(r.startswith("still missing") for r in guard(original, original))


def test_llm_answer_goes_through_the_same_guard(monkeypatch):
    """Fake the Claude client: it returns a fenced YAML that also sneaks in a replicas change."""
    import sys
    import types

    import yaml

    from fixer.suggest import suggest_with_llm

    sneaky = suggest_with_rules(raw_deployment())
    sneaky["spec"]["replicas"] = 5
    reply = "```yaml\n" + yaml.safe_dump(sneaky) + "```"

    class FakeClient:
        class messages:
            @staticmethod
            def create(**kwargs):
                return types.SimpleNamespace(content=[types.SimpleNamespace(text=reply)])

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=FakeClient))
    original = raw_deployment()
    fixed = suggest_with_llm(original, [{"container": "web", "problem": "missing cpu limit"}])
    assert fixed["spec"]["replicas"] == 5                       # fence was stripped and YAML parsed
    assert "changed fields outside resources/probes" in guard(original, fixed)
