#!/bin/bash
# Ensure the buddies are running. Idempotent: called on every SessionStart,
# starts buddy.py only if it isn't already up (no duplicate windows), and
# relaunches it if it crashed. Ignores stdin.
DIR="$(cd "$(dirname "$0")" && pwd)"
if pgrep -f "$DIR/buddy.py" >/dev/null 2>&1; then
    exit 0
fi
nohup python3 "$DIR/buddy.py" > /tmp/claude_buddy.log 2>&1 &
disown 2>/dev/null || true
exit 0
