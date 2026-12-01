---
name: translate
description: Translate and review ZERO Sievert text in this project.
---

Read `TARGET_LANG` from `.env` and status and notes from `translation/<lang>/progress.csv`.
Run `just init` to import official files, seed untranslated entries with English, and sync progress.
Run `just next` for 20 tasks or `just next 10 npc.bark.` for a smaller batch by Descriptor prefix.
Read `work/<lang>/next.json` for English, official text, overrides, final text, context, terms, and feedback.
Match `Descriptor` against `vanilla/languages/english/english.csv` when reading additional source text.

Copy official target-language rows into `translation/<lang>/<lang>.csv` and edit `Text`.
Keep pending and custom translations; remove a row to restore its official text. An empty Text overrides it with an empty string.
Preserve `Number,Descriptor,Context,CharLimit,Text`, game placeholders, escapes, and encoding.
Write natural, consistent translations using the source and context.
Define terms in `glossary.csv` as `Key,Text`; reference them as `{Key}` and use `{{` and `}}` for literal braces.
Define batch fixes in `regex.csv` as `Pattern,Replacement`; use Python regex and `\g<1>` for replacement groups.
Build merges by Descriptor, expands terms, then applies regex rules in order to final Text.

Keep `progress.csv` as `Descriptor,Status,Note`, with notes and decisions in the target language.
Use `todo` for pending translation, `draft` for text awaiting review, and `reviewed` for completed review.
Set affected entries to `draft` when changing translations, terms, or regex.
Run `just mark <descriptor> draft` after translation and `just mark <descriptor> reviewed` after a separate review of final text.

Run `just check`; resolve placeholder/tag errors and assess warnings about English seeds, numbers, length, line breaks, and inherited official problems.
Inspect `work/<lang>/issues.csv` for findings, `regex-changes.csv` for per-rule before/after text, and `report.json` for counts.
Use `just status` to summarize progress. Keep translation inputs and progress in Git; keep generated reports under `work/`.
Run `just build` and report unresolved entries, checks, and next steps.
Include font licenses and attribution when preparing releases.
