# Upstream synchronization

## Version identity

`upstream.lock` is tracked JSON containing `steam_app_id` and `steam_build_id`
strings. The source game/depot determines version identity; local file contents
are not used to guess a version.

Sync reads `appmanifest_1782120.acf` from the game directory or its ancestors.
Standalone depots require an explicit verified Build ID that agrees with any
detected manifest. Older builds are rejected. Equal builds are accepted only
when their official inputs match existing vanilla byte for byte. Missing local
vanilla can be restored at the locked or a newer build. Without GAME_DIR,
existing vanilla can be initialized with a verified ID or resynchronized at its
locked build, but cannot be relabeled as newer.

## Scope and recovery

Sync imports official CSVs, language configuration, fonts, and the version lock.
It never writes patch files, worksheets, or opinions. Existing
languages are inspected against staged official inputs; removed languages are
retained with a notice. A newly official translation for a fill produces a stale
notice, not a migration to fix. Translation quality does not block adopting new
official data, so changed placeholders remain available to worksheet editing.

Official inputs are validated in a staging directory before replacing vanilla.
Vanilla and the lock are replaced with rollback backups; the lock is written last.
A rollback failure retains recovery files and reports their location. This is a
single-writer operation, not crash-transactional.

## Visibility

Status reports maintained languages and local worksheets, including missing text
and fixed/filled/stale counts. After an official update, existing worksheets remain
untouched. Their source, vanilla, and context columns are checked against the new
official inputs; stale worksheets must be regenerated before saving.
Generating work also leaves stored patch roles unchanged. Only explicitly saving a
complete worksheet confirms the new differences and classification.

The [translation data reference](translation-data.md) describes worksheet integrity
and patch states. Agent procedures are in the
[translation skill](../.agents/skills/translate/SKILL.md).
