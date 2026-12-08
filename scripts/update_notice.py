"""Update notice: a Claude Code SessionStart hook (matcher "startup") with two jobs.

Part of JN's Quota Keeper, token-saving tactics by Jaber Felippe Neto (JN Softworks).
Copyright (c) 2026 Jaber Felippe Neto (JN Softworks). SPDX-License-Identifier: MIT (full text in the guide's LICENSE.md).

1. Rule-change notice. When the installed Quota Keeper version is newer than the last version the person applied,
   it prints one line asking Claude to offer, after answering the person's first message: apply now, remind me in
   7 days, or skip this version. Nothing changes without the person's yes. At most once a day.
2. Weekly reminder (only if turned on with --weekly on). Once every 7 days it asks Claude to remind the person, in one
   line, to check for Quota Keeper updates. Quota Keeper never checks for updates by itself.

Installed version: "version" in ../.claude-plugin/plugin.json next to this script, or VERSION below (keep both equal).
Applied version: <config folder>/quota_keeper/applied_version.txt (config folder = CLAUDE_CONFIG_DIR or ~/.claude).
Without that file: if other Quota Keeper state exists (the setup reminder marked done, other files in quota_keeper/
or a "Quota Keeper" section in <config folder>/CLAUDE.md), the applied version counts as 1.0.0; otherwise it stays
silent (fresh install). Other state: <config folder>/quota_keeper/update_notice.json.
It reads only those files and settings.json, writes only in quota_keeper/, uses no network. Env
QUOTA_KEEPER_UPDATE_NOTICE=0 turns it off. On any error it prints nothing.

Usage: python update_notice.py [--applied [<version>] | --later [<days>] | --skip | --weekly on|off | --status
                                | --help | --test]
With no argument it reads the hook data from stdin.
"""

import datetime as dt
import json
import os
import shutil
import sys
import tempfile

VERSION = "1.2.0"
DAYS_LATER = 7
DAYS_WEEKLY = 7
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
HERE = os.path.dirname(os.path.abspath(__file__))
OWN = ("update_notice.json", "applied_version.txt")


def state_dir():
    return os.path.join(CONFIG, "quota_keeper")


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
        with open(os.path.join(CONFIG, "settings.json"), encoding="utf-8-sig") as fh:
            return os.path.basename(__file__) in json.dumps(json.load(fh).get("hooks") or {})
    except Exception:
        return False


def parse(version):
    return tuple(int(part) for part in str(version).strip().split("."))


