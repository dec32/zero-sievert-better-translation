---
name: translate-readmes
description: Maintain translated README files for the project.
---

## README languages

Maintain the language versions as separate final documents:

- `README.md`: English project entry point.
- `docs/README/README.zh-CN.md`: Simplified Chinese README.
- `docs/README/README.zh-TW.md`: Traditional Chinese README.
- `docs/README/README.ja.md`: Japanese README.
- `docs/README/README.ko.md`: Korean README.

The Chinese versions are not generated from each other. Edit the relevant
language version directly. When one Chinese README changes, review the
corresponding sections in the other version and update them manually.

## Chinese wording

Use `ZERO Sievert` as the game's name in every language. Do not translate it as
`零希沃特`; the official game does not provide an official Chinese name.

For the Traditional Chinese README, use Taiwan Chinese vocabulary and technical
writing conventions. Check regional terms, UI wording, punctuation, and natural
word choices such as `品質`, `專案`, `使用者`, `檔案`, `資料夾`, `建置`, and
`發布`.

Preserve Markdown links, image paths, code blocks, commands, and HTML tags when
editing translated README files.

## Translation workflow

When translating or updating a README:

1. Read the current English or Chinese README and identify the changed sections.
2. Update the requested language directly.
3. Review the result for natural usage in that language.
4. Check that links, image paths, code blocks, commands, and language navigation
   remain valid.

Do not use an automatic character conversion step as the final translation
workflow.
