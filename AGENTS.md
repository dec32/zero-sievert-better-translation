# Repository instructions

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for Git commit conventions. Keep those rules
in the contribution guide rather than duplicating them here.

## Documentation ownership

- `README.md` is the concise, human-facing project entry point. Keep it limited to what the project does, prerequisites, basic setup/build/install instructions, and links to further documentation.
- Do not treat README updates as a routine completion step. Do not add agent procedures, implementation details, architecture, design rationale, task plans, progress reports, or session history to it.
- Edit `README.md` only when the user explicitly requests a README change, or when a change makes its existing human-facing setup or usage instructions inaccurate. In the latter case, make only the necessary correction.
- Agent translation workflow belongs in `.agents/skills/translate/SKILL.md`. When commands or workflow behavior change, update that skill. It is the single source of truth for agent procedures; do not duplicate those procedures in README or docs.
- Stable technical reference and design decisions belong in focused files under `docs/`. Update an existing relevant document before creating another. Create a document only when the information will be useful beyond the current task.
- Keep translated text in `translation/<lang>/fix.csv` for nonempty official translations and `fill.csv` for empty official translations, both with `Descriptor,Text`. Determine the file from current official text, not whether our text has been edited before; never duplicate a Descriptor across files. Readers tolerate upstream classification changes and removed entries; sync/apply reconcile active entries and preserve removed ones for inspection.
- Use `just sync` to import game updates. Track the adopted build in `upstream.lock`; do not downgrade it or refresh review hashes to hide upstream changes. Continue new missing translations and stale reviews using the ordinary workflow documented in the translation skill.
- Put temporary batches and generated reports under `work/`. Keep persistent review decisions in `translation/<lang>/review.csv` and commit them alongside translation changes. Sort records by `deferred`, `fixed`, then `accepted`, preserving official order within each state. `accepted` must have an empty Note; `fixed` and `deferred` require meaningful notes. Report task progress, checks, and commit IDs in the conversation, not in repository documentation.
- Do not create a new document merely to record that work was completed. Do not copy the same explanation into multiple documentation files.

## Code organization

- `script/cli.py`: CLI arguments, configuration loading, command dispatch, and presentation of build/check results.
- `script/upstream.py`: forward-only game synchronization, version lock, and translation reconciliation.
- `script/workflow.py`: translation tasks, translation updates, and inspection commands.
- `script/review.py`: temporary review batches and persistent decisions tied to source/current text hashes.
- `script/fonts.py`: per-language pixel/sans font configuration, cached downloads, and license packaging.
- `script/build.py`: required per-language config.json metadata, combined font choices, and installation.
- `script/localization.py`: shared translation loading, rendering, validation, and report storage.
- Workflow and build depend on localization, not on each other. Pass `Project` explicitly rather than relying on mutable global project paths.
