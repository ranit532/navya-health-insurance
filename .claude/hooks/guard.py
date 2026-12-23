#!/usr/bin/env python3
"""PreToolUse guard for Claude Code.

Simple permission patterns miss commands such as `terraform -chdir=infra/runtime destroy`
or `bash -c "terraform apply -auto-approve"`. This hook parses the command and blocks:

- direct `terraform destroy` (or `apply -destroy`)
- `-auto-approve` anywhere outside the approved scripts
- `terraform apply` without a saved plan file
- `teardown-all.sh`
- pushes to main, force pushes, and `gh pr merge`
- reading AWS credentials, .env files or Terraform state from the shell
- any `global.` Bedrock inference profile ID (India `in.` profiles only)

Reads the hook JSON on stdin. Prints a deny decision as JSON; exits 0 either way.
Standard library only, so it runs with any python3.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator

# A cross-region "global" inference profile ID, e.g. global.<provider>.<model>.
GLOBAL_PROFILE_RE = re.compile(
    r"\bglobal\.(anthropic|amazon|meta|mistral|cohere|ai21|deepseek|openai|qwen|writer"
    r"|twelvelabs|stability)\.[a-z0-9]",
    re.I,
)

WRAPPERS = {"env", "sudo", "time", "command", "nohup", "exec", "builtin", "nice", "caffeinate"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
SEPARATORS = {";", "&&", "||", "|", "&", "|&", "(", ")", "\n"}
SECRET_PATH_RE = re.compile(
    r"(\.aws/credentials|(^|/)\.env(\.[A-Za-z0-9_-]+)?$|\.tfstate(\.|$)|\.tfstate\.backup$)"
)
SECRET_EXEMPT_RE = re.compile(r"\.env\.example$")
READERS = {
    "cat",
    "less",
    "more",
    "head",
    "tail",
    "bat",
    "grep",
    "rg",
    "awk",
    "sed",
    "cp",
    "mv",
    "scp",
    "base64",
    "xxd",
    "od",
    "strings",
    "open",
    "code",
    "vim",
    "vi",
    "nano",
    "jq",
    "source",
    ".",
    "tee",
    "curl",
    "nc",
    "python",
    "python3",
}


def deny(reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"guard.py blocked this: {reason}",
                }
            }
        )
    )
    sys.exit(0)


def split_commands(command: str) -> Iterator[list[str]]:
    """Yield simple commands (argv lists), recursing into `bash -c` and `$(...)`."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        # Unbalanced quotes: fall back to whitespace split so we still inspect it.
        tokens = command.replace(";", " ; ").replace("&&", " && ").split()

    current: list[str] = []
    for tok in tokens:
        if tok in SEPARATORS or set(tok) <= set(";&|()"):
            if current:
                yield from expand(current)
            current = []
        else:
            current.append(tok)
    if current:
        yield from expand(current)


def expand(argv: list[str]) -> Iterator[list[str]]:
    # Strip leading VAR=value assignments and wrappers like env/sudo/time.
    i = 0
    while i < len(argv):
        tok = argv[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok):
            i += 1
        elif os.path.basename(tok) in WRAPPERS:
            i += 1
            while i < len(argv) and argv[i].startswith("-"):
                i += 1
        else:
            break
    argv = argv[i:]
    if not argv:
        return
    # Command substitutions inside any argument.
    for tok in argv:
        for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", tok):
            for part in inner:
                if part:
                    yield from split_commands(part)
    prog = os.path.basename(argv[0])
    if prog in SHELLS and "-c" in argv[1:]:
        idx = argv.index("-c")
        if idx + 1 < len(argv):
            yield from split_commands(argv[idx + 1])
            return
    if prog == "eval":
        yield from split_commands(" ".join(argv[1:]))
        return
    if prog == "xargs":
        # xargs [opts] cmd args...: inspect the command it runs.
        rest = [t for t in argv[1:] if not t.startswith("-")]
        if rest:
            yield from expand(rest)
        return
    yield argv


