"""Spend watch: a Claude Code hook that warns Claude when a session is getting expensive.

Part of JN's Quota Keeper, token-saving tactics by Jaber Felippe Neto (JN Softworks).
Copyright (c) 2026 Jaber Felippe Neto (JN Softworks). SPDX-License-Identifier: MIT (full text in the guide's LICENSE.md).

Install it on UserPromptSubmit and PostToolUse. It reads the session transcript (and its
sub-agents' transcripts), keeps a small state file per session next to this script, and
injects a one-line warning into Claude's context the first time each limit is crossed.

Main conversation: at CONTEXT_HANDOFF tokens Claude is told to save the handoff file (again in every cycle
between automatic summaries); after each automatic summary, to re-read the handoff file; at CONTEXT_CEILING with
no summary, and at the SWITCH_AFTER_SUMMARIES-th summary, to switch sessions when the current part is done.
Automatic summaries are read from the transcript's JSON (type "system", subtype "compact_boundary"), never from
the bare word, which a message can quote.

Agents are measured by the size of their own conversation, not by their number of calls. At the first
AGENT_CONTEXT size the agent is told to finish the item in progress, save its resume point and return; at the
second, to save and return now. At AGENT_LOOP_CALLS calls it only gets a reminder to check it is not looping.

Sentinel: if an agent is summarized automatically, or the main conversation is summarized automatically below
CONTEXT_HANDOFF, the compaction point has moved (usually a new Claude Code version) and the numbers need a look.

Env QUOTA_KEEPER_POINT overrides POINT (weighted tokens per 1%).
Env QUOTA_KEEPER_AGENT_CONTEXT overrides AGENT_CONTEXT: two numbers, e.g. "120000,170000" for a 200k window.
Env QUOTA_KEEPER_MAIN_CONTEXT overrides CONTEXT_HANDOFF and CONTEXT_CEILING: two numbers, e.g. "70000,100000".

The transcript format is internal to Claude Code and may change; on any error it stays silent.

Usage: python spend_watch.py [--test]   (with no argument it reads the hook data from stdin)
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

PROMPTS = [40, 80, 150]
# Main conversation at 50% is summarized at ~200k (Claude Code 2.1.308+); agents not before ~370k.
# Other windows: see the guide, Box 5 and Box 8.
CONTEXT_HANDOFF = 170_000
CONTEXT_CEILING = 400_000
SWITCH_AFTER_SUMMARIES = 3
AGENT_CONTEXT = [250_000, 350_000]
AGENT_LOOP_CALLS = 250

# Weighted tokens that make up 1% of the weekly limit on your plan (measure it with
# measure_point.py). While it is None, there are no warnings in % of the plan.
POINT = None
try:
    POINT = float(os.environ.get("QUOTA_KEEPER_POINT") or 0) or POINT
except ValueError:
    pass
POINTS = [10, 25, 50]
AGENTS_MIN_WEIGHTED = 15e6
AGENTS_OPUS_SHARE = 0.7

TEST_MARK = b"SPEND-WATCH-TEST"
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def two_numbers(name, default):
    # <name> = "first,second" (tokens); anything else keeps the default.
    try:
        nums = sorted(int(float(x)) for x in (os.environ.get(name) or "").split(",") if x.strip())
        if len(nums) == 2 and nums[0] > 0:
            return nums
    except ValueError:
        pass
    return list(default)


def agent_context():
    return two_numbers("QUOTA_KEEPER_AGENT_CONTEXT", AGENT_CONTEXT)


def main_context():
    return two_numbers("QUOTA_KEEPER_MAIN_CONTEXT", [CONTEXT_HANDOFF, CONTEXT_CEILING])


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


STATE = (os.path.join(CONFIG, "quota_keeper", "spend_watch_state") if plugin_mode()
         else os.path.join(os.path.dirname(os.path.abspath(__file__)), "spend_watch_state"))


def cache_write(u):
    # The 5-minute cache writes at 1.25x; the 1-hour cache writes at 2x.
    d = u.get("cache_creation") or {}
    h1 = d.get("ephemeral_1h_input_tokens") or 0
    total = u.get("cache_creation_input_tokens") or 0
    return 2.0 * h1 + 1.25 * max(total - h1, 0)


def weight(u):
    return ((u.get("input_tokens") or 0) + cache_write(u)
            + 0.1 * (u.get("cache_read_input_tokens") or 0) + 5 * (u.get("output_tokens") or 0))


def context_size(u):
    return (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)


def summarized(e, info, main):
    # An automatic summary (compaction) line: counted from its JSON fields, not from the bare word.
    meta = e.get("compactMetadata") or {}
    pre = meta.get("preTokens") or 0
    auto = meta.get("trigger") != "manual"
    if main and not e.get("isSidechain"):
        info["summaries"] = info.get("summaries", 0) + 1
        info["last_summary"] = pre if auto else 0
        info["context"] = 0
    elif not main and auto:
        info["summarized_at"] = pre or 1


def read_new(path, info, main):
    # Reads only the bytes added since the last run; a message is counted once per message id.
    offset = info.get("offset", 0)
    if os.path.getsize(path) < offset:
        offset = 0
        info.clear()
    with open(path, "rb") as fh:
        fh.seek(offset)
        for raw in fh:
            if not raw.endswith(b"\n"):
                break
            offset += len(raw)
            if b'"compact_boundary"' in raw:
                try:
                    e = json.loads(raw)
                except ValueError:
                    e = {}
                if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
                    summarized(e, info, main)
                    continue
            if b'"type":"assistant"' in raw:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                m = e.get("message") or {}
                mid = m.get("id")
                model = m.get("model") or "?"
                if not mid or mid == info.get("last_id") or model == "<synthetic>":
                    continue
                info["last_id"] = mid
                u = m.get("usage") or {}
                w = weight(u)
                info["weight"] = info.get("weight", 0) + w
                info["calls"] = info.get("calls", 0) + 1
                if "opus" in model:
                    info["weight_opus"] = info.get("weight_opus", 0) + w
                if not main or not e.get("isSidechain"):
                    info["context"] = context_size(u)
            elif main and b'"type":"user"' in raw and b'"tool_result"' not in raw:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if e.get("type") != "user" or e.get("isSidechain") or e.get("isMeta") or e.get("isCompactSummary"):
                    continue
                c = (e.get("message") or {}).get("content")
                if isinstance(c, list):
                    c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
                t = REMINDER.sub("", c or "").strip()
                if t and not t.startswith(("<", "[Request interrupted", "Caveat:", "This session is being continued")):
                    info["prompts"] = info.get("prompts", 0) + 1
    info["offset"] = offset


def main_warnings(state):
    m = state["main"]
    agents = state["agents"]
    a_weight = sum(i.get("weight", 0) for i in agents.values())
    a_opus = sum(i.get("weight_opus", 0) for i in agents.values())
    done = state.setdefault("warned", [])
    out = []

    n = m.get("prompts", 0)
    new = [lim for lim in PROMPTS if n >= lim and f"p{lim}" not in done]
    if new:
        done.extend(f"p{lim}" for lim in new)
        out.append(f"the user has sent {n} messages in this session; time to update the handoff file and move to a new session")

    handoff, ceiling = main_context()
    ctx = m.get("context", 0)
    r = m.get("summaries", 0)
    if r and f"reread{r}" not in done:
        done.append(f"reread{r}")
        out.append(f"this conversation was just summarized automatically (summary {r}); re-read the handoff file "
                   "before going on, because the summary may have dropped details")
    if ctx >= handoff and f"handoff{r}" not in done:
        done.append(f"handoff{r}")
        out.append(f"the conversation is at ~{ctx // 1000}k tokens and may soon be summarized automatically: if anything "
                   "changed since the last save, save it to the handoff file NOW (the user's requests and decisions, where "
                   "you stopped, agents running, next steps) and keep working")
    if ctx >= ceiling and f"ceiling{r}" not in done:
        done.append(f"ceiling{r}")
        out.append(f"the conversation is at ~{ctx // 1000}k tokens with no automatic summary; when the current part is "
                   "done, update the handoff file and switch to a successor session")
    if r >= SWITCH_AFTER_SUMMARIES and "switch" not in done:
        done.append("switch")
        out.append(f"this conversation has been summarized {r} times (a summary of a summary loses the thread); when the "
                   "current part is done, update the handoff file and switch to a successor session")
    low = m.get("last_summary", 0)
    if r and 0 < low < handoff and f"low{r}" not in done:
        done.append(f"low{r}")
        out.append(f"the conversation was summarized automatically at ~{low // 1000}k, before the handoff warning "
                   f"({handoff // 1000}k): the compaction point has moved (probably a new Claude Code version); "
                   "lower QUOTA_KEEPER_MAIN_CONTEXT and tell the user")
    for name, info in agents.items():
        if info.get("summarized_at") and f"sent:{name}" not in done:
            done.append(f"sent:{name}")
            first, second = agent_context()
            out.append(f"the agent {os.path.basename(name)[:-6]} was summarized automatically at "
                       f"~{info['summarized_at'] // 1000}k tokens; the agent warnings ({first // 1000}k/{second // 1000}k) "
                       "sit above the real compaction point: lower QUOTA_KEEPER_AGENT_CONTEXT and tell the user")

    if POINT:
        total = (m.get("weight", 0) + a_weight) / POINT
        new = [lim for lim in POINTS if total >= lim and f"t{lim}" not in done]
        if new:
            done.extend(f"t{lim}" for lim in new)
            out.append(f"this session (with its agents) has used ~{total:.0f}% of the weekly limit")

    min_weight = 2 * POINT if POINT else AGENTS_MIN_WEIGHTED
    if a_weight >= min_weight and a_opus / max(a_weight, 1) >= AGENTS_OPUS_SHARE and "opus" not in done:
        done.append("opus")
        out.append(f"{100 * a_opus / a_weight:.0f}% of this session's agent spending was on Opus; "
                   "use Sonnet for tests, simple reviews and summaries, and Haiku for logs")
    return out


def agent_warnings(data, transcript):
    agent = str(data.get("agent_id") or "")
    if not agent:
        return []
    path = os.path.join(transcript[:-6], "subagents", agent if agent.startswith("agent-") else f"agent-{agent}")
    path += "" if path.endswith(".jsonl") else ".jsonl"
    if not os.path.exists(path):
        return []
    os.makedirs(STATE, exist_ok=True)
    state_file = os.path.join(STATE, f"agent-{os.path.basename(path)[:-6]}.json")
    try:
        with open(state_file, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}
    if "test" not in state:
        with open(path, "rb") as fh:
            state["test"] = TEST_MARK in fh.read(4000)
    read_new(path, state, False)
    done = state.setdefault("warned", [])
    n = state.get("calls", 0)
    ctx = state.get("context", 0)
    # Test mark: the two size warnings come at 3 and 5 calls and the loop reminder at 4.
    measure, limits, loop = (n, [3, 5], 4) if state["test"] else (ctx, agent_context(), AGENT_LOOP_CALLS)
    out = []
    for i, lim in enumerate(limits):
        if measure >= lim and f"k{lim}" not in done:
            done.append(f"k{lim}")
            if i == 0:
                out.append(f"your conversation is at ~{ctx // 1000}k tokens ({n} calls) and every step re-reads it. "
                           "Finish the item in progress (don't stop in the middle), save the resume point where your brief "
                           "says and return the summary with 'context warning: yes'; whoever opened you continues the rest")
            else:
                out.append(f"your conversation is past ~{ctx // 1000}k tokens: close the step in progress, save the resume "
                           "point (saying where you stopped in the item) and return the summary now")
    if n >= loop and "loop" not in done:
        done.append("loop")
        out.append(f"{n} calls: this is not an order to stop; check that you are not repeating the same step "
                   "(a wait in a loop, the same error). If you are, change the plan or return")
    save(state_file, state)
    return out


def save(path, state):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def main():
    if plugin_mode() and duplicate_hook():
        return
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        event = data.get("hook_event_name") or "UserPromptSubmit"
        transcript = data.get("transcript_path") or ""
        if not transcript or not os.path.exists(transcript):
            return
        if event == "PostToolUse" and data.get("agent_id"):
            said = agent_warnings(data, transcript)
            if said:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                                         "additionalContext": "SPEND WATCH: " + " | ".join(said)}}))
            return
        session = data.get("session_id") or os.path.basename(transcript)[:-6]
        os.makedirs(STATE, exist_ok=True)
        state_file = os.path.join(STATE, f"{session}.json")
        try:
            with open(state_file, encoding="utf-8") as fh:
                state = json.load(fh)
        except (OSError, ValueError):
            state = {}
        state.setdefault("main", {})
        state.setdefault("agents", {})
        read_new(transcript, state["main"], True)
        folder = transcript[:-6]
        for sub in glob.glob(os.path.join(folder, "**", "*.jsonl"), recursive=True):
            read_new(sub, state["agents"].setdefault(os.path.relpath(sub, folder), {}), False)
        said = main_warnings(state)
        save(state_file, state)
    except Exception:
        return
    if said:
        tail = (". Tell the user in one line, in their language, with the number, in your next message to them, and act "
                "(handoff file, successor session, cheaper agent)." if event == "PostToolUse" else
                ". Tell the user in one line, in their language, with the number, at the start of your reply, and propose what to do.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                                 "additionalContext": "SPEND WATCH: " + " | ".join(said) + tail}}))


def selftest():
    # Runs a copy of this script in a temporary folder, as the hook does: fake hook data on stdin.
    root = tempfile.mkdtemp(prefix="spend_watch_test_")
    ok = True

    def check(name, cond):
        nonlocal ok
        ok = ok and cond
        print(f"{'ok  ' if cond else 'FAIL'} {name}")

    try:
        os.makedirs(os.path.join(root, "hooks"))
        script = os.path.join(root, "hooks", "spend_watch.py")
        shutil.copy(os.path.abspath(__file__), script)
        transcript = os.path.join(root, "projects", "session.jsonl")
        subagents = os.path.join(root, "projects", "session", "subagents")
        os.makedirs(subagents)
        open(transcript, "w").close()
        count = [0]

        def add(agent, sizes, first=""):
            with open(os.path.join(subagents, f"agent-{agent}.jsonl"), "a", encoding="utf-8") as fh:
                if first:
                    fh.write(json.dumps({"type": "user", "message": {"content": first}}, separators=(",", ":")) + "\n")
                for size in sizes:
                    count[0] += 1
                    fh.write(json.dumps({"type": "assistant", "message": {"id": f"m{count[0]}", "model": "test-model",
                                         "usage": {"input_tokens": size, "output_tokens": 1}}}, separators=(",", ":")) + "\n")

        def line(fh, entry):
            fh.write(json.dumps(entry, separators=(",", ":")) + "\n")

        def boundary(pre, sidechain=False, trigger="auto"):
            return {"type": "system", "subtype": "compact_boundary", "isSidechain": sidechain,
                    "compactMetadata": {"trigger": trigger, "preTokens": pre}}

        def main_add(*entries):
            with open(transcript, "a", encoding="utf-8") as fh:
                for entry in entries:
                    if isinstance(entry, int):
                        count[0] += 1
                        entry = {"type": "assistant", "message": {"id": f"m{count[0]}", "model": "test-model",
                                                                  "usage": {"input_tokens": entry, "output_tokens": 1}}}
                    line(fh, entry)

        def run(agent, sizes, env_value=None, first="", event="PostToolUse"):
            if agent:
                add(agent, sizes, first)
            env = {k: v for k, v in os.environ.items()
                   if k not in ("CLAUDE_PLUGIN_ROOT", "QUOTA_KEEPER_AGENT_CONTEXT", "QUOTA_KEEPER_MAIN_CONTEXT",
                                "QUOTA_KEEPER_POINT")}
            env["CLAUDE_CONFIG_DIR"] = os.path.join(root, "config")
            if env_value is not None:
                env["QUOTA_KEEPER_AGENT_CONTEXT"] = env_value
            data = {"hook_event_name": event, "session_id": "session", "transcript_path": transcript}
            if agent:
                data["agent_id"] = agent
            res = subprocess.run([sys.executable, script], input=json.dumps(data).encode(), capture_output=True,
                                 env=env, timeout=60)
            if res.returncode or not res.stdout.strip():
                return ""
            return json.loads(res.stdout)["hookSpecificOutput"]["additionalContext"]

        check("agent at 100k: no warning", run("a1", [100_000]) == "")
        said = run("a1", [260_000])
        check("agent at 260k: finish the item and return", "Finish the item" in said and "summary now" not in said)
        check("same level again: no repeat", run("a1", [270_000]) == "")
        check("agent at 360k: return now", "summary now" in run("a1", [360_000]))
        check("variable 120000,170000: warns at 130k", "Finish the item" in run("b1", [130_000], "120000,170000"))
        check("variable 120000,170000: return now at 180k", "summary now" in run("b1", [180_000], "120000,170000"))
        check("bad variable keeps the default (no warning at 130k)", run("c1", [130_000], "abc") == "")
        check("249 calls: no loop reminder", run("d1", [10_000] * 249) == "")
        said = run("d1", [10_000])
        check("250 calls: loop reminder only", "not an order to stop" in said and "Finish the item" not in said)
        check("test mark, 2 calls: nothing", run("t1", [1_000] * 2, first="SPEND-WATCH-TEST list files") == "")
        check("test mark, 3 calls: first warning", "Finish the item" in run("t1", [1_000]))
        check("test mark, 4 calls: loop reminder", "not an order to stop" in run("t1", [1_000]))
        check("test mark, 5 calls: return now", "summary now" in run("t1", [1_000]))
        check("main conversation, small: silent", run("", [], event="UserPromptSubmit") == "")

        def main_run(*entries):
            main_add(*entries)
            return run("", [], event="UserPromptSubmit")

        main_add(100_000)
        check("main at 160k: silent", main_run(160_000) == "")
        said = main_run(175_000)
        check("main at 175k: save the handoff", "handoff file NOW" in said and "re-read" not in said)
        check("main at 190k: no repeat", main_run(190_000) == "")
        quote = {"type": "user", "message": {"content": 'a message that quotes "compact_boundary" and "system"'}}
        check("a message quoting compact_boundary is not a summary", "summarized" not in main_run(quote, 195_000))
        said = main_run(boundary(205_000), 110_000)
        check("true compact_boundary: re-read the handoff", "summary 1" in said and "re-read the handoff" in said)
        check("after the summary, at 110k: no handoff warning yet", "handoff file NOW" not in said)
        check("handoff warning rearms after the summary", "handoff file NOW" in main_run(172_000))
        check("summary at 205k: no sentinel", "compaction point has moved" not in said)
        said = main_run(boundary(150_000), 105_000)
        check("summary below 170k: sentinel", "compaction point has moved" in said and "summary 2" in said)
        said = main_run(boundary(90_000, trigger="manual"), 100_000)
        check("manual /compact below 170k: no sentinel", "compaction point has moved" not in said)
        check("3rd summary: switch sessions", "summarized 3 times" in said)
        said = main_run(410_000)
        check("410k with no summary: ceiling", "with no automatic summary" in said and "summarized 3 times" not in said)
        check("sidechain compact_boundary in the main file: not counted", "summary 4" not in
              main_run(boundary(500_000, sidechain=True), 120_000))
        with open(os.path.join(subagents, "agent-s1.jsonl"), "a", encoding="utf-8") as fh:
            line(fh, boundary(380_000, sidechain=True))
        said = main_run(121_000)
        check("agent summarized: sentinel", "agent agent-s1 was summarized" in said and "~380k" in said)
        check("agent sentinel: no repeat", "agent-s1" not in main_run(122_000))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("ALL OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--test"]:
        sys.exit(selftest())
    main()
