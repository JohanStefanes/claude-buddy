#!/usr/bin/env python3
"""Write per-session buddy state. Called by set_state.sh with:
BUDDY_STATE = idle | thinking | working | done | question | end
BUDDY_JSON  = hook input JSON (has session_id + cwd)
State "end" removes the session's file (session closed).
"""
import json, os, sys, time, glob

STATE_DIR = "/tmp/claude_buddy_state.d"

state = os.environ.get("BUDDY_STATE", "idle")
try:
    hook = json.loads(os.environ.get("BUDDY_JSON") or "{}")
except ValueError:
    hook = {}

sid = str(hook.get("session_id") or "manual").replace("/", "_")
cwd = os.path.basename(hook.get("cwd") or "")

os.makedirs(STATE_DIR, exist_ok=True)
path = os.path.join(STATE_DIR, sid + ".json")

if state == "end":
    try:
        os.remove(path)
    except OSError:
        pass
    sys.exit(0)

tmp = path + ".tmp"
with open(tmp, "w") as fp:
    json.dump({"state": state, "ts": time.time(), "cwd": cwd}, fp)
os.replace(tmp, path)

# prune session files not touched in 12 h (crashed / long-gone sessions)
now = time.time()
for f in glob.glob(os.path.join(STATE_DIR, "*.json")):
    try:
        if now - os.path.getmtime(f) > 43200:
            os.remove(f)
    except OSError:
        pass
