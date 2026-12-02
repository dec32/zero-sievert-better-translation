---
name: translate
description: Supply missing ZERO Sievert translations and review existing text when requested.
---

Read `TARGET_LANG` from `.env` (defaults to `chinese_simplified`).
Use imported `vanilla/` files; `GAME_DIR` is needed only for game imports or installation.
Run `just init` if translation inputs are absent; existing files are preserved.
By default, focus on supplying missing translations and leave official translations alone.
When review is requested, use the explicit review workflow below; review state does not
affect missing-translation tasks.

Run `just status` for counts and `just groups` for missing translations grouped by the
first three Descriptor segments. Use `just groups 4 npc.bark.` for finer groups.
Choose a related group to keep tone consistent, then run `just next 20 npc.bark.bandit.`.
Read `work/<lang>/next.json` for English source, context, character limits, and patch text.
`next` only exports tasks and does not run quality checks
or regex rules. Use repeated `--descriptor` flags with `python3 script/cli.py next`
when exact selection is needed.

Tasks have empty official Text, no nonempty patch translation, and nonempty
English source. Saving a translation removes it from subsequent batches.
Write natural, consistent translations using source and context. Preserve game variables,
tags, escapes, and intended line breaks. Metadata comes from official files.
Write complete translations directly in fix/fill inputs; braces are literal text, not references.
Before using an existing item, faction, or skill name, find its corresponding name entry
and related uses in current translations. Keep the same concept identifiable in the same
context, without forcing unrelated meanings or grammatical forms to use identical text.
When changing terminology, inspect related entries and explain the evidence and scope.
Persist unresolved mappings in review notes, rather than inventing global substitutions.

Prepare a batch under `work/<lang>/batch.csv` with only `Descriptor,Text`; use Python's
CSV writer for reliable quoting. Run `just apply work/<lang>/batch.csv`. It routes each
entry automatically: `translation/<lang>/fix.csv` corrects nonempty official Text;
`fill.csv` supplies empty or whitespace-only official Text. Both use `Descriptor,Text`.
Classification depends on official text: revising our own supplied translation leaves it
in `fill.csv`. Never put a Descriptor in both files or copy English seeds/unchanged official
text. Old `patch.csv` is rejected, not silently ignored. `apply` retains other entries,
orders each file by the official CSV, and validates the complete proposed translation
before writing. Validation failures leave both files unchanged; replacement I/O errors
roll back completed replacements. Warnings are printed. Remove a fix/fill row to restore
official text. Empty Text explicitly clears it and remains pending when official Text is empty.

Run `just check` after applying a batch. Fix/fill text is compared with English, suppressing
inherited official differences that the translation preserves. Regex changes are compared with
pre-regex text. Fix placeholder/tag errors; assess warnings introduced by our edits.
Outside explicit review work, unchanged official translations do not need investigation.

Define optional batch fixes in `regex.csv` as `Pattern,Replacement`; use Python regex
and `\g<1>` for replacement groups. Build merges fix/fill entries, applies regex rules in order. Run `just regex` after changing rules to see counts and
every affected Descriptor with before/after text; use `just regex skill.` to filter.
Identity replacements are excluded. Full details are in `work/<lang>/regex-changes.csv`.

Run `just next` again to continue. Keep translation inputs in Git and generated batches,
tasks, and reports under `work/`. Run `just build` at the end and report supplied and
remaining translations plus validation results. English source is required for task
export; without it, checks/builds explicitly skip English comparisons.
Include font licenses and attribution when preparing releases.

## Reviewing existing translations

Use `just review-status` to see pending, stale, accepted, fixed, and deferred counts by
Descriptor group. Choose a related group and run `just review 30 item.` (limit and
prefix are optional). Use `just review 30 item. deferred` to revisit unresolved work.
The Python CLI also accepts repeated `--descriptor` flags and `--state all` for exact
selection, including already recorded entries.

Read `work/<lang>/review-next.json`: each task includes English, official translation,
current final text, raw patch, context, character limit, regex effects, previous decision,
and a 12-character `Hash`. Compare meaning,
conditions, quantities, item identity, and naturalness. Use game data to confirm mechanics
when needed. Avoid changing correct text merely to impose a personal style.

Fill `work/<lang>/review-decisions.csv` (`Descriptor,Status,Hash,Note`) with one of:
- `deferred`: unresolved; Note must state the question and evidence/context needed.
- `fixed`: a confirmed issue has been corrected through fix/fill or regex; Note must
  explain the original problem and correction evidence, including related name entries
  when consistency is the reason. This also applies to correcting our own fill text.
- `accepted`: the inspected current text is acceptable; no change is needed. Note must
  be exactly empty. Generic acceptance notes and whitespace are rejected, not discarded.

Leave uninspected rows' Status blank. Nonempty notes should use the target language.
The tool saves `review.csv` in deferred/fixed/accepted order, with official order within
each state. Only fixed/deferred rows carry explanations. Accepted means agent inspection,
not human approval. Do not mark an entire batch accepted without inspecting every
source/current pair.
Apply fixes using the normal patch entry point. Since edits invalidate the exported Hash,
re-export corrected Descriptors with `--state all`, inspect their final text, and use the
new exported hashes for fixed decisions. Never silently refresh a Hash without inspection.
Record decisions with `just review-record work/<lang>/review-decisions.csv`.
Exports refuse to overwrite templates containing unrecorded decisions. For a separate
batch (especially corrected Descriptors), use `--output work/<lang>/review-fixes.json`
with the Python CLI; this writes `review-fixes.json` and `review-fixes.csv` without
overwriting the original batch. Export cannot target the authoritative state file.

The authoritative state is `translation/<lang>/review.csv`; pending entries have no record.
Hash covers English and final rendered Text (including regex). Changed content
is stale and returns to pending selection. Deferred entries are excluded from default
batches. Commit review state alongside the corresponding translation fixes so progress
is available to future agents and other machines. Temporary review batches remain under
`work/` and are ignored by Git. Removed Descriptors retain their records but are reported
separately. Translation fixes and review records belong in language-scoped commits;
mechanism changes use English.
