# Repository instructions

## Task entry points

- **Translations:** for missing game text, proofreading, or terminology changes, use
  [the translation skill](.agents/skills/translate/SKILL.md).
- **Tooling:** before changing commands, data formats, or module responsibilities,
  read [the architecture reference](docs/architecture.md) and its relevant topic link.
  Update the translation skill when a change affects the agent's workflow.
- **Commits:** follow [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation ownership

- `README.md` is the human-facing project entry point. Edit it when explicitly
  requested or when setup/usage becomes inaccurate; make the necessary correction.
- Keep agent translation procedures in the translation skill. Keep technical
  reference and durable design decisions in focused `docs/` files, updating an
  existing topic before creating another.
- Give each explanation one home and link to it elsewhere. Report task progress,
  validation results, and commit IDs in conversation.
