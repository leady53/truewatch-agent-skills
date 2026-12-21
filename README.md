# TrueWatch Agent Skills

Agent Skills (following the [Agent Skills](https://agentskills.io) standard) for working with **TrueWatch** observability, DQL, Monitors & Arbiter DSL, SIEM Security Rules, DataKit Pipelines, Dashboards, AgentMeter AI telemetry, and SAML 2.0 SSO troubleshooting alongside **Owl MCP / Owl CLI** and direct OpenAPI v1.

## Included Skills

| Skill | Version | Description |
| :--- | :--- | :--- |
| [`skills/truewatch`](./skills/truewatch/SKILL.md) | `1.2.0` | End-to-end TrueWatch operations, DQL querying, monitor/SIEM/pipeline authoring, alert triage, dashboards, AgentMeter, and Microsoft Entra ID SAML 2.0 troubleshooting. |

## Installation

### Using `skills` CLI
```bash
npx skills add leady53/truewatch-agent-skills
```

### Manual Installation
Copy `skills/truewatch/` into your agent's skills directory:

| Agent | Target Path |
| :--- | :--- |
| **Antigravity / Codex** | `~/.agents/skills/truewatch/` (or `.agents/skills/truewatch/`) |
| **Claude Code** | `~/.claude/skills/truewatch/` (or `.claude/skills/truewatch/`) |
| **Cursor** | `.cursor/skills/truewatch/` (or `~/.cursor/skills/truewatch/`) |

For TrueWatch region endpoints, Workspace API key setup, Owl MCP/CLI configuration, and smoke-test commands, see [`skills/truewatch/README.md`](./skills/truewatch/README.md).

## Contributing & Automated Linting

Every change to `skills/truewatch/` is checked by `scripts/lint_skill.py` (frontmatter schema, token/size budget, relative link resolution, duplicate list numbering, portable shell snippets, and secret/internal-leak guardrails) and enforced in CI via [`.github/workflows/lint.yml`](./.github/workflows/lint.yml):

```bash
python3 scripts/lint_skill.py
```

**Versioning convention**: Whenever shipping substantive skill updates, bump the version consistently across `CHANGELOG.md`, `README.md`, `skills/truewatch/README.md`, and `skills/truewatch/SKILL.md` (plus any versioned notes in `skills/truewatch/references/`).

## Support & Safety

- Always test DQL filters, Arbiter scripts, and OpenAPI payloads in a staging or non-production workspace before applying changes to production monitors, SIEM rules, pipelines, or alert policies.
- Licensed under the [Apache License 2.0](./LICENSE).
