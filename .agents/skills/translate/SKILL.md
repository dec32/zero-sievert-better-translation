---
name: translate
description: Translate missing ZERO Sievert game text, proofread existing translations, and unify terminology through CSV worksheets.
---

## Open the worksheet

1. Identify the requested language and scope; use `TARGET_LANG` from `.env` when
   no language is specified. Run `just status` to locate missing text, stale fills,
   and existing worksheets. When translating Chinese or Spanish, read
   [language variants](references/language-variants.md) before editing.
   Use existing vanilla inputs; when they are absent or an update is requested,
   follow [upstream updates](#upstream-updates) before generating work.
2. Run `just work <lang>` and open `work/<lang>/work.csv`. Proceed when the complete
   worksheet is available with the intended language's source and official text.

## Edit and compare

Edit `patched` for the final translation and `note` for opinions. Keep the header
and every descriptor; sorting and temporary filtering are fine. Use a CSV-aware
editor or Python's CSV reader/writer so multiline text and quoting survive edits.
For column definitions or patch-format questions, consult
[the data reference](../../../docs/translation-data.md).

For each changed translation:

- Compare English `source`, official `vanilla`, and current `patched` in `context`.
  Use `reference` as supporting evidence. Prefer adequate official text and
  correct meaning or unnatural wording rather than restyling correct sentences.
- Account for quantities, negation, conditions, affected entities, damage direction,
  thresholds, locations, and rewards. Preserve variables, tags, escapes, and line
  breaks; character hints guide concision without sacrificing meaning.
- For names and terminology, find the name entry and every affected use. Resolve
  ambiguous UI meanings from context, game data, or related official entries.
  Keep distinct senses separate, such as Steam Workshop and a base workbench.

Use `note` for evidence, terminology choices, or a specific unresolved question
and the evidence needed. When meaning is uncertain, retain adequate official text
or leave the missing translation unfilled. Opinions attached to differences are
tracked in patches; opinions without a difference remain in the local worksheet.

## Check and save

1. Run `just check <lang>`. Continue when blocking errors are resolved and every
   warning introduced by the edits has been assessed. Model names and pure variable
   formats may legitimately match English. For Traditional Chinese, complete the
   [OpenCC review](references/language-variants.md#traditional-chinese-review)
   across the whole worksheet.
2. Before `just patch <lang>`, account for every new, changed, or removed difference
   and every stale fill that this **complete worksheet** would save. A stale fill
   now has official text: compare the two and choose official, retain ours, or revise.
   Set `patched` to `vanilla` to remove an override; an empty `patched` explicitly
   clears nonempty official text. Retain saved translations outside the task's scope.
3. Run `just patch <lang>`, then `just build`. Finish when the saved differences
   match the intended edits and the all-language build passes. Report changed/supplied
   counts, remaining missing or unresolved text, significant opinions, and validation
   results. If a condition remains unmet, identify the specific blocker.

## Upstream updates

`just sync` imports official data and the forward-only build lock; it preserves
worksheets and patches, including stale fills. For a standalone depot use
`just sync <verified-build-id>`; obtain the ID from the depot's provenance.

Checking and saving compare the worksheet's source, vanilla, and context directly
with current official inputs. When they differ, preserve unsaved edits you need,
then run `just work <lang> --refresh` and reapply those edits against the new text.
Refresh carries opinions forward but replaces unsaved translations with saved patches.
Resume editing once each reapplied change has been compared with the updated source.
