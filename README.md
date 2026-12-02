# zero-sievert-better-translation

Community translation mods for ZERO Sievert, focused on filling missing translations.

Requires Python 3.9+ and [just](https://github.com/casey/just); no third-party Python packages.
Copy `.env.example` to `.env`, set `TARGET_LANG` (default: `chinese_simplified`),
and set `GAME_DIR` to your ZERO Sievert installation directory.
If official language files are already available under `vanilla/`, `GAME_DIR` is
only needed for synchronization or installation.

```sh
just sync       # Import or update official files; rejects older Steam builds
just build      # Build the language mod with configured font choices under dist/<lang>/
just install    # Build and copy the mod into the game
just --list     # Show available commands
```

`upstream.lock` records the adopted Steam build. Run `just sync` again after a game
update. For standalone depot downloads without a Steam appmanifest, use
`just sync <verified-build-id>` with `GAME_DIR` pointing at the depot directory.

Build and install require `translation/<lang>/config.json` with a nonempty `name`.
The smallest configuration is `{"name": "My translation"}`; it uses the official font.
Optional `fonts.pixel` and `fonts.sans` entries contain `name` and an HTTPS download
`url`. Multi-font ZIPs also require `file`, the exact internal font path with `/`
separators. Direct TTF/OTF downloads must omit `file`.

Pixel and Sans choices are bundled in one mod. Without `fonts.pixel`, the official
font is used; without `fonts.sans`, only the default language entry is registered.
Fonts/licenses are cached in ignored `work/fonts/` and reused offline; configured
downloads do not silently fall back. Enable the mod and select `<official language> · Pixel`
or `<official language> · Sans` in the language settings. Build/install report a
missing mod configuration; synchronization, translation, and review do not require it.

The mod files (`meta.ini`, `init.script`, CSV, fonts, and licenses) sit directly under
`dist/<lang>/`, ready to package or copy into a mod directory.

Installation consolidates the old separate Sans mod when it has our `.zsbt-managed`
marker. Unowned folders are retained.

Translations are maintained in `translation/<lang>/fix.csv` (official translation fixes)
and `translation/<lang>/fill.csv` (translations missing from the official files).
Official game files and generated outputs are not tracked in Git.

For translation work, see the [translation skill](.agents/skills/translate/SKILL.md).
For implementation details, see the [architecture reference](docs/architecture.md).
