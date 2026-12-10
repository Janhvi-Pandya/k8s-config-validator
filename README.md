# Kubernetes Config Validation & Inventory Tool

A small project that checks Kubernetes config in two places:

- before deploy (CI): render the Helm chart with Kustomize overlays, then check the YAML with kubeconform (schema) and Conftest (policy)
- after deploy (CLI): a Python tool asks the live cluster what's running and flags missing resource limits and health probes

When something is flagged, the fixer suggests a fix (simple rules or an LLM), tests it with a server-side dry run, shows the diff, and only applies it if you type `apply`.

## Layout

```
app/                     sample Flask service + Dockerfile (runs as non-root user 10001)
K8s/raw/                 first hand-written YAML; deliberately incomplete ("bad" example)
charts/sample-app/       Helm chart: resources, probes, non-root security context
kustomize/base/          renders the Helm chart
kustomize/overlays/dev/  namespace dev, 1 replica
kustomize/overlays/prod/ namespace prod, 3 replicas, bigger resources
inventory_cli/           Python CLI: inventory + checks + JSON/Markdown reports
fixer/                   suggest fix -> guard -> dry run -> diff -> approval -> apply
policy/                  Conftest (Rego) policies and their unit tests
tests/                   pytest tests for the CLI and fixer
.github/workflows/ci.yml CI pipeline
```

## Run it locally (Windows, MSYS2/Git Bash)

Tools: Docker Desktop, kind, kubectl, Helm (3 or 4), Python 3.11. Kustomize is built into kubectl.

```bash
winget install Helm.Helm            # run in PowerShell, then reopen bash
helm version                        # check it's found
```

1. Build the new image (now 0.2.0, non-root) and load it into kind:

```bash
docker build -t sample-app:0.2.0 app/
kind load docker-image sample-app:0.2.0 --name k8s-validator
```

2. Deploy the dev overlay and check it:

```bash
helm template sample-app charts/sample-app > kustomize/base/rendered.yaml   # Helm renders the chart
kubectl kustomize kustomize/overlays/dev | kubectl apply -f -                # Kustomize adds the dev changes
kubectl -n dev get pods
```

3. Python setup and tests:

```bash
python -m venv .venv
source .venv/Scripts/activate       # or .venv/bin/activate, depending on your Python
pip install -r requirements-dev.txt
pytest -q
```

4. Scan the cluster. `default` still has the old raw deployment (flagged), `dev` is clean:

```bash
python -m inventory_cli
python -m inventory_cli --out reports/inventory      # writes .json and .md
```

5. Fix the raw deployment (dry run + diff, then asks before applying):

```bash
python -m fixer K8s/raw/deployment.yaml                    # rule-based
python -m fixer K8s/raw/deployment.yaml --provider llm     # needs ANTHROPIC_API_KEY
```

## CI

`.github/workflows/ci.yml` runs on every push:

1. unit-tests: pytest
2. validate: helm lint, render dev/prod, kubeconform, conftest verify, conftest test, and a check that the bad raw manifest fails the policies
3. kind-e2e: creates a kind cluster, deploys dev, scans it with the CLI (fails on findings), server dry-runs the fixer's output, uploads the report
