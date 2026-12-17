# Changelog

All notable changes to the TrueWatch Agent Skills repository are documented in this file.

## [1.1.0] - 2026-12-17

### Added
- Customer-ready `skills/truewatch/` skill pack (`SKILL.md`, `README.md`, and 8 focused `references/` playbooks):
  - DQL Querying Primer & Guardrails (`dql-querying.md`)
  - OpenAPI v1 CRUD & Operational Quirks (`openapi-crud.md`)
  - Monitors & Arbiter DSL Authoring Guide (`monitors-and-arbiter.md`)
  - SIEM Security Rules & DataKit Pipelines (`siem-and-pipelines.md`)
  - Alert Triage & Forensics (`log-triage-and-forensics.md`)
  - Dashboards Reference (`dashboards.md`)
  - AgentMeter AI Telemetry, Dashboards & Monitors (`agent-meter.md`)
  - SAML 2.0 SSO Troubleshooting for Microsoft Entra ID (`sso-troubleshooting.md`)
- Automated skill hygiene, schema, link, and portability linter (`scripts/lint_skill.py`) with GitHub Actions CI (`.github/workflows/lint.yml`).
- Apache-2.0 `LICENSE` and cross-agent installation `README.md`.
