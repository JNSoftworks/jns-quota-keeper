"""Agent limit: a Claude Code PreToolUse hook (matcher "Agent|Task") that stops endless agent chains.

Part of JN's Quota Keeper, token-saving tactics by Jaber Felippe Neto (JN Softworks).
Copyright (c) 2026 Jaber Felippe Neto (JN Softworks). SPDX-License-Identifier: MIT (full text in the guide's LICENSE.md).

Main conversation = level 0, an agent it opens = level 1, an agent opened by an agent = level 2.
Level 2 opens nobody, and each agent opens at most MAX_CHILDREN agents.

It reads the sub-agents' *.meta.json files, which are internal to Claude Code and may change;
if they do, it stops braking but never blocks anything by mistake.

Usage: python agent_limit.py [--test]   (with no argument it reads the hook data from stdin)
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

MAX_LEVEL = 2
MAX_CHILDREN = 10
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def plugin_mode():
    # True when this file came with the plugin: it sits under CLAUDE_PLUGIN_ROOT or <config>/plugins.
    try:
        me = os.path.normcase(os.path.realpath(__file__))
        for root in (os.path.join(CONFIG, "plugins"), os.environ.get("CLAUDE_PLUGIN_ROOT") or ""):
            if root and me.startswith(os.path.normcase(os.path.realpath(root)).rstrip(os.sep) + os.sep):
                return True
    except Exception:
        pass
    return False


def duplicate_hook():
    # In plugin mode, stay silent when settings.json already registers this hook (both would run).
    try:
        with open(os.path.join(CONFIG, "settings.json"), encoding="utf-8") as fh:
            return os.path.basename(__file__) in json.dumps(json.load(fh).get("hooks") or {})
    except Exception:
        return False


def main():
    if plugin_mode() and duplicate_hook():
        return
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        me = str(data.get("agent_id") or "")
        transcript = data.get("transcript_path") or ""
        if not me or not transcript:
            return
        folder = os.path.join(transcript[:-6], "subagents")
        level = 1
        children = 0
        for meta in glob.glob(os.path.join(folder, "*.meta.json")):
            try:
                with open(meta, encoding="utf-8") as fh:
                    m = json.load(fh)
            except (OSError, ValueError):
                continue
            name = os.path.basename(meta)[:-10]
            if name in (f"agent-{me}", me):
                level = int(m.get("spawnDepth") or 1)
            if str(m.get("parentAgentId") or "") == me:
                children += 1
        reason = None
        if level >= MAX_LEVEL:
            reason = (f"Agent limit: you are a level {level} agent, and agents at this level don't open other agents "
                      "(brake against endless chains). Do the work yourself or return what is left to your coordinator.")
        elif children >= MAX_CHILDREN:
            reason = (f"Agent limit: you have already opened {children} agents (maximum {MAX_CHILDREN}). "
                      "Finish with what you have and return the summary; to continue a piece, send a message "
                      "(SendMessage) to an agent that already returned.")
    except Exception:
        return
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))


def selftest():
    # Runs a copy of this script in a temporary folder, as the hook does: fake hook data on stdin.
    root = tempfile.mkdtemp(prefix="agent_limit_test_")
    ok = True

    def check(name, cond):
        nonlocal ok
        ok = ok and cond
        print(f"{'ok  ' if cond else 'FAIL'} {name}")

    try:
        os.makedirs(os.path.join(root, "hooks"))
        script = os.path.join(root, "hooks", "agent_limit.py")
        shutil.copy(os.path.abspath(__file__), script)
        transcript = os.path.join(root, "projects", "session.jsonl")
        subagents = os.path.join(root, "projects", "session", "subagents")
        os.makedirs(subagents)
        open(transcript, "w").close()

        def meta(agent, depth, parent=""):
            with open(os.path.join(subagents, f"agent-{agent}.meta.json"), "w", encoding="utf-8") as fh:
                json.dump({"spawnDepth": depth, "parentAgentId": parent}, fh)

        def run(stdin):
            env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
            env["CLAUDE_CONFIG_DIR"] = os.path.join(root, "config")
            res = subprocess.run([sys.executable, script], input=stdin, capture_output=True, env=env, timeout=60)
            if res.returncode or not res.stdout.strip():
                return ""
            return json.loads(res.stdout)["hookSpecificOutput"]["permissionDecisionReason"]

        def ask(agent):
            data = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "transcript_path": transcript}
            if agent:
                data["agent_id"] = agent
            return run(json.dumps(data).encode())

        meta("coord", 1)
        check("main conversation: allowed", ask("") == "")
        check("level 1 with no children: allowed", ask("coord") == "")
        for i in range(MAX_CHILDREN - 1):
            meta(f"kid{i}", 2, "coord")
        check(f"level 1 with {MAX_CHILDREN - 1} children: allowed", ask("coord") == "")
        meta(f"kid{MAX_CHILDREN - 1}", 2, "coord")
        said = ask("coord")
        check(f"level 1 with {MAX_CHILDREN} children: denied", f"maximum {MAX_CHILDREN}" in said and "SendMessage" in said)
        check("level 2 agent: denied", "level 2" in ask("kid0"))
        check("broken input: allowed", run(b"not json") == "")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("ALL OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--test"]:
        sys.exit(selftest())
    main()
