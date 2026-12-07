# Translation tooling architecture

The tools keep original game data, editable mod sources under `patch/<lang>/`, and generated
artifacts separate. All commands use only the Python standard library.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `script/cli.py` | Parse commands, load configuration, dispatch operations, and present build/check results. |
| `script/workflow.py` | Select and group tasks, present update progress, and apply fix/fill batches. |
| `script/upstream.py` | Import official data, enforce forward Steam build versions, and reconcile existing language inputs. |
| `script/review.py` | Export temporary review batches and validate/save persistent content-bound decisions. |
| `script/build.py` | Package all maintained translations in one Better Trans Workshop mod and install it with official font settings. |
| `script/localization.py` | Read and validate translation inputs, merge fix/fill entries, validate text, and save reports. |

Workflow and build both depend on localization; neither depends on the other.
A `Project` value carries the repository root, target language, optional game path,
and mod language name. Shared processing returns data without printing. Saving
validation artifacts is separate from presenting results in the CLI.

## Data and rendering

Official CSVs under `vanilla/languages/` contain
`Number,Descriptor,Context,CharLimit,Text`. Editable `patch/<lang>/fix.csv`
and `fill.csv` both contain only `Descriptor,Text`. `fix.csv` corrects nonempty official
translations; `fill.csv` supplies translations where official Text is empty or whitespace.
Classification depends solely on official text, including when a supplied translation is
later revised. Duplicate entries across files are rejected. Readers automatically classify
active overrides against current official Text even when stored in the other file, so
upstream additions/removals do not block normal commands. Removed Descriptors are retained
in their existing input file but excluded from rendering/tasks and reported. Incoming
batches still reject unknown Descriptors. Sync and batch writes save active rows in the
current fix/fill classification and official order, followed by retained removed rows.
An old `patch.csv` is rejected explicitly rather than ignored;
its rows must be split using the same official-text criterion.
Rendering preserves official row order and metadata and merges both inputs by Descriptor.
Stored fix/fill text is the final translated text; there is no additional replacement stage.
Bulk terminology corrections are explicit rows checked in their individual contexts.

A row with empty Text explicitly clears the official text. Removing a fix or fill row
restores official text. Translation text is complete and literal; braces
have no template meaning. Existing names and reviewed translations are terminology
references, and unresolved mappings are recorded as deferred review decisions.

Missing tasks are derived from empty official Text and empty or absent
fill Text. Exportable tasks additionally require nonempty English source. Task
selection does not run quality checks, so text validation issues do not block selecting
translation work.

Batch application validates the complete proposed translation, retains unrelated entries,
and routes rows to fix/fill automatically in official order. It stages every changed file
and a backup before replacing files atomically one at a time. Validation and staging
failures leave both files unchanged; an I/O error during replacement rolls back completed
replacements. The pair is not transactional across process crashes. It does not implement
coordination between concurrent writers.

## Validation and reports

Editable translation text is compared with English source. Existing official differences in
placeholders, numbers, or line breaks are ignored when those features are preserved
by the translation. Placeholder/tag errors block writes and builds; other findings are warnings.

English source is required for task export and grouping. Validation and build can
operate without it, explicitly reporting that English comparisons were skipped.

Validation writes `issues.csv` and `report.json` under `work/<lang>/`.
Reports include separate fix/fill counts and remaining missing translations.

## Persistent review state

Review is separate from missing-translation tasks and does not change build inputs.
`patch/<lang>/review.csv` stores `Descriptor,Status,Hash,Note`; absent entries are pending.
Records are saved in `deferred`, `fixed`, `accepted` order, then official entry order within
each state. Removed Descriptors sort after current entries within their state.
`accepted` requires an exactly empty Note; `fixed` requires the problem and correction
evidence; `deferred` requires the unresolved question and missing evidence. Invalid notes
are rejected both when importing decisions and reading saved state. `accepted` means the
agent inspected the current text without finding a need for changes, not human approval.
`fixed` can describe corrections to our own fill text as well as official translations;
it does not determine which translation file holds an entry.
A 12-character SHA-256 prefix
of JSON `["review-v2", English, official target Text, final Text, target Context,
target CharLimit, English Context, English CharLimit]` binds each decision to its
inspection evidence. Any of these fields changing makes the record stale, even when an
override masks an upstream translation change. Build ID alone does not invalidate review.
Stale entries precede pending entries in default batches. Removed Descriptors
are retained and reported separately. State is tracked in Git alongside translation fixes
so review progress survives moving machines. Writes are single-writer; concurrent changes
must be reconciled through Git. Temporary batches remain under ignored `work/<lang>/`.

Decision import validates all rows before atomically replacing the state file. It
rejects stale hashes, unknown entries, invalid states, unsupported fixed decisions,
and accepted/fixed decisions with blocking errors. Blank statuses are left unrecorded.
Review export includes both official and final text, previous decisions, and constraints.
It never marks tasks automatically. An export with no matching tasks reports that fact
and leaves existing batches untouched. Before replacing a batch with unrecorded or
superseded decisions, export copies its decision CSV and existing JSON into a unique
`review-history/` directory beside the CSV, and reports the backup location. This protects
work without blocking exports after a content/hash migration. Custom JSON output paths
allow separate batches, with the same-stem CSV holding their decisions; the authoritative
`review.csv` path is protected from use as an export target.

