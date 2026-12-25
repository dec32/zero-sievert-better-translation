# Contributing

## Git commits

Use the following commit title format:

```text
translation(<lang>): <description in the target language>
<type>(<scope>): <English description>
```

For translation changes, use `translation` with the official language ID as the
required scope. Write the description in that language. This includes translations,
review records, and language-specific terminology corrections.

```text
translation(chinese_simplified): 补齐阵营战斗台词
translation(chinese_simplified): 将交易品咖啡更名为咖啡粉
translation(japanese): 戦闘中の台詞を追加
```

For all other changes, write the description in English and choose an appropriate type:

| Type | Use for |
| --- | --- |
| `feat` | New tooling capabilities |
| `fix` | Bug fixes |
| `refactor` | Code restructuring without intended behavior changes |
| `docs` | Documentation changes |
| `chore` | Repository maintenance and configuration |

The scope is optional for these types. Use it when it helps identify the affected area.

```text
feat(workflow): Add patch sorting by descriptor
fix(build): Preserve official font offsets
refactor: Separate workflow and build modules
docs: Clarify installation instructions
chore: Ignore generated files
```

Keep each commit focused on one purpose. Commit each patch language separately.
Keep files outside `patch/` in separate commits.

Use a half-width colon followed by a space (`: `). Keep titles concise and omit the
final period. Add a commit body only when needed to explain the reason or impact.

## Local commit hook

Enable the tracked hook after cloning (Python 3 is required):

```sh
git config --local core.hooksPath .githooks
```

Both hooks share a shell launcher in `.githooks/`. It tries `py -3`, `python`,
then `python3`. The checks use the Python standard library and work without a game
installation. Run `python3 .githooks/test_hooks.py` to test them in temporary repositories.

`pre-commit` checks the Git index, including both paths of a rename. A patch commit
may change only `fix.csv`, `fill.csv` and `guns.csv` for a single official language. The list
in [pre_commit.py](.githooks/pre_commit.py) includes Traditional Chinese and must
be updated when the game adds a language. The hook checks the staged CSV header,
row structure, descriptor uniqueness across the base files and separately within
`guns.csv`, and a reason in `note` for each fix and optional name. Notes on fills are optional. See the
[translation data reference](docs/translation-data.md) for empty text semantics.

`commit-msg` requires the translation scope to match the staged patch language.
Other commits use an optional scope beginning with an ASCII letter or digit,
followed by letters, digits, dots, underscores, slashes or hyphens. The hook
normalizes a full-width title separator to `: ` and preserves the body.
It rejects surrounding whitespace, control and formatting characters, final
periods and descriptions lacking letters in the expected script.

Script checks are approximate. For example, a Japanese title containing kanji
without kana is accepted with a warning. The hook also warns about common
Simplified and Traditional Chinese mix-ups. Review the wording yourself,
especially for languages sharing a writing system.
