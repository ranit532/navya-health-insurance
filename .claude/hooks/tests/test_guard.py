"""Tests for .claude/hooks/guard.py: run it as Claude Code would, with JSON on stdin."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "guard.py"
# Built at runtime so this file does not itself contain a blocked model ID.
GLOBAL_ID = "glob" + "al.anthropic.claude-sonnet-5"


def run(payload: dict[str, object], cwd: Path | None = None) -> str | None:
    """Return the deny reason, or None if allowed."""
    out = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
        cwd=cwd,
    )
    if not out.stdout.strip():
        return None
    decision = json.loads(out.stdout)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    return str(decision["permissionDecisionReason"])


def bash(cmd: str, cwd: Path | None = None) -> str | None:
    return run({"tool_name": "Bash", "tool_input": {"command": cmd}}, cwd)


BLOCKED = [
    "terraform destroy",
    "terraform -chdir=infra/runtime destroy",
    "/opt/homebrew/bin/terraform -chdir=infra/runtime destroy -var-file=dev.tfvars",
    "terraform apply -destroy tfplan",
    "AWS_PROFILE=x terraform -chdir=infra/persistent destroy",
    "env AWS_REGION=ap-south-1 terraform destroy",
    "cd infra && terraform destroy",
    "make fmt; terraform destroy",
    'bash -c "terraform -chdir=infra/runtime destroy"',
    "sh -c 'cd infra/runtime && terraform destroy'",
    "eval terraform destroy",
    "echo $(terraform destroy)",
    "terraform apply -auto-approve",
    "terraform apply -auto-approve tfplan",
    "terraform -chdir=infra/bootstrap apply -auto-approve=true",
    "terraform apply",
    "terraform -chdir=infra/bootstrap apply",
    "terraform apply -var env=dev",
    "terraform state rm aws_s3_bucket.state",
    "./scripts/teardown-all.sh",
    "bash scripts/teardown-all.sh",
    "git push origin main",
    "git push origin HEAD:main",
    "git push origin feat/x:refs/heads/main",
    "git push --force origin feat/phase-0",
    "git push -f",
    "git push --force-with-lease origin feat/x",
    "git push origin +feat/x",
    "git push --all",
    "git -C /tmp/repo push origin main",
    "gh pr merge 12 --squash",
    "cat ~/.aws/credentials",
    "cp ~/.aws/credentials /tmp/x",
    "cat .env",
    "grep KEY .env.local",
    "cat infra/bootstrap/terraform.tfstate",
    "jq . infra/runtime/terraform.tfstate.backup",
    f"aws bedrock-runtime converse --model-id {GLOBAL_ID}",
    f"MODEL={GLOBAL_ID} uv run app",
]

ALLOWED = [
    "terraform fmt -recursive infra",
    "terraform -chdir=infra/bootstrap validate",
    "terraform -chdir=infra/bootstrap plan -out=tfplan",
    "terraform -chdir=infra/bootstrap apply tfplan",
    "terraform -chdir=infra/runtime apply runtime.tfplan",
    "terraform -chdir=infra/bootstrap apply /tmp/x/tfplan",
    "terraform test",
    "terraform state list",
    "git push -u origin feat/phase-0-foundations",
    "git push origin feat/phase-1-data",
    "git status && git commit -m 'feat: x'",
    "gh pr create --title x --body y",
    "uv run pytest -q",
    "cat .env.example",
    "grep -r destroy docs/",
    "aws bedrock-runtime converse --model-id in.anthropic.claude-sonnet-5",
    "./scripts/start.sh --hours 2",
    "./scripts/stop.sh",
    "echo 'global settings'",
]


@pytest.mark.parametrize("cmd", BLOCKED)
def test_blocked(cmd: str) -> None:
    assert bash(cmd) is not None, f"should be blocked: {cmd}"


@pytest.mark.parametrize("cmd", ALLOWED)
def test_allowed(cmd: str, tmp_path: Path) -> None:
    # Run in a non-git temp dir so "current branch is main" does not apply.
    assert bash(cmd, cwd=tmp_path) is None, f"should be allowed: {cmd}"


def test_bare_push_on_main_is_blocked(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    assert bash("git push", cwd=tmp_path) is not None
    assert bash("git push origin", cwd=tmp_path) is not None


def test_bare_push_on_feature_branch_is_allowed(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(tmp_path)], check=True)
    assert bash("git push", cwd=tmp_path) is None


def test_write_with_global_profile_is_blocked() -> None:
    reason = run(
        {
            "tool_name": "Write",
            "tool_input": {"file_path": "app/gateway.py", "content": f'MODEL = "{GLOBAL_ID}"'},
        }
    )
    assert reason is not None


def test_edit_with_global_profile_is_blocked() -> None:
    reason = run(
        {
            "tool_name": "Edit",
            "tool_input": {
                "file_path": "app/gateway.py",
                "old_string": "a",
                "new_string": GLOBAL_ID,
            },
        }
    )
    assert reason is not None


def test_write_to_env_file_is_blocked() -> None:
    assert (
        run({"tool_name": "Write", "tool_input": {"file_path": "/repo/.env", "content": "X=1"}})
        is not None
    )


def test_write_env_example_is_allowed() -> None:
    assert (
        run(
            {
                "tool_name": "Write",
                "tool_input": {"file_path": "/repo/.env.example", "content": "X=1"},
            }
        )
        is None
    )


def test_in_profile_in_code_is_allowed() -> None:
    assert (
        run(
            {
                "tool_name": "Write",
                "tool_input": {
                    "file_path": "app/gateway.py",
                    "content": 'MODEL = "in.anthropic.claude-sonnet-5"',
                },
            }
        )
        is None
    )


def test_garbage_input_is_ignored() -> None:
    out = subprocess.run(
        [sys.executable, str(GUARD)],
        input="not json",
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert out.stdout == ""
