# Translation tooling architecture

The tools keep original game data, editable mod sources under `patch/<lang>/`, and generated
artifacts separate. Translation and build use only the Python standard library.
Steam publishing and metadata synchronization additionally use PyYAML, declared
in `requirements.txt`; the native metadata API uses the installed game's SDK.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `script/cli.py` | Parse commands, load configuration, dispatch operations, and present build/check results. |
| `script/workflow.py` | Select and group tasks, present update progress, and apply fix/fill batches. |
| `script/upstream.py` | Import official data, enforce forward Steam build versions, and reconcile existing language inputs. |
| `script/review.py` | Export temporary review batches and validate/save persistent content-bound decisions. |
| `script/build.py` | Package all maintained translations in one BetterTrans Workshop mod and install it with official font settings. |
| `script/localization.py` | Read and validate translation inputs, merge fix/fill entries, validate text, and save reports. |
| `script/release.py` | Publish files to GitHub or Steamworks without changing Workshop page text. |
| `script/steam_metadata.py` | Validate the shared Steam YAML configuration and synchronize localized page text through Steamworks. |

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
required: the directory ID is `BetterTrans`. Game metadata (name, description,
version, author, and tags) comes from `metadata/meta.ini`, validated and copied
byte for byte into the package. The shared language loader also recognizes the shipped
`chinese_traditional/chinese_traditional.csv` when omitted from the official catalog,
using Simplified Chinese font layout settings.
An official Traditional Chinese catalog entry takes precedence when present. This
resolved catalog labels Chinese as `中文（简体）` and `中文（繁體）` and is shared
by CLI configuration, sync validation, and build; the
upstream files remain unchanged. Other unavailable maintained languages fail the build
with their language ID rather than silently disappearing from the package.

Every language is inspected and its report saved before output is staged. Any blocking
translation error preserves the previous package. One package is
written to `dist/better-trans/mods/BetterTrans/`, with all CSVs and one shared official font at its root.
Build creates `dist/better-trans.zip` with the same contents, without an enclosing release directory.
The tree and ZIP are staged before either replaces the previous output.
The `asset/icon.png` source artwork is copied unchanged into the mod;
all contents of `dist/` are ignored build artifacts.
Unmodified CSVs are copied byte for byte; modified ones use official metadata and final
Text. Every language references the package-local `silver.ttf`, copied unchanged
from `vanilla/languages/english/silver.ttf`. `LanguageCreate` prefixes the font path
with the mod directory and requires the resulting file to exist. Local mods load
from `<GAME_DIR>/Mods/<mod>/`, while subscribed mods load directly from Steam's
Workshop content directory recorded in `installed_mods.json`. A path relative to
the game directory therefore cannot serve both installation modes. Bundling one
shared official font keeps the package portable without machine-specific paths.
Each language's original sizes, offsets, and line heights are retained.

The tracked `metadata/meta.ini` is authoritative for generated game metadata and
currently specifies `version=nightly`. Build does not rewrite its values or formatting.
The game description is English and remains on one physical line: this game's INI reader
preserves literal `\n` rather than decoding it, and truncates quoted and unquoted
values at physical line breaks. Unicode line separators survive reading but do not
create line breaks in the game's text renderer. Metadata must remain readable by
the game; multiline release notes are maintained separately on GitHub.

Each maintained language registers its language ID and `display_name`, replacing an
existing language record or adding `中文（繁體）` when absent upstream. LanguageCreate checks only the
mod language registry for duplicates before writing to the shared language table, so
two mods registering the same ID conflict. The current language text can remain cached;
reselect the official language after enabling or disabling the mod. init.script contains all
registrations, with spaced arguments, one offset per line, and JSON-escaped strings.

Installation copies only the mod folder to `<GAME_DIR>/mods/BetterTrans/` and stages a
complete replacement of that directory without creating or requiring an ownership marker.
When an installation already has game-written values in the `meta.ini` section
`[leave blank]`, installation preserves that section, including `workshop_id` and
`author_id`. This keeps later uploads attached to the existing Workshop item.
Build output and the release ZIP retain an empty section; a publisher's local
Workshop identity is never copied into distributed metadata.
The game metadata is independent of localized Workshop page text.
Content updates use the same Steamworks client as page metadata synchronization.
The release target selects GitHub by default or Steam Workshop explicitly.
Workshop publishing builds the package, queries the existing item to check ownership,
and calls `StartItemUpdate`, `SetItemContent`, and `SubmitItemUpdate` with the
content directory and nightly change note. No title, description, tags, preview,
or visibility setters are called. The game uploader sends local metadata and can
therefore overwrite web edits; use it only for initial creation.

The signed-in Steam desktop client supplies authentication through the installed
game's `steam_api64.dll`; publishing requires 64-bit Windows Python and `GAME_DIR`.
No separate command-line client, credentials, or VDF is needed. The asynchronous
result must report success for the expected item ID without requiring a Workshop
agreement. File submissions wait up to 30 minutes; a timeout does not prove failure,
so remote state must be checked before retrying. App ID, existing item ID, tags,
and localized title/description pairs are centralized in `metadata/steam.yaml`.
Missing, invalid, or zero IDs stop publication; a local mod installation is not
required. See the [Steamworks item update API](https://partner.steamgames.com/doc/api/ISteamUGC#SetItemContent).
Old per-language ZSBT folders are left alone;
users should disable them when adopting the combined mod. Recoverable I/O failures roll
back and failed recovery preserves backups. Operations are single-writer, not
crash-transactional.

## Steam page metadata

`metadata/steam.yaml` contains `app_id`, `workshop_id`, a shared `tags` list, and a `languages` mapping.
Language keys use Steam API codes (`english`, `schinese`, `tchinese`, `japanese`,
`koreana`), independent of game translation IDs. Each entry has exactly `title`
and `description`; multiline descriptions use YAML literal blocks and retain
Steam BBCode rather than being converted from Markdown. Duplicate keys, unknown
fields, empty text, invalid IDs, and oversized UTF-8 values are rejected before
any remote write. Tags are global to the item, not localized. They must be unique,
nonempty printable strings without commas or surrounding whitespace, each limited
to 255 UTF-8 bytes. An explicit empty list clears tags. Tag order is ignored when
comparing remote and local values. YAML is loaded with a safe loader.

Page metadata synchronization uses the installed game's `steam_api64.dll` and
the signed-in Steam desktop client, currently requiring 64-bit Windows Python.
Language updates set `SetItemUpdateLanguage`, title, and description. Shared tag
updates use a separate `SetItemTags` request and do not touch localized text.
Neither updates content, preview, or visibility. File releases never send page text or tags.
These separate operations prevent routine releases from replacing web edits.

Checking compares local text with uncached language-specific queries. Pulling
backs up the complete YAML configuration before replacing selected language
entries in one atomic write. A returned language may contain Steam's default
English fallback; a successful pull does not prove a translation exists remotely.
Pushing validates all selected entries and checks item ownership before writing,
backs up remote text under `work/steam-metadata/`, skips matching entries, checks
the asynchronous result and item ID, and reads each changed language back. Updates
across languages are sequential rather than transactional; if one fails, earlier
successful updates remain and the error must be resolved before resuming. The
public command is `push-meta`, which treats the YAML as a single document and
synchronizes all configured language text and shared tags. No action, language,
or field selector is exposed at the command line. Read-only comparison and import
helpers are internal rather than additional user-facing commands.

Agent procedures and command examples are maintained in the
[translation skill](../.agents/skills/translate/SKILL.md).
