# Agent instructions

## Versioning

Installed plugins update only when `version` changes. Bump it in the same
change whenever you add a skill or change any file under
`plugins/nn-agent-skills/skills/`.

Keep these two files at the same version:

- `plugins/nn-agent-skills/.claude-plugin/plugin.json`
- `plugins/nn-agent-skills/.codex-plugin/plugin.json`

Use a minor bump for a new skill and a patch bump for a change to an existing skill.
