# Publishing

File releases publish the [built package](build-installation.md); page metadata
synchronization updates localized Workshop titles, descriptions, and shared tags.
These operations remain separate.

## Steam requirements

The signed-in Steam desktop client supplies authentication through the installed
game's `steam_api64.dll`. Both Workshop file releases and page metadata synchronization
require 64-bit Windows Python, `GAME_DIR`, and the optional dependencies in
`requirements.txt`. No separate command-line client, credentials, or VDF is needed.

## File releases

The release target selects GitHub by default or Steam Workshop explicitly.
Workshop publishing builds the package, queries the existing item to check ownership,
and calls `StartItemUpdate`, `SetItemContent`, and `SubmitItemUpdate` with the
content directory and nightly change note. No title, description, tags, preview,
or visibility setters are called. The game uploader sends local metadata and can
therefore overwrite web edits; use it only for initial creation.

The asynchronous result must report success for the expected item ID without requiring a Workshop
agreement. File submissions wait up to 30 minutes; a timeout does not prove failure,
so remote state must be checked before retrying. App ID, existing item ID, tags,
and localized title/description pairs are centralized in `metadata/steam.yaml`.
Missing, invalid, or zero IDs stop publication; a local mod installation is not
required. See the [Steamworks item update API](https://partner.steamgames.com/doc/api/ISteamUGC#SetItemContent).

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
