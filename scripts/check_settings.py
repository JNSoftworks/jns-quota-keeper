"""Check that Claude Code's settings.json is valid JSON with no repeated keys.

Part of JN's Quota Keeper, token-saving tactics by Jaber Felippe Neto (JN Softworks).
Copyright (c) 2026 Jaber Felippe Neto (JN Softworks). SPDX-License-Identifier: MIT (full text in the guide's LICENSE.md).

Usage:
    python check_settings.py [path]     (default: settings.json in the config folder)
    python check_settings.py --test     (self-test)

The config folder is CLAUDE_CONFIG_DIR if that variable is set, otherwise ~/.claude.

A repeated key (two "hooks" or two "env" blocks) is valid JSON, but only the last one counts,
so the hooks or settings in the first one silently stop working.

It also warns when CLAUDE_AUTOCOMPACT_PCT_OVERRIDE is below 50: on Claude Code 2.1.308 or newer, with the
1-million window, the percentage applies to a 400k compaction window, so 25 summarizes the main
conversation at ~100k, almost at every step.
"""

import json
import os
import shutil
import sys
import tempfile


def no_repeats(pairs):
    keys = [k for k, _ in pairs]
    repeated = sorted({k for k in keys if keys.count(k) > 1})
    if repeated:
        raise ValueError(f"repeated key {', '.join(repeated)}: only the last one counts; merge them into one")
    return dict(pairs)


def compaction_warning(settings):
    env = settings.get("env") if isinstance(settings, dict) else None
    value = env.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE") if isinstance(env, dict) else None
    try:
        pct = float(value)
    except (TypeError, ValueError):
        return ""
    if 0 < pct < 50:
        return (f"warning: CLAUDE_AUTOCOMPACT_PCT_OVERRIDE is {value}: on Claude Code 2.1.308 or newer, with the "
                f"1-million window, the main conversation will be summarized at ~{int(4000 * pct) // 1000}k, almost "
                "at every step; use 50")
    return ""


def check(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            settings = json.load(fh, object_pairs_hook=no_repeats)
    except FileNotFoundError:
        print(f"not found: {path} (nothing to check)")
        return 0
    except ValueError as e:
        print(f"PROBLEM in {path}: {e}")
        return 1
    print(f"ok: {path}")
    warning = compaction_warning(settings)
    if warning:
        print(warning)
    return 0


def selftest():
    root = tempfile.mkdtemp(prefix="check_settings_test_")
    ok = True

    def case(name, text, code, warns):
        nonlocal ok
        path = os.path.join(root, "settings.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        with open(os.devnull, "w") as quiet:
            out, sys.stdout = sys.stdout, quiet
            try:
                got = check(path)
            finally:
                sys.stdout = out
        with open(path, encoding="utf-8") as fh:
            warned = bool(compaction_warning(json.load(fh))) if got == 0 else False
        good = got == code and warned == warns
        ok = ok and good
        print(f"{'ok  ' if good else 'FAIL'} {name}")

    try:
        case("valid file", '{"env": {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "50"}}', 0, False)
        case("repeated key", '{"env": {}, "env": {}}', 1, False)
        case("compaction at 25: warns", '{"env": {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "25"}}', 0, True)
        case("no compaction key: no warning", '{"env": {"OTHER": "1"}}', 0, False)
        case("text that is not a number: no warning", '{"env": {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "x"}}', 0, False)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("ALL OK" if ok else "FAILED")
    return 0 if ok else 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    if sys.argv[1:2] == ["--test"]:
        return selftest()
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return check(sys.argv[1] if len(sys.argv) > 1 else os.path.join(base, "settings.json"))


if __name__ == "__main__":
    sys.exit(main())
