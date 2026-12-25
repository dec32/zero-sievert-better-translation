# Translation tooling architecture

The tools keep original game data, editable mod sources under `patch/<lang>/`, and generated
artifacts separate. Traditional Chinese validation uses OpenCC. Build also uses
`resvg-py` to render `asset/icon.svg` into the packaged PNG.
[Publishing](publishing.md) uses Python's standard library, including `tomllib`,
and the installed game's Steamworks SDK.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `script/cli.py` | Parse commands, load configuration, dispatch operations, and present build/check results. |
| [`script/workflow.py`](translation-data.md) | Generate complete worksheets, check them against official data, and save clean patches. |
| [`script/upstream.py`](upstream-sync.md) | Import official data and its forward-only build lock without modifying work or patches. |
| [`script/build.py`](build-installation.md) | Package all maintained translations in one BetterTrans Workshop mod and install it with official font settings. |
| [`script/localization.py`](translation-data.md) | Read and validate translation inputs, merge base translations and validate optional gun names, and validate text. |
| [`script/release.py`](publishing.md#file-releases) | Publish files to GitHub or Steamworks without changing Workshop page text. |
| [`script/steam_metadata.py`](publishing.md#steam-page-metadata) | Validate the shared Steam TOML configuration and synchronize localized page text through Steamworks. |

Workflow and build both depend on localization; neither depends on the other.
A `Project` value carries the repository root, target language, optional game path,
and mod language name. Shared processing returns data and validation issues without printing; the CLI
presents the results.

## Data boundaries

- `vanilla/` holds imported official game data; `upstream.lock` records the adopted build.
- `patch/<lang>/` holds clean translation differences and their opinions tracked in Git.
- `work/<lang>/work.csv` is the complete editable worksheet; validation prints to the console.
- `dist/` holds generated packages; installation copies the mod into the game directory.
- `metadata/` holds game and Workshop publication metadata.

Agent translation procedures and command examples are maintained in the
[translation skill](../.agents/skills/translate/SKILL.md).
