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

Keep each commit focused on one purpose. Separate translation changes from tooling
changes, and separate languages where practical. If a mixed commit is necessary,
choose its type based on the primary purpose and write its description in English.

Use a half-width colon followed by a space (`: `). Keep titles concise and omit the
final period. Add a commit body only when needed to explain the reason or impact.

## Local commit hook

Enable the tracked hook after cloning (Python 3 is required):

```sh
git config --local core.hooksPath .githooks
```

The hook uses a `sh` entry point, supported by Git for Windows as well as macOS/Linux.
It tries `py -3`, `python`, then `python3`, verifies that the launcher runs Python 3,
and runs `.githooks/commit_msg.py`. At least one must be available to Git; otherwise
commits fail with an installation message.

The `commit-msg` hook checks allowed types, required language scopes for translation
commits, optional scopes for other types, the `: ` separator, nonempty descriptions,
and the absence of surrounding whitespace or a final period. Language scopes use
lowercase letters, digits, and underscores, starting with a letter. Use the official
language ID; the hook checks its format, not whether that ID exists in game data.
It does not attempt to detect the natural language of the description; the language
requirements above still apply.

A full-width colon (`：`) used as the title separator is automatically replaced with
`: `, including normalization of spaces immediately after it. Other formatting errors
are rejected with instructions. Description punctuation and the commit body are preserved.
