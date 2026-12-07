#!/bin/bash
# Fresh Claude Code sessions until ALL_DONE or the deadline. Waits when credits run out.
#   DEADLINE_HOURS=48 scripts/overnight_runner.sh
cd "$(dirname "$0")/.." || exit 1
BRANCH="night/overnight-2026-12-08"
STATE="reports/overnight-state.md"
LOG="reports/overnight-runner.log"
END=$(( $(date +%s) + ${DEADLINE_HOURS:-48} * 3600 ))
WAIT=${WAIT_SECONDS:-900}
export OVERNIGHT_RUN=1
caffeinate -i -w $$ &

fails=0
while [ "$(date +%s)" -lt "$END" ]; do
  grep -qx "ALL_DONE" "$STATE" 2>/dev/null && { echo "All done." | tee -a "$LOG"; exit 0; }
  [ "$(git branch --show-current)" = "$BRANCH" ] || { echo "Not on $BRANCH, stopping." | tee -a "$LOG"; exit 1; }
  echo "=== session $(date)" | tee -a "$LOG"
  out=$(claude -p "Unattended session. Read docs/OVERNIGHT_PROMPT.md, then tasks/overnight.md, then reports/overnight-state.md if present. Do the next unfinished task only, update the state file, commit, and stop." \
    --settings scripts/overnight_settings.json --strict-mcp-config \
    --permission-mode acceptEdits --allowedTools "Bash,Read,Edit,Write,Glob,Grep" \
    ${MODEL:+--model "$MODEL"} 2>&1)
  code=$?
  echo "$out" | tee -a "$LOG"
  if [ $code -eq 0 ]; then
    fails=0; sleep 10
  elif echo "$out" | grep -qiE "limit|credit|overloaded|429|529"; then
    echo "Out of credits or busy. Retrying in $WAIT seconds." | tee -a "$LOG"; sleep "$WAIT"
  else
    fails=$((fails + 1))
    [ $fails -ge 3 ] && { echo "Three failures in a row, stopping." | tee -a "$LOG"; exit 1; }
    sleep 60
  fi
done
echo "Deadline reached." | tee -a "$LOG"
