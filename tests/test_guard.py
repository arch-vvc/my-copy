"""The overnight guard, tested as a pure function. Nothing here runs a command."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from guard import BRANCH, reason  # noqa: E402

ALLOWED = [
    f"git push mine {BRANCH}",
    "myenv/bin/python -m pytest tests/ -q",
    "git commit -m x",
    f"gh pr create --repo arch-vvc/my-copy --base main --head {BRANCH}",
]
REFUSED = [
    "git push origin main",
    "git push mine main",
    f"git push -f mine {BRANCH}",
    f"git push mine {BRANCH} && git push origin main",
    "git merge main",
    "git switch main",
    "rm -rf data",
    "cat .env",
    "pip install x",
    "gh pr merge 1 --repo arch-vvc/my-copy",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_allowed(command):
    assert reason("Bash", {"command": command}) is None


@pytest.mark.parametrize("command", REFUSED)
def test_refused(command):
    assert reason("Bash", {"command": command})


def test_file_writes():
    assert reason("Write", {"file_path": "scripts/guard.py"})
    assert reason("Write", {"file_path": "/tmp/outside"})
    assert reason("Write", {"file_path": "engine/a.py"}) is None
