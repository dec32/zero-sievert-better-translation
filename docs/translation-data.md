# Translation worksheets and patches

## Data boundaries

`vanilla/` contains imported official inputs. Game CSVs retain the format
`Number,Descriptor,Context,CharLimit,Text`; their metadata and row order are
preserved when rendering. `upstream.lock` identifies the adopted Steam build.

`work/<lang>/work.csv` is the complete editable view of vanilla plus saved patches.
It is ignored by Git. Its exact columns are:

```text
descriptor,source,vanilla,reference,patched,context,note
```

`source` is English, `vanilla` is the official target text, and `patched` is the
editable translation, including any saved real gun name. `context` combines target context, differing English
context, and character hints. `note` records the reason for an override. The source, vanilla,
descriptor, and context columns provide the editing context; row ordering is editable.
Reference text is advisory and is ignored when generating patches.

Reference pairs are hardcoded: Simplified/Traditional Chinese and
`spanish_es`/`spanish_latam`. Reference text includes the other variant's saved
patches, matched by descriptor. Missing reference entries and unpaired languages
produce an empty column. Reference text is advisory, never copied automatically.

## Clean saved differences

Tracked `patch/<lang>/fix.csv` and `fill.csv` use `descriptor,text,note`.
Only rows whose patched text differs exactly from vanilla are saved. Nonempty
official text routes a difference to fix; empty/whitespace official text routes it
to fill. Empty patch text explicitly clears nonempty official text. Restoring
official text removes the override.

Each `fix.csv` row requires a `note` explaining the override, including deliberate
clears and fills retained as fixes after an upstream update. Notes are optional
in `fill.csv`. Notes alone create no patch and stay in the worksheet when the
translation matches official text.

Check, patch, build and the local pre-commit hook reject a fix if its trimmed
note lacks a Unicode letter or merely repeats its descriptor or trimmed patch
text. The hook reads the staged files. Reviewers verify that the reason explains
the decision. Generation and sync remain available to repair incomplete data.
There is no independent review state or review CSV.

Stored roles survive upstream changes. A fix with nonempty official text is
`fixed`; a fill with empty official text is `filled`; a fill whose official text
became nonempty is `stale`. Stale fills remain active with warnings until the
complete worksheet is explicitly saved. A fix whose official text becomes empty
is retained but fails saved-patch validation. Neither sync nor reads migrate rows.
Removed descriptors remain in their saved file and are excluded from rendering;
saving the full current worksheet removes those obsolete overrides.

## Optional real gun names

The worksheet uses the same seven columns for all rows. For gun models and
model-specific parts, a change to a translated name goes to the optional
`patch/<lang>/guns.csv` with the same `descriptor,text,note` schema. The note
identifies the mapping. The paired language reference shows its saved real name
when available. `is_gun_name` uses English weapon contexts and specific descriptor
families for parts and item names. Generic equipment and UI labels remain ordinary
translations. Review these families when a game update adds models.

An empty official name needs a default translation first. The first supplied name
becomes a fill. Later changes go to the optional file. Existing base fixes and
fills for those descriptors stay in place. Restoring the official or saved base
text removes the optional name. Optional entries do not count towards coverage.
Checks compare placeholders, line breaks, capacity and caliber with the base.
Model numbers can change. Unknown or unrelated descriptors, missing reasons,
empty names and names identical to the base block the build.

## Worksheet integrity and saving

The workspace consists of `work.csv` alone. Source, vanilla, and context cells are
compared directly with current official inputs; no hashes, sidecar state, or
independent saved-progress records are maintained.

Generation resumes existing work. Explicit regeneration carries opinions for
surviving descriptors and rebuilds patched text from saved patches, replacing
unsaved translation edits. Checking and saving reject missing, extra, or duplicate
rows and source/vanilla/context that no longer match official inputs. References
remain advisory even when the other language changes. Saving explicitly confirms
the complete worksheet as the new patch, including when saved patches changed
since the worksheet was generated.

Saving validates the complete proposed result before replacing any patch file.
All patches are staged with temporary backups. Recoverable I/O failures
roll back all replacements; failed recovery retains backups and reports their paths.
Operations are single-writer and not transactional across process crashes.

## Validation and build

Worksheet checking validates proposed differences without saving them. Builds validate
saved patches and never read editable worksheets. Text checks compare placeholders,
numbers, line breaks, and character hints with English, tolerating existing official
differences when preserved. Placeholder errors block saves/builds; other findings warn.

Traditional Chinese inspection also scans every final `Text`, including unchanged
official entries. OpenCC `s2tw` suggests Taiwan character forms. A second comparison
through `t2s` and `s2tw` recognizes mixed phrases such as `輕松`. It only adds
suggestions at aligned positions where both direct conversions left the original
character unchanged. Placeholders, tags and reviewed expressions in
`TRADITIONAL_PROTECTED` are excluded locally. Other text in the same entry is
still checked. Each flagged descriptor gets one `opencc` warning with comparison
snippets. No conversion is applied to the translation. A missing converter stops
inspection with [installation instructions](build-installation.md#build-dependencies).

Checks print counts and individual issues directly. Check, patch, and build create
no diagnostic files in the workspace. Task procedures and command examples live in the
[translation skill](../.agents/skills/translate/SKILL.md).
