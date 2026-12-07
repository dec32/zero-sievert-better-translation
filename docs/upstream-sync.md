# Upstream synchronization

## Version identity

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

## Reconciliation and recovery

Official CSVs, language config, and configured fonts are validated in a staging directory.
All existing translation languages plus TARGET_LANG are reconciled against staged data;
removed languages are retained with a notice. Review records are reordered but their
hashes/decisions are never silently refreshed. Replacement of vanilla, translation files,
and lock uses backups with rollback on I/O failure. A rollback failure retains recovery
files and reports their location. This is a single-writer operation, not crash-transactional.
The lock is written last. Sync does not require old translations to pass quality checks,
so new placeholders or source changes remain available to the ordinary review workflow.

## Status and review visibility

Ordinary CLI commands report locked build, stale/pending/deferred counts and removed
entries; reports also list reclassified and obsolete override Descriptors. Review progress
is advisory: malformed review records produce a notice without blocking independent
translation/check/build commands. Review commands still validate those records strictly.
`status` works before synchronization or when local vanilla is missing, reporting the
need for sync without requiring a language catalog first. Read commands do not
require a separate update-preparation command or rewrite inputs during reads. A successful
build is not a declaration that stale reviews or missing translations have been resolved.
