# zero-sievert-better-translation

Community translation mods for ZERO Sievert, focused on filling missing translations.

Requires Python 3.9+ and [just](https://github.com/casey/just); no third-party Python packages.
Copy `.env.example` to `.env`, set `TARGET_LANG` (default: `chinese_simplified`),
and set `GAME_DIR` to your ZERO Sievert installation directory.
If official language files are already available under `vanilla/`, `GAME_DIR` is
only needed for synchronization or installation.

```sh
just sync       # Import or update official files; rejects older Steam builds
just build      # Build dist/better-trans/ and dist/better-trans.zip
just install    # Build and copy the mod into the game
just --list     # Show available commands
```

`upstream.lock` records the adopted Steam build. Run `just sync` again after a game
update. For standalone depot downloads without a Steam appmanifest, use
`just sync <verified-build-id>` with `GAME_DIR` pointing at the depot directory.

Build and install combine all maintained languages under `patch/` into one Workshop mod
named **Better Trans**. `TARGET_LANG` selects translation/review work, not build contents.
No mod configuration file is required. The package uses each language's official
`silver.ttf` and original size/offset settings, with no custom font downloads.

The release directory and ZIP contain `INSTALL.md` beside `mods/BetterTrans/`.
The mod files (`meta.ini`, `init.script`, language CSVs, official fonts, and icon) sit
directly under `mods/BetterTrans/`, without per-language subfolders. Identical
same-named fonts are shared; different files with the same name are kept separately.
`just install` installs the package in `<GAME_DIR>/mods/BetterTrans/`. Enable it and
reselect the official language to reload its text; the mod replaces that entry without
adding a new language option.
If you previously installed separate `ZSBT_<lang>` mods, disable those old mods.
For manual installation, see [INSTALL.md](INSTALL.md).

Translations are maintained in `patch/<lang>/fix.csv` (official translation fixes)
and `patch/<lang>/fill.csv` (translations missing from the official files).
Official game files and generated outputs are not tracked in Git.

For translation work, see the [translation skill](.agents/skills/translate/SKILL.md).
For implementation details, see the [architecture reference](docs/architecture.md).
