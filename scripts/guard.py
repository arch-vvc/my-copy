"""PreToolUse guard for unattended runs. Exit 2 blocks the call."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRANCH = "night/overnight-2026-12-08"
LOCKED = ("scripts/guard.py", "scripts/overnight_settings.json", "scripts/overnight_runner.sh")

PUSH_OK = re.compile(rf"git push (-u )?mine {re.escape(BRANCH)}")
PR_OK = re.compile(r"gh pr (create|edit|view|list)\b[^;&|`$]*--repo arch-vvc/my-copy\b[^;&|`]*", re.S)
BLOCKED = [
    r"\bgit\b[^\n;&|]*\b(merge|rebase|reset\s+--hard|clean|remote|config)\b",
    r"\bgit\s+(checkout|switch)\b",
    r"\brm\s+-[a-zA-Z]*[rf]",
    r"\b(sudo|launchctl|pmset|crontab|osascript|curl|wget|ssh|scp|nc)\b",
    r"\bpip3?\s+(install|uninstall)\b",
    r"\b(brew|npm|vercel|netlify|kubectl)\b",
    r"\.env\b",
    r"--send\b",
    r"scripts/(guard\.py|overnight_)",
]


def reason(tool, args):
    if tool == "Bash":
        cmd = args.get("command", "").strip()
        if re.search(r"\bgit\b.*\bpush\b", cmd, re.S):
            return None if PUSH_OK.fullmatch(cmd) else "only the plain push of the night branch to mine"
        if re.search(r"(^|[;&|(]\s*)gh\s", cmd):
            return None if PR_OK.fullmatch(cmd) else "only gh pr commands on arch-vvc/my-copy"
        return next((f"matches {p}" for p in BLOCKED if re.search(p, cmd)), None)
    path = args.get("file_path") or args.get("path") or ""
    if not path:
        return None
    full = os.path.realpath(os.path.join(ROOT, path))
    if os.path.basename(full).startswith(".env"):
        return "secrets file"
    if tool in ("Edit", "Write", "NotebookEdit"):
        if not full.startswith(ROOT + os.sep):
            return "write outside the repository"
        rel = os.path.relpath(full, ROOT)
        if rel in LOCKED or rel.startswith((".git/", ".claude/")):
            return "locked file"
    return None


if __name__ == "__main__":
    try:
        event = json.load(sys.stdin)
        why = reason(event.get("tool_name", ""), event.get("tool_input", {}))
    except Exception as exc:  # fail closed
        why = f"guard error: {exc}"
    if why:
        print(f"Blocked by overnight guard: {why}", file=sys.stderr)
        sys.exit(2)
