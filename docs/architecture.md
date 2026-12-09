# Translation tooling architecture

The tools keep original game data, editable mod sources under `patch/<lang>/`, and generated
artifacts separate. Translation processing uses only the Python standard library;
build additionally uses `resvg-py` to render `asset/icon.svg` into the packaged PNG.
[Publishing](publishing.md) uses Python's standard library, including `tomllib`,
and the installed game's Steamworks SDK.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `script/cli.py` | Parse commands, load configuration, dispatch operations, and present build/check results. |
| [`script/workflow.py`](translation-data.md) | Select and group tasks, present update progress, and apply fix/fill batches. |
| [`script/upstream.py`](upstream-sync.md) | Import official data, enforce forward Steam build versions, and reconcile existing language inputs. |
| [`script/review.py`](translation-data.md#persistent-review-state) | Export temporary review batches and validate/save persistent content-bound decisions. |
| [`script/build.py`](build-installation.md) | Package all maintained translations in one BetterTrans Workshop mod and install it with official font settings. |
| [`script/localization.py`](translation-data.md) | Read and validate translation inputs, merge fix/fill entries, validate text, and save reports. |
| [`script/release.py`](publishing.md#file-releases) | Publish files to GitHub or Steamworks without changing Workshop page text. |
| [`script/steam_metadata.py`](publishing.md#steam-page-metadata) | Validate the shared Steam TOML configuration and synchronize localized page text through Steamworks. |

Workflow and build both depend on localization; neither depends on the other.
A `Project` value carries the repository root, target language, optional game path,
and mod language name. Shared processing returns data without printing. Saving
validation artifacts is separate from presenting results in the CLI.

## Data boundaries

- `vanilla/` holds imported official game data; `upstream.lock` records the adopted build.
- `patch/<lang>/` holds editable translations and persistent review decisions tracked in Git.
- `work/` holds temporary batches and reports.
- `dist/` holds generated packages; installation copies the mod into the game directory.
- `metadata/` holds game and Workshop publication metadata.

Agent translation procedures and command examples are maintained in the
[translation skill](../.agents/skills/translate/SKILL.md).
