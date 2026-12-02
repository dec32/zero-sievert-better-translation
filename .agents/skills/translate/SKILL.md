---
name: translate
description: Supply missing ZERO Sievert translations in this project.
---

Read `TARGET_LANG` from `.env` (defaults to `chinese_simplified`).
Use imported `vanilla/` files; `GAME_DIR` is needed only for game imports or installation.
Run `just init` if translation inputs are absent; existing files are preserved.
Focus on supplying missing translations. Treat existing official translations as correct;
no review or status tracking is required.

Run `just status` for counts and `just groups` for missing translations grouped by the
first three Descriptor segments. Use `just groups 4 npc.bark.` for finer groups.
Choose a related group to keep tone consistent, then run `just next 20 npc.bark.bandit.`.
Read `work/<lang>/next.json` for English source, context, character limits, patch text,
and resolved glossary terms. `next` only exports tasks and does not run quality checks
or regex rules. Use repeated `--descriptor` flags with `python3 script/cli.py next`
when exact selection is needed.

Tasks have empty official Text, no nonempty expanded patch translation, and nonempty
English source. Saving a translation removes it from subsequent batches.
Write natural, consistent translations using source and context. Preserve game variables,
tags, escapes, and intended line breaks. Metadata comes from official files.
Use optional `translation/<lang>/glossary.csv` as `Key,Text` for preferred terminology;
add established translations there when needed. Reference terms as `{Key}` and use
`{{` and `}}` for literal braces. A missing glossary is empty; undefined references fail.

Prepare a batch under `work/<lang>/batch.csv` with only `Descriptor,Text`; use Python's
CSV writer for reliable quoting. Run `just apply work/<lang>/batch.csv` to insert or
update entries in `translation/<lang>/patch.csv`. Do not copy English seeds or unchanged
official text. `apply` preserves other entries, orders by the official CSV, validates
the complete proposed patch, and replaces it atomically. Errors leave the patch unchanged;
warnings are printed. Remove a patch row to restore official text. Empty Text explicitly
clears it and remains pending when official Text is empty.

Run `just check` after applying a batch. Patch text is compared with English, suppressing
inherited official differences that the patch preserves. Regex changes are compared with
pre-regex text. Fix placeholder/tag errors; assess warnings introduced by our edits.
Unchanged official translations do not need investigation or correction.

Define optional batch fixes in `regex.csv` as `Pattern,Replacement`; use Python regex
and `\g<1>` for replacement groups. Build merges patch entries, expands terms, then
applies regex rules in order. Run `just regex` after changing rules to see counts and
every affected Descriptor with before/after text; use `just regex skill.` to filter.
Identity replacements are excluded. Full details are in `work/<lang>/regex-changes.csv`.

Run `just next` again to continue. Keep translation inputs in Git and generated batches,
tasks, and reports under `work/`. Run `just build` at the end and report supplied and
remaining translations plus validation results. English source is required for task
export; without it, checks/builds explicitly skip English comparisons.
Include font licenses and attribution when preparing releases.
