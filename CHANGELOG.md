# Changelog

All notable changes to the TrueWatch Agent Skills repository are documented in this file.

## [1.2.2] - 2026-12-21

### Added
- Documented Arbiter DSL float-division requirement for percentage formatting in `references/monitors-and-arbiter.md`: use `pct = (cnt * 100.0) / total` so integer `int64` division does not truncate fractions or render `%!f(int64=100)%` in Go `strfmt('%.2f%%', pct)`.

### Changed
- Expanded Lark Card 1.0 (`lark_md`) sanitization guidance in `references/monitors-and-arbiter.md` to cover replacing `[` `]` with ASCII `{` `}` inside `[label](url)` Markdown links (avoiding CJK fullwidth spacing gaps) plus strict allowlist validation (`^[a-zA-Z0-9._:/-]+$`) before interpolating values into URL query parameters.

## [1.2.1] - 2026-12-21

### Added
- First-class dual **Owl MCP & Owl CLI** support across `SKILL.md`, `README.md`, and `references/` so agents auto-adapt to whichever transport is connected.
- Documented CLI data query workflow in `references/dql-querying.md`: `owl.data.simple_query_file` (file-backed parity with MCP `owl.data.simple_query`), `owl.data.check_dql` → `owl.data.query` (`dql_namespace`, ranked `SORDER BY ... SLIMIT`, and explicit metric-field requirement on `M::`).
- Added DPoP login guidance (`owl login --dpop` / `owl profile add <alias>`) and smoke-test command (`owl exec owl.data.show_dql_namespace -p '{}' -f json`) in `skills/truewatch/README.md`.

### Changed
- Clarified **CLI-only** Owl tools (`owl.dashboard.{list,get,create,replace}`, `owl.data_forwarding.*`, `owl.profiling.{get_summary,parse}`, `owl.catalog.all_topology_query`) in `SKILL.md` and `references/dashboards.md`.
- Updated `references/openapi-crud.md` intro to reflect that pipeline creation is now exposed in Owl while editing/disabling remain OpenAPI-only.

## [1.2.0] - 2026-12-21

### Fixed
- Corrected remote `streamableHttp` Owl MCP authentication header from `DF-API-KEY` to `Authorization: Bearer <API Key>` (`DF-API-KEY` returns `401 Unauthorized` on `/mcp`).
- Updated regional SaaS endpoints: added Singapore (`ap2`) and removed non-existent UAE (`me1`).

### Added
- Documented `https://docs.guance.com/en/` alongside `https://docs.truewatch.com/en/` as a secondary upstream English documentation mirror (keeping `*.truewatch.com` regional endpoints), plus `mdsearch_catalog`, `en/security/`, and `en/synthetic-tests/` prefixes.
- Documented Owl MCP facade mode (`list_catalogs` → `list_tools` → `exec_tool`) and Owl v1.12 capabilities (`owl.pipeline.{sample,create}`, `owl.dialing_task.{list,get,regions,batch_modify}`, `owl.log_index.{list,get}`, `owl.workspace.data_authorized.list`, `owl.external_datasource.*`, `owl.logging.cluster_task.*`).
- Added DQL namespaces (`AM`, `S`, `D`, `O`), `index: "*"`, cross-workspace query parameters, verified filter operators/negation (`= exists()`, `=~`/`!~`, `NOT wildcard`/`match`/`regexp`, `search()`, `query_string()`), `re()` full-string anchoring, and the `percentile()` `0–100` scale trap.
- Added `AM::agent_trace` session/span telemetry reference and updated AgentMeter provider support (`Kiro IDE`, `QwenWork`, and `WorkBuddy` caveat).
- Added monitor, SIEM, and DataKit guardrails: empty-string `BY` template guard, zero-hit positive-control gate, conditional secondary lookups & safe interpolation, `SIEM`/`CSPM`/`ABA` detection types, Arbiter built-in catalog reference, `aggInterval > 0` Lark card note, and strict comma delimiter behavior for `ENV_HTTP_PUBLIC_APIS`.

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
