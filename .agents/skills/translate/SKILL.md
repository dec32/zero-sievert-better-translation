---
name: translate
description: Translate and review ZERO Sievert text in this project.
---

Read `TARGET_LANG` from `.env` and status and notes from `translation/<lang>/progress.csv`.
Run `just init` to initialize files and sync review progress.
Run `just next 20 <prefix>` and read `work/<lang>/next.json` for source, official text, final text, context, terms, and feedback.
Copy official rows into `translation/<lang>/<lang>.csv` and edit `Text`; keep pending and custom translations.
Remove a row to restore its official translation.
Preserve the five official columns, identifiers, game placeholders, escapes, and encoding.
Write natural, consistent translations using the source and context.
Define terms in `glossary.csv` as `Key,Text` and reference them as `{Key}`; use `{{` and `}}` for literal braces.
Define batch fixes in `regex.csv` as `Pattern,Replacement`; inspect `work/<lang>/regex-changes.csv` after applying them.
Run `just check` and read `work/<lang>/issues.csv`; resolve errors and assess warnings against the game context.
Use `just mark <descriptor> draft` after translation and `reviewed` after a separate review of final text.
Use `todo`, `draft`, and `reviewed`; set affected entries to `draft` when changing translations, terms, or regex.
Keep per-entry status, decisions, and notes in `progress.csv`.
Write notes in the target language.
Run `just build` and report unresolved entries, checks, and next steps.
