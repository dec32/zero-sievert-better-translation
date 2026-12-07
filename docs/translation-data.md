# Translation data and review state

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

## Task selection and batch writes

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
