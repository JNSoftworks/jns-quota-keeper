---
name: setup
description: Finish the JN's Quota Keeper setup after installing the plugin: CLAUDE.md rules, settings and optional boxes that a plugin cannot install. Use when the person says "set up quota keeper", "configure quota keeper", "finish the quota keeper install", or in Portuguese "configurar o quota keeper", "terminar a instalação do quota keeper".
---

# Quota Keeper setup (plugin route)

The plugin already wires some hooks. This skill does the rest, with the same question boxes as the manual guide.

1. Ask the language first. Use AskUserQuestion with exactly this one question: `Choose your language / Escolha o idioma` (header `Language`), options `English` and `Português`. Without AskUserQuestion, ask in one line and wait.
2. English: read `${CLAUDE_PLUGIN_ROOT}/en/GUIDE.md` only. Português: read `${CLAUDE_PLUGIN_ROOT}/pt/GUIA.md` only. Do not read the other one. Follow the guide from the top, changing nothing before its question boxes, with these differences:
   - Do NOT copy `spend_watch.py`, `agent_limit.py`, `handoff_reminder.py`, `copy_lock.py`, `spare_allow.py`, `daily_report.py` or `update_notice.py` into `<config folder>/hooks`, and do NOT add their entries to `settings.json`: the plugin already registers them.
   - Where a box offers one of those hooks: for `spend_watch`, `agent_limit` and `handoff_reminder`, tell the person it is already on. For Box 8's `Updates` question: the new-version notice is already on; "Yes" runs `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" update_notice.py --weekly on`; "Only the new-version notice" runs it with `--weekly off`; "No" runs `--weekly off` and offers `QUOTA_KEEPER_UPDATE_NOTICE` = `"0"` under `"env"` to turn the notice off too. For the opt-in ones, offer to set an env var in `settings.json` under `"env"` (merge, never overwrite): `QUOTA_KEEPER_COPY_LOCK` = `"1"` (copy lock), `QUOTA_KEEPER_SPARE_ALLOW` = `"1"` (spare hook; it still needs `<config folder>/spares.txt`), `QUOTA_KEEPER_DAILY_REPORT` = `"1"` (daily report reminder). Say what each does and its risk, as the box says.
   - The scripts the guide copies into `<config folder>/tools` (`usage_report.py`, `measure_point.py`, `session_relay.py`, `daily_report.py`, `check_settings.py`) can be run straight from `${CLAUDE_PLUGIN_ROOT}/scripts/` instead of being copied, unless the person wants them to survive uninstalling the plugin (then copy them as the guide says).
   - The measured "1%" value goes into `settings.json` under `"env"` as `QUOTA_KEEPER_POINT` (a number of weighted tokens), not into `spend_watch.py`. The same goes for the agent size warnings: `QUOTA_KEEPER_AGENT_CONTEXT` (Box 8, step 2), never an edit of the script, which a plugin update overwrites.
   - Everything else (CLAUDE.md rules, settings, templates, the other boxes) goes as the guide says, including the backup in Box 1 and the "undo" notes.
   - If the person's CLAUDE.md already has a `## Quota Keeper` section, this is an update: run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" update_notice.py --status` and read `applied` (null = 1.0.0). Do, in order, the guide's "Update X" / "Atualização X" sections for every version after that one, and stop there unless the person asks for the full setup.
3. Use `python` on Windows and `python3` on Mac and Linux when running the scripts by hand.
4. At the end (the person finished the boxes they wanted, even if they declined some, or the update sections), stop the daily setup reminder and record the applied version: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" setup_nudge.py --done` and `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" update_notice.py --applied`. If they stop halfway, leave it on: it comes back tomorrow, only during the plugin's first week.
