# Translation tooling architecture

The tools keep original game data, editable mod sources under `mods/<lang>/`, and generated
artifacts separate. All commands, including font configuration/downloads, use only the
Python standard library.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `script/cli.py` | Parse commands, load configuration, dispatch operations, and present build/check results. |
| `script/workflow.py` | Select and group tasks, present update progress, and apply fix/fill batches. |
| `script/upstream.py` | Import official data, enforce forward Steam build versions, and reconcile existing language inputs. |
| `script/review.py` | Export temporary review batches and validate/save persistent content-bound decisions. |
| `script/fonts.py` | Validate font profiles, download/cache resources, select explicit archive members, and retain licenses. |
| `script/build.py` | Require per-language mod metadata, package font choices in one mod, and install managed language mods. |
| `script/localization.py` | Read and validate translation inputs, merge fix/fill entries, validate text, and save reports. |

Workflow and build both depend on localization; neither depends on the other.
A `Project` value carries the repository root, target language, optional game path,
and mod language name. Shared processing returns data without printing. Saving
validation artifacts is separate from presenting results in the CLI.

## Data and rendering

Official CSVs under `vanilla/languages/` contain
`Number,Descriptor,Context,CharLimit,Text`. Editable `mods/<lang>/fix.csv`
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
`mods/<lang>/review.csv` stores `Descriptor,Status,Hash,Note`; absent entries are pending.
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

Build requires `mods/<lang>/config.json` with a nonempty single-line `name`, used
verbatim as the mod display name. The optional `fonts` object contains `pixel` and
`sans` entries with `name`, HTTPS `url`, and optional `file` for an exact ZIP member path.
Missing/null pixel uses the official font; missing/null sans omits that language entry.
`{"name": "My translation"}` is sufficient. Missing files, names, duplicate/unknown keys,
malformed profiles, and invalid downloads are errors. There is no fallback mod name or
legacy font.json loading. Only build/install require this file; sync, status, check,
translation, and review commands do not parse it.

Each language produces one package directly at `dist/<lang>/` without a nested mod-ID
directory. Pixel and Sans
registrations share one language CSV. It is copied byte for byte when rendering produces
no changes, otherwise written with official metadata and rendered Text. Fonts are stored
as `fonts/pixel.ttf|otf` and optionally `fonts/sans.ttf|otf`; licenses are grouped by
font variant. The configured mod name has no effect on installation directories or IDs.

Fonts may be direct static TTF/OTF files or ZIP archives. `file` selects an exact relative
TTF/OTF path in the ZIP using `/` separators; it is required for multi-font ZIPs and must
be omitted for direct font downloads. A sole font may be selected without `file`. No
language/filename heuristic is used. Missing, duplicate, or ambiguous selections are
rejected. ZIP paths are never extracted wholesale. Bundled OFL
and LICENSE files are copied into each package. For direct fonts, licenses are sought
beside the source and at the repository root for raw GitHub URLs. If no license is found,
use an official archive containing it. FONT.txt records font name and source URL.

Downloads use standard HTTPS/proxy environment settings. A cache keyed by locale,
source URL, and ZIP member selection lives in ignored `work/fonts/`; complete cached resources are reused offline.
The internal identity digest is a cache identifier, not a content checksum. No integrity hash,
font binary, or font lock is stored in Git. Fixed-release URLs are recommended. Font
headers are checked, but glyph coverage and game rendering are not established by that
check. Font sizes and offsets currently inherit official language settings; visual tuning
requires in-game verification.

Game language labels use official `display_name` plus ` · Pixel` or ` · Sans`,
independent of the configured mod name. The mod directory is
`ZSBT_<lang>`; language IDs are `<lang>_modded_pixel` and optionally `<lang>_modded_sans`.
Generated init.script uses spaced arguments, one offset per line, and blank lines between
font registrations; string arguments remain JSON-escaped.

All font resources and the package are prepared before replacing the previous language's
build output, removing stale built packages. Installation checks `.zsbt-managed`, stages
a complete replacement, and uses rollback on I/O failure. A previously separate managed
`ZSBT_<lang>_sans` installation is removed in the same operation; unowned legacy directories
are retained with a notice. Failed recovery preserves backups and reports their location.
Unrelated mods are untouched. Replacements are single-writer operations, not transactional
across process crashes.

Agent procedures and command examples are maintained in the
[translation skill](../.agents/skills/translate/SKILL.md).