## Upstream synchronization

`upstream.lock` is tracked JSON with `steam_app_id` and `steam_build_id` strings only.
It replaces the ignored local `vanilla/manifest.json`; there are no file fingerprints,
local paths, or timestamps. Version identity is trusted from the import source, not
inferred from local file contents. Manual replacement of vanilla is readable but cannot
be authenticated against this lock; lock output describes the last synchronized build.

`sync` reads appmanifest_1782120.acf from the game directory or its ancestors. Standalone
depots may use a verified explicit Build ID; it must agree with any detected manifest.
Lower builds are rejected. Equal builds are allowed, but different official files at the
same build are rejected when local vanilla is present (direct byte comparison, no stored
fingerprints). An absent local vanilla may be restored at the locked or a newer build.
With no GAME_DIR, existing vanilla can be initialized from a supplied Build ID or
reconciled at its already locked build; it cannot be relabeled as a newer build.

Official CSVs, language config, and configured fonts are validated in a staging directory.
All existing translation languages plus TARGET_LANG are reconciled against staged data;
removed languages are retained with a notice. Review records are reordered but their
hashes/decisions are never silently refreshed. Replacement of vanilla, translation files,
and lock uses backups with rollback on I/O failure. A rollback failure retains recovery
files and reports their location. This is a single-writer operation, not crash-transactional.
The lock is written last. Sync does not require old translations to pass quality checks,
so new placeholders or source changes remain available to the ordinary review workflow.

Ordinary CLI commands report locked build, stale/pending/deferred counts and removed
entries; reports also list reclassified and obsolete override Descriptors. Review progress
is advisory: malformed review records produce a notice without blocking independent
translation/check/build commands. Review commands still validate those records strictly.
`status` works before synchronization or when local vanilla is missing, reporting the
need for sync without requiring a language catalog first. Read commands do not
require a separate update-preparation command or rewrite inputs during reads. A successful
build is not a declaration that stale reviews or missing translations have been resolved.

## Build and installation

Build and install aggregate all language folders under `patch/` containing fix.csv or
fill.csv, independent of TARGET_LANG. No config.json or language-specific mod metadata is
required: the shared mod name is `Better Trans`, directory ID `BetterTrans`, and author
`dec32`. The shared language loader also recognizes the shipped
`chinese_traditional/chinese_traditional.csv` when omitted from the official catalog,
using Simplified Chinese font layout settings.
An official Traditional Chinese catalog entry takes precedence when present. This
resolved catalog labels Chinese as `中文（简体）` and `中文（繁体）` and is shared
by CLI configuration, sync validation, and build; the
upstream files remain unchanged. Other unavailable maintained languages fail the build
with their language ID rather than silently disappearing from the package.

Every language is inspected and its report saved before output is staged. Any blocking
translation error preserves the previous package. One package is
written to `dist/better-trans/mods/BetterTrans/`, with all CSVs at its root and no bundled fonts.
Build creates `dist/better-trans.zip` with the same contents, without an enclosing release directory.
The tree and ZIP are staged before either replaces the previous output.
Unmodified CSVs are copied byte for byte; modified ones use official metadata and final
Text. Every language references `../../ZS_vanilla/languages/english/silver.ttf` from
the mod directory: `LanguageCreate` prefixes the supplied font path with that directory
and requires the resulting file to exist. The game loads local mods from
`<GAME_DIR>/Mods/<mod>/`; its Workshop installer copies subscribed content there too.
Thus the reference resolves to the game's English font even if the mod folder is renamed.
Build does not require a local font copy; the installed game supplies it at runtime.
Each language's original sizes, offsets, and line heights are retained.

All build, install, and release artifacts use `version=nightly` in `meta.ini`.
The multilingual description remains on one physical line: this game's INI reader
preserves literal `\n` rather than decoding it, and truncates quoted and unquoted
values at physical line breaks. Unicode line separators survive reading but do not
create line breaks in the game's text renderer. Metadata must remain readable by
the game; multiline release notes are maintained separately on GitHub.

Each maintained language registers its language ID and `display_name`, replacing an
existing language record or adding `中文（繁体）` when absent upstream. LanguageCreate checks only the
mod language registry for duplicates before writing to the shared language table, so
two mods registering the same ID conflict. The current language text can remain cached;
reselect the official language after enabling or disabling the mod. init.script contains all
registrations, with spaced arguments, one offset per line, and JSON-escaped strings.

Installation copies only the mod folder to `<GAME_DIR>/mods/BetterTrans/` and stages a
complete replacement of that directory without creating or requiring an ownership marker.
Old per-language ZSBT folders are left alone;
users should disable them when adopting the combined mod. Recoverable I/O failures roll
back and failed recovery preserves backups. Operations are single-writer, not
crash-transactional.

Agent procedures and command examples are maintained in the
[translation skill](../.agents/skills/translate/SKILL.md).
