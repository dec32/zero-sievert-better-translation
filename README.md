# zero-sievert-better-translation

Multilingual translation mods for ZERO Sievert. Requires Python 3.12+ and just.

Copy `.env.example` to `.env`; set `TARGET_LANG` to an official language ID and `GAME_DIR` to your Steam game directory.

```sh
just init                  # Import official files and sync progress
just next                  # Export the next 20 tasks
just next 10 npc.bark.      # Select a smaller batch by Descriptor prefix
just check                 # Check final text and export reports
just status                # Summarize progress and issues
just mark <key> draft      # Record a completed draft
just mark <key> reviewed   # Record a separate review
just build                 # Check and build dist/<lang>/
just install               # Rebuild and install into the game
just test                  # Run tests
```

## Files

```text
vanilla/languages/<lang>/        Official sources
translation/<lang>/<lang>.csv   Pending translations and custom overrides; official five columns
translation/<lang>/glossary.csv  Key,Text
translation/<lang>/regex.csv     Pattern,Replacement
translation/<lang>/progress.csv  Descriptor,Status,TextHash,Note
translation/<lang>/progress.md   Batch context and shared decisions
work/<lang>/next.json            Agent tasks with source, context, final text, and feedback
work/<lang>/issues.csv           Quality findings
work/<lang>/regex-changes.csv    Per-rule matches and before/after text
work/<lang>/report.json          Counts and summary
dist/<lang>/                    Built mod
```

Init seeds official gaps with English for translation. Add official rows and edit `Text`; remove a row to use its official text.
Build merges by `Descriptor`, expands `{key}`, then applies Python regex rules in file order to final `Text`.
Use `{{` and `}}` for literal braces and `\g<1>` for regex replacement groups.

## Review

`progress.csv` tracks every official entry. Use these statuses:

- `todo`: needs translation.
- `draft`: awaits review, including inherited official text.
- `needs_changes`: needs correction or renewed review.
- `reviewed`: final text has been reviewed.
- `verified`: reviewed text has been checked in game; record evidence in Note.

Write Note and batch documents in the target language. Use `mark` for reviewed/verified entries so TextHash records the final text. Changes through overrides, terms, or regex invalidate the review. `status`, `check`, and `next` show the effective state; `init` saves it while preserving notes.

Checks block newly introduced placeholder/tag errors. English seeds, number differences, length hints, line breaks, stale reviews, and inherited official problems are reported for assessment. Warnings and a successful build describe technical results; review and in-game verification remain separate steps.

Read `next.json`, translate a small batch, run `check`, inspect the reports, then review and mark entries. Files in `work/` are local reports; commit translation and progress files.

After installing, enable the mod and select its language. Confirm font and translation licenses before publishing.