def installed():
    try:
        with open(os.path.join(HERE, os.pardir, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            version = json.load(fh)["version"]
            parse(version)
            return version
    except Exception:
        return VERSION


def load():
    try:
        with open(os.path.join(state_dir(), "update_notice.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save(state):
    os.makedirs(state_dir(), exist_ok=True)
    with open(os.path.join(state_dir(), "update_notice.json"), "w", encoding="utf-8") as fh:
        json.dump(state, fh)


def earlier_install():
    folder = state_dir()
    try:
        with open(os.path.join(folder, "setup_nudge.json"), encoding="utf-8") as fh:
            if json.load(fh).get("done"):
                return True
    except Exception:
        pass
    try:
        if any(name not in OWN + ("setup_nudge.json",) for name in os.listdir(folder)):
            return True
    except Exception:
        pass
    try:
        with open(os.path.join(CONFIG, "CLAUDE.md"), encoding="utf-8", errors="replace") as fh:
            return "## quota keeper" in fh.read().lower()
    except Exception:
        return False


def applied():
    try:
        with open(os.path.join(state_dir(), "applied_version.txt"), encoding="utf-8") as fh:
            version = fh.read().strip()
            parse(version)
            return version
    except Exception:
        return "1.0.0" if earlier_install() else None


def command(arg):
    runner = os.path.join(HERE, "run.sh")
    if os.path.isfile(runner):
        return f'sh "{runner.replace(os.sep, "/")}" update_notice.py {arg}'
    python = "python" if os.name == "nt" else "python3"
    return f'{python} "{os.path.abspath(__file__).replace(os.sep, "/")}" {arg}'


def guide_hint():
    if plugin_mode():
        root = os.path.normpath(os.path.join(HERE, os.pardir)).replace(os.sep, "/")
        return f"{root}/en/GUIDE.md or {root}/pt/GUIA.md (the person's language)"
    return ("en/GUIDE.md or pt/GUIA.md (the person's language) of the Quota Keeper folder the person downloaded "
            "(ask where it is if you do not know)")


def decide(state, today, have, done):
    """Returns (list of message kinds, new state)."""
    state = dict(state)
    kinds = []
    day = today.isoformat()
    if done and parse(have) > parse(done) and state.get("skipped") != have \
            and state.get("snooze_until", "") <= day and state.get("last_notice") != day:
        state["last_notice"] = day
        kinds.append("rules")
    if state.get("weekly"):
        last = state.get("last_weekly")
        if not last or (today - dt.date.fromisoformat(last)).days >= DAYS_WEEKLY:
            state["last_weekly"] = day
            kinds.append("weekly")
    return kinds, state


def text(kind, have, done):
    if kind == "rules":
        return (f"JN's Quota Keeper {have} has rule changes (the person last applied {done}). Do NOT interrupt the "
                "person's task. After you have fully answered their FIRST message, ask ONE question with "
                "AskUserQuestion, in their language: \"Quota Keeper has new rules. Apply them now?\" with the options "
                "\"Apply now\", \"Remind me in 7 days\" and \"Skip this version\". To apply: read the sections "
                f"\"Update <version>\" / \"Atualização <version>\" for every version after {done} up to {have}, in "
                f"order, in {guide_hint()}, and follow them (nothing changes without the person's yes); "
                f"when done, run `{command('--applied')}`. Remind later: run `{command('--later')}`. "
                f"Skip: run `{command('--skip')}`. If the person ignores the question, do nothing: it comes back "
                "tomorrow. Without AskUserQuestion, add one closing line with the same three choices.")
    return ("JN's Quota Keeper weekly reminder (the person turned it on). At the END of your reply to the person's "
            "first message, add ONE line, in their language, reminding them to check for Quota Keeper updates "
            "(Quota Keeper does not check by itself). Plugin route: `claude plugin marketplace update "
            "jns-quota-keeper` and then `claude plugin update jns-quota-keeper@jns-quota-keeper`. Manual route: "
            "download the new ZIP from https://github.com/JNSoftworks/jns-quota-keeper (or `git pull`) and say "
            "\"Read <path>/START_HERE.md and follow it\". To turn this reminder off: "
            f"`{command('--weekly off')}`.")


def hook():
    if os.environ.get("QUOTA_KEEPER_UPDATE_NOTICE") == "0":
        return
    if os.environ.get("QUOTA_KEEPER_RELAY") or os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk"):
        return
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace") or "{}")
    if data.get("source", "startup") != "startup" or (plugin_mode() and duplicate_hook()):
        return
    have, done = installed(), applied()
    state = load()
    kinds, new = decide(state, dt.date.today(), have, done)
    if new != state:
        save(new)
    if kinds:
        sys.stdout.reconfigure(encoding="utf-8")
        print("\n".join(text(kind, have, done) for kind in kinds))


def cli(args):
    state = load()
    today = dt.date.today()
    if args[0] in ("-h", "--help"):
        print(__doc__)
    elif args[0] == "--applied":
        version = args[1] if len(args) > 1 else installed()
        parse(version)
        os.makedirs(state_dir(), exist_ok=True)
        with open(os.path.join(state_dir(), "applied_version.txt"), "w", encoding="utf-8") as fh:
            fh.write(version + "\n")
        for key in ("snooze_until", "skipped"):
            state.pop(key, None)
        save(state)
        print(f"Quota Keeper {version} recorded as applied.")
    elif args[0] == "--later":
        days = int(args[1]) if len(args) > 1 else DAYS_LATER
        state["snooze_until"] = (today + dt.timedelta(days=days)).isoformat()
        save(state)
        print(f"Next notice about the new rules on {state['snooze_until']}.")
    elif args[0] == "--skip":
        state["skipped"] = installed()
        save(state)
        print(f"Version {state['skipped']} skipped; the next version will be offered.")
    elif args[0] == "--weekly" and len(args) > 1 and args[1] in ("on", "off"):
        state["weekly"] = args[1] == "on"
        if state["weekly"]:
            state["last_weekly"] = today.isoformat()
        save(state)
        print("Weekly update reminder " + ("on: the first one comes in 7 days." if state["weekly"] else "off."))
    elif args[0] == "--status":
        print(json.dumps({"installed": installed(), "applied": applied(), **state}))
    elif args[0] == "--test":
        return selftest()
    else:
        print(__doc__)
        return 1
    return 0


def selftest():
    global CONFIG
    old = CONFIG
    CONFIG = tempfile.mkdtemp(prefix="update_notice_test_")
    ok = True

    def check(name, cond):
        nonlocal ok
        ok = ok and cond
        print(f"{'ok  ' if cond else 'FAIL'} {name}")

    d0 = dt.date(2026, 1, 1)
    check("fresh install: applied unknown", applied() is None)
    os.makedirs(state_dir())
    with open(os.path.join(state_dir(), "setup_nudge.json"), "w", encoding="utf-8") as fh:
        json.dump({"first": "2026-01-01"}, fh)
    check("setup reminder not done is not an earlier install", applied() is None)
    kinds, _ = decide({}, d0, "1.2.0", None)
    check("fresh install stays silent", kinds == [])
    with open(os.path.join(state_dir(), "daily_asked.txt"), "w", encoding="utf-8") as fh:
        fh.write("2025-12-31")
    check("other state counts as 1.0.0", applied() == "1.0.0")
    os.remove(os.path.join(state_dir(), "daily_asked.txt"))
    with open(os.path.join(CONFIG, "CLAUDE.md"), "w", encoding="utf-8") as fh:
        fh.write("## Quota Keeper (x)\n")
    check("CLAUDE.md section counts as 1.0.0", applied() == "1.0.0")
    kinds, s = decide({}, d0, "1.2.0", "1.0.0")
    check("newer version notifies", kinds == ["rules"])
    kinds, s = decide(s, d0, "1.2.0", "1.0.0")
    check("only once a day", kinds == [])
    kinds, _ = decide(s, d0 + dt.timedelta(days=1), "1.2.0", "1.0.0")
    check("next day again", kinds == ["rules"])
    kinds, _ = decide({}, d0, "1.2.0", "1.2.0")
    check("same version silent", kinds == [])
    kinds, _ = decide({}, d0, "1.10.0", "1.9.0")
    check("compares numbers, not text", kinds == ["rules"])
    kinds, _ = decide({"snooze_until": "2026-01-08"}, d0, "1.2.0", "1.0.0")
    check("snooze holds", kinds == [])
    kinds, _ = decide({"snooze_until": "2026-01-08"}, dt.date(2026, 1, 8), "1.2.0", "1.0.0")
    check("snooze ends", kinds == ["rules"])
    kinds, _ = decide({"skipped": "1.2.0"}, d0, "1.2.0", "1.0.0")
    check("skipped version silent", kinds == [])
    kinds, _ = decide({"skipped": "1.2.0"}, d0, "1.3.0", "1.0.0")
    check("next version after a skip notifies", kinds == ["rules"])
    cli(["--weekly", "on"])
    check("--weekly on starts the count today", load().get("last_weekly") == dt.date.today().isoformat())
    s = dict(load(), last_weekly=d0.isoformat())
    kinds, _ = decide(s, d0 + dt.timedelta(days=6), "1.2.0", "1.2.0")
    check("weekly not before 7 days", kinds == [])
    kinds, s = decide(s, d0 + dt.timedelta(days=7), "1.2.0", "1.2.0")
    check("weekly after 7 days", kinds == ["weekly"])
    kinds, _ = decide(s, d0 + dt.timedelta(days=8), "1.2.0", "1.2.0")
    check("weekly once a week", kinds == [])
    cli(["--weekly", "off"])
    kinds, _ = decide(dict(load(), last_weekly=d0.isoformat()), d0 + dt.timedelta(days=30), "1.2.0", "1.2.0")
    check("weekly off silent", kinds == [])
    cli(["--later"])
    check("--later stores a date", load().get("snooze_until", "") > dt.date.today().isoformat())
    cli(["--applied"])
    check("--applied records the installed version", applied() == installed() and "snooze_until" not in load())
    check("installed version is valid and equals VERSION", len(parse(installed())) == 3 and installed() == VERSION)
    check("rules text names the guide sections and commands",
          all(s in text("rules", "1.2.0", "1.0.0") for s in ("Update <version>", "--applied", "--later", "--skip")))
    check("weekly text names both routes",
          all(s in text("weekly", "1.2.0", "1.2.0") for s in ("plugin update", "START_HERE.md", "--weekly off")))
    shutil.rmtree(CONFIG, ignore_errors=True)
    CONFIG = old
    print("ALL OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1:
        try:
            sys.exit(cli(sys.argv[1:]))
        except ValueError:
            print(__doc__)
            sys.exit(1)
    try:
        hook()
    except Exception:
        pass
