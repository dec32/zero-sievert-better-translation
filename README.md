# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

[English](README.md) ·
[日本語](docs/README/README.ja.md) ·
[한국어](docs/README/README.ko.md) ·
[简体中文](docs/README/README.zh-CN.md) ·
[繁體中文](docs/README/README.zh-TW.md)

Community translation mods for ZERO Sievert.

Better Trans fills missing translations and improves existing translations.
The release package contains all maintained languages in one mod.

## Install

Download `better-trans.zip` from the
[nightly release](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly).
One package includes Simplified Chinese, Traditional Chinese, Japanese and Korean.
Python and just are not needed to install the release package.

1. Close ZERO Sievert and extract `better-trans.zip`.
2. Open the game installation folder. In Steam, use **Manage → Browse local files**.
3. Copy the extracted `mods` folder into the game folder, alongside `ZERO Sievert.exe`.
   If a `mods` folder already exists, merge the folders.
4. Start the game and enable the mod whose name begins with **Better Trans** in the mod settings.
5. In the language settings, select or reselect **中文（简体）**, **中文（繁体）**,
   **日本語** or **한국어** to reload the text.

To update, close the game and replace `mods/BetterTrans/` with the folder from the
new package. Reselect your language after enabling, disabling or updating the mod.
To uninstall, switch to an official language such as English, close the game,
and delete `mods/BetterTrans/`.

## Contributing

Report missing or incorrect translations through
[Issues](https://github.com/dec32/zero-sievert-better-translation/issues).

If you want to work on translations, see the instructions for your language.
The repository also provides an
[LLM translation workflow](.agents/skills/translate/SKILL.md).
