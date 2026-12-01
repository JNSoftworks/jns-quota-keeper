"""Setup nudge: a Claude Code SessionStart hook (matcher "startup") that, for the plugin's first week, reminds the person
once a day that only the basic part of JN's Quota Keeper is on and offers the full setup.

Part of JN's Quota Keeper, token-saving tactics by Jaber Felippe Neto (JN Softworks).
Copyright (c) 2026 Jaber Felippe Neto (JN Softworks). SPDX-License-Identifier: MIT (full text in the guide's LICENSE.md).

It only acts when it runs from the plugin. At most once a day and only during the 7 days after the first time it runs,
it shows a one-line message and asks Claude to offer, after answering the person's first message, three choices:
start the setup, remind later, or stop reminding. It stops for good when the setup finishes (--done), when the person
says stop (--stop), after the 7 days, or when the CLAUDE.md in the config folder already has a "Quota Keeper" section.
State lives in <config folder>/quota_keeper/setup_nudge.json. No network. On any error it prints nothing.

Usage: python setup_nudge.py [--stop | --later <days> | --done | --status | --test]
With no argument it reads the hook data from stdin.
"""

import datetime as dt
import json
import os
import shutil
import sys
import tempfile

DAYS = 7
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
HERE = os.path.dirname(os.path.abspath(__file__))


def state_file():
    return os.path.join(CONFIG, "quota_keeper", "setup_nudge.json")


def plugin_mode():
    try:
        me = os.path.normcase(os.path.realpath(__file__))
        for root in (os.path.join(CONFIG, "plugins"), os.environ.get("CLAUDE_PLUGIN_ROOT") or ""):
            if root and me.startswith(os.path.normcase(os.path.realpath(root)).rstrip(os.sep) + os.sep):
                return True
    except Exception:
        pass
    return False


def load():
    try:
        with open(state_file(), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save(state):
    os.makedirs(os.path.dirname(state_file()), exist_ok=True)
    with open(state_file(), "w", encoding="utf-8") as fh:
        json.dump(state, fh)


def rules_present():
    try:
        with open(os.path.join(CONFIG, "CLAUDE.md"), encoding="utf-8", errors="replace") as fh:
            return "quota keeper" in fh.read().lower()
    except Exception:
        return False


def command(arg):
    runner = os.path.join(HERE, "run.sh").replace("\\", "/")
    return f'sh "{runner}" setup_nudge.py {arg}'


def decide(state, today):
    """Returns (message or None, new state)."""
    state = dict(state)
    if state.get("done") or state.get("stopped"):
        return None, state
    if rules_present():
        state["done"] = True
        return None, state
    first = state.setdefault("first", today.isoformat())
    if (today - dt.date.fromisoformat(first)).days >= DAYS:
        return None, state
    if state.get("last") == today.isoformat() or state.get("snooze_until", "") > today.isoformat():
        return None, state
    state["last"] = today.isoformat()
    return "nudge", state


def output(event):
    user_line = ("JN's Quota Keeper: only the basic part is on. Run /jns-quota-keeper:setup for the rest "
                 "(CLAUDE.md rules, handoffs, optional hooks). This reminder shows once a day for a week.")
    context = (
        "JN's Quota Keeper plugin, setup reminder (shown once a day during its first week). "
        "Do NOT interrupt the person's task. After you have fully answered their FIRST message in this session, "
        "ask ONE question with AskUserQuestion (in the person's language): \"You are using only the basic part of "
        "JN's Quota Keeper. Set up the rest now?\" with these options: "
        "(1) \"Set up now\": invoke the skill jns-quota-keeper:setup; "
        f"(2) \"Remind me in 3 days\": run `{command('--later 3')}`; "
        f"(3) \"Don't remind me again\": run `{command('--stop')}`. "
        "If the person ignores the question or just keeps working, do nothing: the reminder comes back tomorrow. "
        "Without AskUserQuestion, add one closing line with the same three choices."
    )
    return json.dumps({"systemMessage": user_line,
                       "hookSpecificOutput": {"hookEventName": event, "additionalContext": context}})


def hook():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace") or "{}")
    if not plugin_mode() or data.get("source", "startup") != "startup":
        return
    message, state = decide(load(), dt.date.today())
    save(state)
    if message:
        print(output(data.get("hook_event_name", "SessionStart")))


def cli(args):
    state = load()
    today = dt.date.today()
    if args[0] == "--stop":
        state["stopped"] = True
        save(state)
        print("Setup reminder off. Run /jns-quota-keeper:setup any time.")
    elif args[0] == "--done":
        state["done"] = True
        save(state)
        print("Setup marked as done; no more reminders.")
    elif args[0] == "--later":
        days = int(args[1]) if len(args) > 1 else 1
        state["snooze_until"] = (today + dt.timedelta(days=days)).isoformat()
        save(state)
        print(f"Next reminder on {state['snooze_until']} (if the first week is not over).")
    elif args[0] == "--status":
        print(json.dumps(state))
    elif args[0] == "--test":
        return selftest()
    else:
        print(__doc__)
    return 0


def selftest():
    global CONFIG
    old = CONFIG
    CONFIG = tempfile.mkdtemp(prefix="setup_nudge_test_")
    ok = True

    def check(name, cond):
        nonlocal ok
        ok = ok and cond
        print(f"{'ok  ' if cond else 'FAIL'} {name}")

    d0 = dt.date(2026, 1, 1)
    m, s = decide({}, d0)
    check("first day nudges", m == "nudge" and s["first"] == "2026-01-01")
    m, s = decide(s, d0)
    check("only once a day", m is None)
    m, s = decide(s, d0 + dt.timedelta(days=1))
    check("next day nudges again", m == "nudge")
    s["snooze_until"] = (d0 + dt.timedelta(days=4)).isoformat()
    m, _ = decide(s, d0 + dt.timedelta(days=2))
    check("snooze holds", m is None)
    m, _ = decide(s, d0 + dt.timedelta(days=4))
    check("snooze ends", m == "nudge")
    m, _ = decide(s, d0 + dt.timedelta(days=7))
    check("silent after 7 days", m is None)
    m, _ = decide(dict(s, stopped=True), d0 + dt.timedelta(days=5))
    check("stop silences", m is None)
    m, _ = decide(dict(s, done=True), d0 + dt.timedelta(days=5))
    check("done silences", m is None)
    with open(os.path.join(CONFIG, "CLAUDE.md"), "w", encoding="utf-8") as fh:
        fh.write("## Quota Keeper\n")
    m, s2 = decide({}, d0)
    check("existing CLAUDE.md section counts as done", m is None and s2.get("done"))
    out = json.loads(output("SessionStart"))
    check("output has message and context", "setup" in out["systemMessage"] and "--stop" in out["hookSpecificOutput"]["additionalContext"])
    shutil.rmtree(CONFIG, ignore_errors=True)
    CONFIG = old
    print("ALL OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    try:
        hook()
    except Exception:
        pass
