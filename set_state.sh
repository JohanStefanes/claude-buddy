#!/bin/bash
# Called by Claude Code hooks to update the buddy's state.
# Usage: set_state.sh <state>
# States: idle | thinking | working | done | question | end
# The hook's JSON on stdin (session_id, cwd) picks which buddy reacts.
export BUDDY_STATE="${1:-idle}"
export BUDDY_JSON="$(cat 2>/dev/null || true)"
exec python3 "$(cd "$(dirname "$0")" && pwd)/set_state.py"
