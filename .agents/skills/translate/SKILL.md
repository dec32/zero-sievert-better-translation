---
name: translate
description: Supply missing ZERO Sievert translations and review existing text when requested.
---

Use `TARGET_LANG` from `.env` (default: `chinese_simplified`). Start with `just status`.
By default, supply missing translations; systematically review official text only when
requested. Use existing `vanilla/`; run `just sync` if inputs are absent or an update is
requested, with `GAME_DIR` pointing at the game. Standalone depots without a Steam
manifest need `just sync <verified-build-id>`; never guess the version.

## Translation judgment

- Compare each English/current pair and its context. Check quantities, conditions,
  affected entities, damage direction, thresholds, locations, and rewards, not just fluency.
- For UI labels, confirm what the field represents; a literal English word alone may
  not establish its meaning. Consult game data or other official languages when useful.
- Find corresponding name entries and related uses before naming items, people, factions,
  or skills. Inspect every affected context when changing terminology; explain its scope
  and evidence rather than forcing a global substitution.
- Preserve variables, tags, escapes, and intended line breaks. Save complete, natural
  translations; do not copy English seeds or unchanged official text into overrides.
- Do not restyle correct text. If evidence is insufficient, record a specific deferred
  question and the evidence needed, rather than inventing a meaning or marking it accepted.

## Supply missing translations

1. Run `just groups` to choose a related group, then `just next 20 npc.bark.bandit.`
   (replace the example prefix). Read `work/<lang>/next.json` for source and constraints,
   including English `SourceContext` and target-language official `Context`.
2. Write `work/<lang>/batch.csv` with `Descriptor,Text`, using Python's CSV writer.
3. Run `just apply work/<lang>/batch.csv`, then `just check`. Resolve blocking errors
   and assess warnings introduced by the edits. Repeat with the next batch.

`apply` routes text to `patch/<lang>/fix.csv` for official translation corrections
or `fill.csv` for official gaps. Revising our own supplied text still belongs in fill.
Remove an override row to restore official text; empty Text explicitly clears it.
Keep temporary batches/reports under `work/` and persistent results under `patch/`.

## Review existing translations

Run `just review-status`, then `just review 30 item.` for a related group. Read
`work/<lang>/review-next.json` and inspect every source/current pair. Stale records are
selected first. Use `just review 30 item. deferred` to revisit unresolved questions.

Fill `work/<lang>/review-decisions.csv` (`Descriptor,Status,Hash,Note`):

| Status | When to use | Note |
| --- | --- | --- |
| `deferred` | Evidence is insufficient | Question and missing evidence, required |
| `fixed` | A confirmed problem has been corrected | Original problem and correction evidence, required |
| `accepted` | Inspected text needs no change | Must be exactly empty |

Leave uninspected statuses blank. Write notes in the target language; avoid generic
remarks. Accepted records indicate agent inspection, not human approval.
Record unchanged/deferred decisions with `just review-record work/<lang>/review-decisions.csv`.

Apply corrections through the same batch workflow. Before recording fixed decisions,
re-export corrected entries to a separate batch and inspect the final text:

```sh
# Use python instead of python3 on Windows; repeat --descriptor for multiple entries.
python3 script/cli.py review next --state all --descriptor inventory.info.melee --output work/<lang>/corrected.json
```

Fill fixed decisions in the resulting `corrected.csv`, using its new hashes, then run
`just review-record work/<lang>/corrected.csv`. Never refresh hashes without inspection.
Use separate `--output` paths to keep batches distinct. Re-exporting backs up unrecorded
batches under `review-history/` beside the decision CSV; no matching tasks leaves them untouched.
Persistent decisions are saved in `patch/<lang>/review.csv`.

## Updates and completion

After sync, continue with the same commands: supply new missing text and review stale
entries. Compare changed official translations with our overrides; remove overrides if
new official text is preferable or identical. Inspect removed entries before deleting
saved translations/reviews; do not assume similar Descriptors identify the same content.

Run `just check` and `just build` at completion. Build combines all maintained languages
into `dist/better-trans/mods/BetterTrans/`, independent of TARGET_LANG. Build bundles
one shared official `silver.ttf` from `vanilla/languages/english/`, preserving each
language's official sizes, offsets, and line heights. This works for both manual
installation and direct loading from Steam's Workshop cache.
The release directory and `dist/better-trans.zip` contain `mods/BetterTrans/`.
Build preserves official language IDs; Chinese menu names are `中文（简体）` and
`中文（繁體）`. Traditional Chinese also registers when the game ships its CSV
without a catalog entry. Other languages retain official display names.
After installation, select or reselect the desired language to reload potentially cached text.
A successful build alone does not finish
an update: resolve missing translations and stale reviews, or explain specific blockers.
Report supplied/corrected counts, remaining work, deferred issues, and validation results.
Keep translation and review changes together; include `upstream.lock` when sync changed it.
Follow CONTRIBUTING.md for commits. Tool internals are documented in docs/architecture.md.

## Published Workshop updates

Keep Steam page titles, descriptions, and the shared `tags` list in `metadata/steam.yaml`, alongside the
app and published item IDs. Game metadata comes from `metadata/meta.ini`, copied
unchanged during build, independently of the Steam YAML. The game's Upload button sends that local metadata and
can overwrite web edits; use it only for initial creation.

`just release` or `just release github` publishes the rolling GitHub release.
For Workshop file updates, install optional dependencies with
`python -m pip install -r requirements.txt`, set `GAME_DIR` in `.env`, and sign in
to the Steam desktop client with the account that owns the published item.
Run `just release steam`. File publication and metadata synchronization share the
installed game's Steamworks DLL and require 64-bit Windows Python. Authentication
comes from the desktop client; no separate login name or password is configured.

Workshop release builds the package, checks ownership, and uploads its content
folder through Steamworks. `metadata/steam.yaml` identifies the existing item
independently of the local installation. Missing, invalid, or zero IDs stop the
operation. Never create another item to update an existing publication. Success
requires a successful asynchronous result for that exact ID. Uploads wait up to
30 minutes; after a timeout, check remote state before retrying because Steam may
still complete the request. Never add title, description, preview, tags, or
visibility setters when only publishing translation files.

For page metadata, edit `metadata/steam.yaml` and run `just push-meta` to synchronize
all titles, descriptions, and tags. There are no action, field, or language
arguments. The YAML is the source of truth; copy any later web edits back into it
before pushing. An explicit `tags: []` clears remote tags when pushed. Steam can
return English fallback text for an untranslated language; do not treat a returned
fallback as proof that a translation was stored for that language.
Sync requires the signed-in Steam desktop client and the game's SDK DLL (currently
64-bit Windows Python). Push backs up remote
text, skips matches, and verifies changed languages by reading them back. It never
uploads translation files or changes preview or visibility. `just push-meta` is
the explicit operation that changes page text and tags; file releases remain separate.
