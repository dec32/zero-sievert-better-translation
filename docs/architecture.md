# Translation tooling architecture

The tools keep original game data, editable translation inputs, and generated
artifacts separate. The CLI has no third-party Python dependencies.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `script/cli.py` | Parse commands, load configuration, dispatch operations, and present build/check results. |
| `script/workflow.py` | Initialize translation inputs, select and group tasks, apply patch batches, and preview regex effects. |
| `script/review.py` | Export temporary review batches and validate/save persistent content-bound decisions. |
| `script/build.py` | Produce complete language mods and install them into managed game folders. |
| `script/localization.py` | Read and validate translation inputs, expand glossary references, merge patches, apply regex, validate text, and save reports. |

Workflow and build both depend on localization; neither depends on the other.
A `Project` value carries the repository root, target language, optional game path,
and mod language name. Shared processing returns data without printing. Saving
validation artifacts is separate from presenting results in the CLI.

## Data and rendering

Official CSVs under `vanilla/languages/` contain
`Number,Descriptor,Context,CharLimit,Text`. Editable `translation/<lang>/patch.csv`
contains only `Descriptor,Text`. Rendering preserves official row order and metadata,
merges patches by Descriptor, expands glossary references, and then applies ordered
Python regex rules from `regex.csv` to Text.

A patch row with empty Text explicitly clears the official text. Removing a patch
row restores the official text. An absent `glossary.csv` means no defined terms;
references to undefined terms are errors. Glossary entries use `Key,Text`, may
reference other terms, and are checked for cycles. Doubled braces escape literal
braces in patch and glossary text.

Missing tasks are derived from empty official Text and empty or absent expanded
patch Text. Exportable tasks additionally require nonempty English source. Task
selection does not run regex or quality checks, so defects in regex rules do not
block selecting translation work.

Batch application validates the complete proposed patch, retains unrelated entries,
and writes in official order. It uses a temporary file in the patch directory and
an atomic replacement; validation or replacement failures preserve the old patch.
It does not implement coordination between concurrent writers.

## Validation and reports

Patch text is compared with English source. Existing official differences in
placeholders, numbers, or line breaks are ignored when those features are preserved
by the patch. Regex output is compared with the text before regex, so applying a
terminology fix does not revive unrelated differences inherited from official text.
Placeholder/tag errors block writes and builds; other findings are warnings.

English source is required for task export and grouping. Validation and build can
operate without it, explicitly reporting that English comparisons were skipped.

Validation writes `issues.csv`, `regex-changes.csv`, and `report.json` under
`work/<lang>/`. Regex preview shows each rule's affected Descriptors, before/after
text, and match counts. Identity replacements are excluded. Before/after pairs
represent individual steps in the ordered rule pipeline.

## Persistent review state

Review is separate from missing-translation tasks and does not change build inputs.
`translation/<lang>/review.csv` stores `Descriptor,Status,Hash,Note`; absent entries are pending.
Recorded states are `accepted`, `fixed`, and `deferred`. A 12-character SHA-256 prefix
of the JSON-encoded English/current-final-text pair binds each decision to the text
actually inspected. Changes in source, patch expansion, or regex output make the
record stale. Context-only changes do not invalidate a decision. Removed Descriptors
are retained and reported separately. State is tracked in Git alongside translation fixes
so review progress survives moving machines. Writes are single-writer; concurrent changes
must be reconciled through Git. Temporary batches remain under ignored `work/<lang>/`.

Decision import validates all rows before atomically replacing the state file. It
rejects stale hashes, unknown entries, invalid states, unsupported fixed decisions,
and accepted/fixed decisions with blocking errors. Blank statuses are left unrecorded.
Review export includes both official and final text, previous decisions, constraints,
and resolved glossary definitions. It never marks tasks automatically. Export refuses
to overwrite decision templates containing unrecorded results. Custom JSON output paths
allow separate batches, with the same-stem CSV holding their decisions; the authoritative
`review.csv` path is protected from use as an export target.

## Build and installation

Build validates inputs before writing mod artifacts under `dist/<lang>/`. The game
CSV is copied byte for byte when rendering produces no changes; otherwise it is
written with official metadata and rendered Text. Font and mod metadata files are
packaged alongside it. Installation builds first and copies artifacts into the
game's `Mods/ZSBT_<lang>/` directory, refusing to overwrite an existing folder without
the `.zsbt-managed` marker.

Agent procedures and command examples are maintained in the
[translation skill](../.agents/skills/translate/SKILL.md).
