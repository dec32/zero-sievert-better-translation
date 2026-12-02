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
