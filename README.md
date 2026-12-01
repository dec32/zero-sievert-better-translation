# zero-sievert-better-translation

Multilingual translation mods for ZERO Sievert.

Requires Python 3.12+ and just. Copy `.env.example` to `.env` and set `TARGET_LANG` and `GAME_DIR`.

```sh
just init       # Initialize the selected language
just build      # Build dist/<lang>/
just install    # Build and install the mod
just --list     # Show all commands
```

Enable the mod and select its language in the game settings.

See the [translation skill](.agents/skills/translate/SKILL.md) for the agent workflow.
