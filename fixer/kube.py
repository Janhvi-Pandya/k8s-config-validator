"""Small wrappers around kubectl. The fix is tested against the real API server
before anything changes: server-side dry run, then a diff for a human to read."""
import subprocess


def run(args):
    return subprocess.run(["kubectl", *args], capture_output=True, text=True)


def server_dry_run(path):
    """API server validates the object (schema, admission) but saves nothing."""
    return run(["apply", "--dry-run=server", "-f", path])


def diff(path):
    """Show what would change compared to what's live. Exit code 1 just means 'there are differences'."""
    return run(["diff", "-f", path])


def apply(path):
    return run(["apply", "-f", path])
