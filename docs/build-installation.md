# Build and installation

## Build dependencies

Install the SVG renderer and OpenCC with the Python interpreter used by `just`:

```sh
python3 -m pip install -r requirements.txt
```

Use `python` instead of `python3` on Windows. An activated virtual environment is
supported. Only builds need the renderer. Checking or saving Traditional Chinese
and building a package containing it require [OpenCC](translation-data.md#validation-and-build).

## Language catalog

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

## Package output and fonts

Every language is inspected before output is staged. Any blocking
translation error preserves the previous package. One package is
written to `dist/better-trans/mods/BetterTrans/`, with all CSVs and one shared official font at its root.
Build creates `dist/better-trans.zip` with the same contents, without an enclosing release directory.
The tree and ZIP are staged before either replaces the previous output.
Build renders the authoritative `asset/icon.svg` into a 1024×1024 `icon.png` inside
the staged mod using `resvg-py`. The SVG contains its lettering as geometry, so no
system fonts or game artwork extraction are needed during build. The generated PNG
is included in both the mod directory and ZIP; no PNG source is kept under `asset/`.
A rendering failure preserves the previous package and ZIP. All contents of `dist/`
are ignored build artifacts.
Unmodified CSVs are copied byte for byte; modified ones use official metadata and final
Text. Every language references the package-local `silver.ttf`, copied unchanged
from `vanilla/languages/english/silver.ttf`. `LanguageCreate` prefixes the font path
with the mod directory and requires the resulting file to exist. Local mods load
from `<GAME_DIR>/Mods/<mod>/`, while subscribed mods load directly from Steam's
Workshop content directory recorded in `installed_mods.json`. A path relative to
the game directory therefore cannot serve both installation modes. Bundling one
shared official font keeps the package portable without machine-specific paths.
Each language's original sizes, offsets, and line heights are retained.

## Game metadata

The tracked `metadata/meta.ini` is authoritative for generated game metadata and
currently specifies `version=nightly`. Build does not rewrite its values or formatting.
The game description is English and remains on one physical line: this game's INI reader
preserves literal `\n` rather than decoding it, and truncates quoted and unquoted
values at physical line breaks. Unicode line separators survive reading but do not
create line breaks in the game's text renderer. Metadata must remain readable by
the game; multiline release notes are maintained separately on GitHub.

## Language registration

Each maintained language registers its language ID and `display_name`, replacing an
existing language record or adding `中文（繁體）` when absent upstream. LanguageCreate checks only the
mod language registry for duplicates before writing to the shared language table, so
two mods registering the same ID conflict. The current language text can remain cached;
reselect the official language after enabling or disabling the mod. init.script contains all
registrations, with spaced arguments, one offset per line, and JSON-escaped strings.

## Real gun names

For each language with [optional names](translation-data.md#optional-real-gun-names),
the build writes two `Descriptor,Text` files under the language ID. `guns.csv`
contains real names and `guns_original.csv` restores the same keys from the
formatted base translation. Both omit translator notes.

After registering languages, `init.script` uses the Mod API 5 title screen button
and stores the choice under `real_gun_names` with FileDataWrite. The default is
off. Turning it on or off loads the matching files for all supported languages
with LanguageAddStrings. The game reapplies these rows on language changes.
The language_changed callback refreshes the button label. Older API versions
skip the button. Mods that overwrite the same descriptors can affect the result.

## Installation and recovery

`just install` builds once and installs the mod folder into both runtime locations:

- `<GAME_DIR>/mods/BetterTrans/`
- `<GAME_DIR>/vm/mods/BetterTrans/`

Both copies are staged before either installation is replaced. This lets either
game runtime load the same translations. No ownership marker is required.
When an installation already has game-written values in the `meta.ini` section
`[leave blank]`, installation preserves that section, including `workshop_id` and
`author_id`, separately for each location. This keeps later uploads attached to
the existing Workshop item.
Build output and the release ZIP retain an empty section; a publisher's local
Workshop identity is never copied into distributed metadata.
See [publishing](publishing.md) for file releases and localized Workshop page text.

`just uninstall` removes `BetterTrans` from both locations without rebuilding or
requiring translation inputs. Missing installations are skipped, so the command
can be repeated. Steam subscriptions and other mods are unaffected. `GAME_DIR`
must name an existing directory; mod paths resolving outside it are rejected.

Old per-language ZSBT folders are left alone;
users should disable them when adopting the combined mod. Recoverable I/O failures roll
back and failed recovery preserves backups. Operations are single-writer, not
crash-transactional.
