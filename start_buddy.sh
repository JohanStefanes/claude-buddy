#!/bin/bash
# Start the buddies (Clawd + cube) in the background (survives closing the terminal).
DIR="$(cd "$(dirname "$0")" && pwd)"
pkill -f "$DIR/shimeji.py" 2>/dev/null
pkill -f "$DIR/buddy.py"   2>/dev/null
sleep 0.3
nohup python3 "$DIR/buddy.py" > /tmp/claude_buddy.log 2>&1 &
disown
echo "Buddies started (PID $!) - log: /tmp/claude_buddy.log"