def current_branch() -> str:
    try:
        out = subprocess.run(
            ["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def check_terraform(argv: list[str]) -> None:
    args = argv[1:]
    if any(
        a in ("-auto-approve", "--auto-approve") or a.startswith("-auto-approve=") for a in args
    ):
        deny(
            "terraform -auto-approve is only allowed inside scripts/start.sh, stop.sh and the "
            "auto-stop job. Save a plan and ask for APPLY APPROVED."
        )
    # Find the subcommand: first arg that is not a global option like -chdir=...
    sub_idx = next((i for i, a in enumerate(args) if not a.startswith("-")), None)
    if sub_idx is None:
        return
    sub = args[sub_idx]
    rest = args[sub_idx + 1 :]
    if sub == "destroy" or (sub == "apply" and "-destroy" in rest):
        deny(
            "direct terraform destroy is blocked. Use scripts/stop.sh (runtime only) or wait "
            "for DESTROY APPROVED <stack>."
        )
    if sub == "apply":
        positional = [a for a in rest if not a.startswith("-")]
        has_plan = any(re.search(r"(^|/)(tfplan[^/]*|[^/]*\.tfplan)$", p) for p in positional)
        if not has_plan:
            deny(
                "terraform apply must apply a saved plan file (terraform plan -out=tfplan, then "
                "terraform apply tfplan) after APPLY APPROVED <stack>."
            )
    if sub == "state" and rest[:1] and rest[0] in ("rm", "push", "replace-provider"):
        deny(f"terraform state {rest[0]} changes state directly. Ask the user first.")


def check_git(argv: list[str]) -> None:
    args = argv[1:]
    # Skip git global options such as -C dir, -c k=v.
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-C", "-c") else 1
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1 :]
    if sub != "push":
        return
    if any(
        a
        in (
            "-f",
            "--force",
            "--force-with-lease",
            "--force-if-includes",
            "--mirror",
            "--delete",
            "-d",
        )
        or a.startswith("--force-with-lease=")
        for a in rest
    ):
        deny("force pushes, mirror pushes and remote deletes are blocked.")
    refspecs = [a for a in rest if not a.startswith("-")]
    for ref in refspecs[1:]:
        if ref.startswith("+"):
            deny("force refspec (+ref) is blocked.")
        dest = ref.split(":")[-1]
        if dest in ("main", "master", "refs/heads/main", "refs/heads/master"):
            deny("pushes to main are blocked. Push a feature branch and open a pull request.")
    if len(refspecs) <= 1 and current_branch() in ("main", "master"):
        deny("you are on main; a bare git push would push main. Switch to a feature branch.")
    if "--all" in rest:
        deny("git push --all would push main.")


def check_argv(argv: list[str]) -> None:
    prog = os.path.basename(argv[0])
    if prog in ("terraform", "tofu"):
        check_terraform(argv)
    elif prog == "git":
        check_git(argv)
    elif prog == "gh" and argv[1:3] == ["pr", "merge"]:
        deny("gh pr merge is blocked. The user merges pull requests.")
    if any(os.path.basename(a) == "teardown-all.sh" for a in argv):
        deny("teardown-all.sh deletes everything including data. Only the user runs it.")
    if prog in READERS or prog.startswith("python"):
        for a in argv[1:]:
            if SECRET_PATH_RE.search(a) and not SECRET_EXEMPT_RE.search(a):
                deny(f"reading or copying a secret or state file ({a}) is blocked.")


def check_bash(command: str) -> None:
    if GLOBAL_PROFILE_RE.search(command):
        deny("global.* inference profiles are not allowed. Use in.* (India) profiles only.")
    for argv in split_commands(command):
        check_argv(argv)
    # Belt and braces on the raw string, in case parsing missed a construct.
    flat = re.sub(r"\s+", " ", command)
    if re.search(r"\bterraform\b[^;&|]*\s(destroy|-auto-approve)\b", flat):
        deny("terraform destroy / -auto-approve detected.")
    if re.search(r"(^|[\s/])teardown-all\.sh\b", flat):
        deny("teardown-all.sh is user-only.")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    tool = payload.get("tool_name", "")
    tin = payload.get("tool_input", {}) or {}
    if tool == "Bash":
        check_bash(str(tin.get("command", "")))
    elif tool in ("Write", "Edit", "MultiEdit"):
        path = str(tin.get("file_path", ""))
        text = " ".join(str(tin.get(k, "")) for k in ("content", "new_string"))
        for e in tin.get("edits", []) or []:
            text += " " + str(e.get("new_string", ""))
        if GLOBAL_PROFILE_RE.search(text):
            deny("global.* inference profiles are not allowed in code. Use in.* profiles.")
        if SECRET_PATH_RE.search(path) and not SECRET_EXEMPT_RE.search(path):
            deny(f"writing to a secret or state file ({path}) is blocked.")


if __name__ == "__main__":
    main()
