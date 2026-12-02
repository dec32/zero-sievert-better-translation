# zero-sievert-better-translation

Community translation mods for ZERO Sievert, focused on filling missing translations.

Requires Python 3.12+ and [just](https://github.com/casey/just).
Copy `.env.example` to `.env`, set `TARGET_LANG` (default: `chinese_simplified`),
and set `GAME_DIR` to your ZERO Sievert installation directory.
If official language files are already available under `vanilla/`, `GAME_DIR` is
only needed for installation.

```sh
just init       # Import official files and initialize translation inputs
just build      # Build the language mod under dist/<lang>/
just install    # Build and copy the mod into the game
just --list     # Show available commands
```

Enable the mod and select its language in the game's settings.

Translations are maintained in `translation/<lang>/fix.csv` (official translation fixes)
and `translation/<lang>/fill.csv` (translations missing from the official files).
Official game files and generated outputs are not tracked in Git.

For translation work, see the [translation skill](.agents/skills/translate/SKILL.md).
For implementation details, see the [architecture reference](docs/architecture.md).
