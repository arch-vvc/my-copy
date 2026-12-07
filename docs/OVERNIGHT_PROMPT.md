# Standing rules for unattended sessions

Read this, then `tasks/overnight.md`, then `reports/overnight-state.md` (if it exists).

- Work only inside this repository, only on the branch `night/overnight-2026-12-08`.
- Never push or merge to main. Never push to the `origin` remote. Never force push.
  The only push allowed is `git push mine night/overnight-2026-12-08`.
- Never send email or any message. Never read or touch `.env`. Never run launchctl, pmset or crontab.
- Never edit `scripts/guard.py`, `scripts/overnight_settings.json` or `scripts/overnight_runner.sh`.
- Never delete data files or the old pipeline. New work sits beside `src/` until it matches it.
- Install no packages. Use `myenv/bin/python`.
- One shell command per call, in the foreground, under 9 minutes.
- Do ONE task per session, then stop. Commit after the task.
- Keep `reports/overnight-state.md` current: start time, each task as todo, done or parked, notes for the next session.
- When every task is done or parked, put the single word ALL_DONE on its own line in that file.
- If a task fails its check after one fix attempt, park it, record why and move on.
- Report real numbers with their caveats. A failed test is a result: record it, never tune until it passes
  on held out data, never invent data.
- If the guard blocks a command, do not work around it. Record it in the report.
