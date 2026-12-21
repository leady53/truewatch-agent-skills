---
name: truewatch
description: >-
  Use when querying TrueWatch logs/metrics (DQL), authoring or tuning Monitors
  & Arbiter DSL, writing SIEM Security Rules or DataKit Pipelines, building
  Dashboards, monitoring AgentMeter AI telemetry, triaging alerts/forensics,
  calling OpenAPI v1, or troubleshooting SAML 2.0 SSO alongside Owl MCP / Owl
  CLI (with direct OpenAPI REST fallback).
---

# TrueWatch Operations & Engineering Guide

Use this skill for any TrueWatch task: querying logs/metrics (DQL), authoring or tuning Monitors (`simpleCheck` / `programmableCheck`), writing SIEM Security Rules (`srul_*`) and DataKit Pipelines (`pl_*`), building Dashboards, monitoring AI agents (`agent_runtime`), triaging alerts/forensics, calling OpenAPI v1, or troubleshooting SAML/OIDC SSO.

## 1. TrueWatch Glossary

- **DQL (DataKit Query Language)**: TrueWatch's query language (`Namespace('index')::source:(fields){filter} BY tags`). Common namespaces: `L` (Logs), `SL` (Security Logs), `M` (Metrics), `E` (Events), `S` (Security Events), `D` (Synthetics), `O` (Infrastructure Objects), `T` (Traces), `R` (RUM), `N` (Network), `P` (Profiling), `LLM` (LLM Observability), `AM` (Agent Monitoring, `agent_trace`).
- **Arbiter DSL**: TrueWatch's Go-lexed Python-like scripting language used inside `programmableCheck` monitors (`rul_*`) and SIEM Security Rules (`srul_*`).
- **DataKit / OpenWay**: DataKit is the collector agent; OpenWay (`<region>-openway.truewatch.com`) is the SaaS ingestion gateway.
- **Object ID Prefixes**: `rul_` (Monitor), `srul_` (SIEM Security Rule), `altpl_` (Alert Policy), `notify_` (Notification Object), `pl_` (Pipeline), `lgim_` (Log Index), `lqrl_` (Data Access Rule), `dial_` (Synthetic Task), `sso_` (SSO Provider), `role_` (RBAC Role), `wsak_` (Workspace API Key).

## 2. Owl-First + Live Documentation Strategy

Owl MCP and Owl CLI share the same backend tool registry (`owl.*`). Auto-detect whichever transport is available:
- **Owl MCP**: Default **facade mode** (`list_catalogs` → `list_tools(catalog_id)` → `exec_tool(tool_name, parameters)`); in static mode, call business tools directly from `tools/list` (often prefixed like `mcp__<server>__owl_data_simple_query` — match by the `owl.*` / `mdsearch_*` suffix).
- **Owl CLI**: When `owl` is available in the shell, run `owl sync`, `owl list -c <cat>`, `owl show <tool>`, `owl validate <tool>`, and `owl exec <tool> -p '{...}' -f json` (pass `--profile <name>` explicitly when managing multiple profiles). For data queries, use `owl.data.simple_query_file` (same structured params, file-backed) or `owl.data.check_dql` → `owl.data.query` (full raw DQL/PromQL with ranked `SORDER BY ... SLIMIT`).

1. **Discover Live Workspace Schemas First**: Call `owl.data.show_dql_namespace` → `owl.log_index.list` → `owl.logging.list` / `owl.metric.list` / `owl.field_schema.search` before writing DQL.
2. **Search Official Docs Live (`mdsearch` / Docs Portals)**: When Owl is connected, call `mdsearch_catalog` to inspect available directories, then `mdsearch_search` with a targeted `path_prefix` (`en/open-api/`, `en/dql/`, `en/monitoring/`, `en/siem/`, `en/security/`, `en/pipeline/`, `en/scene/`, `en/synthetic-tests/`, `en/management/`, `en/datakit/`, `en/integrations/`, `en/owl/`) + `mdsearch_document`. Otherwise search `https://docs.truewatch.com/en/` — and optionally cross-check `https://docs.guance.com/en/` as a secondary upstream English docs mirror that can sometimes be more up to date for shared platform features (DQL, Arbiter, Pipelines, Owl, AgentMeter), always keeping TrueWatch regional hostnames (`*.truewatch.com`) rather than upstream domains.
3. **Owl vs. Direct OpenAPI Boundary** *(capabilities reflect v1.2.1 / 2026-12; always check the connected Owl tool list first)*:

| Capability | Owl MCP / Owl CLI | Direct OpenAPI REST (`/api/v1/*`) |
| :--- | :--- | :--- |
| DQL queries & schema discovery | `owl.data.simple_query` *(MCP)*; `owl.data.{simple_query_file,query,check_dql,search_dql_docs}` *(CLI)*; shared: `owl.data.show_dql_namespace`, `owl.logging.list`, `owl.metric.list`, `owl.field_schema.*`, `owl.log_index.{list,get}`, `owl.workspace.data_authorized.list`, `owl.external_datasource.*`, `owl.logging.cluster_task.*` | `POST /api/v1/df/query_data` (bucketed `interval` / fallback) |
| Event Center (`E` namespace) | `owl.event.list`, `owl.event.get`, `owl.event.resolve` | `/api/v1/event/*` |
| Monitors (`rul_*`) | `owl.monitor.list`, `owl.monitor.get`, `owl.monitor.upsert` | `GET/POST /api/v1/checker/*` |
| SIEM Security Rules (`srul_*`) | **Not exposed** | `POST /api/v1/security_rule/{add,set_disable,{uid}/modify}` |
| Alert Policies (`altpl_*`) & Notify (`notify_*`) | **Not exposed** | `POST /api/v1/alert_policy/{add_v2,{uid}/modify_v2}`, `/notify_object/*` |
| DataKit Pipelines (`pl_*`) | `owl.pipeline.list`, `owl.pipeline.sample`, `owl.pipeline.validate`, `owl.pipeline.create` | `POST /api/v1/pipeline/{add,{uid}/modify,batch_set_disable}`, `GET /api/v1/pipeline/{uid}/get` |
| Synthetic Tests (`dial_*`) | `owl.dialing_task.{list,get,regions,batch_modify}` (preview + confirm, up to 20 HTTP tests) | `POST /api/v1/dialing_task/{add,set_disable}` |
| Dashboards | `owl.dashboard.{list,get,create,replace}` **(CLI only — not exposed in MCP)** | Dashboard template / OpenAPI import |
| SSO, RBAC, Data Access, Log Index Writes | **Not exposed** | `/api/v1/sso/*`, `/role/*`, `/log_index_cfg/*`, `/data_query_rule/*` |

*Other live Owl catalogs (check `list_catalogs` / `owl category list`): `sensitive_data_scanner`, `incident`, `catalog`, `nbook_note`, `errors`, `infrastructure`. Additional CLI-only tools: `owl.data_forwarding.*`, `owl.profiling.{get_summary,parse}`, `owl.catalog.all_topology_query`.*

## 3. Regional SaaS Endpoints

| Region | OpenAPI Base URL | Owl MCP Endpoint | Owl CLI Registry | Auth & Auth-API |
| :--- | :--- | :--- | :--- | :--- |
| Oregon (`us1`) | `https://us1-openapi.truewatch.com` | `https://us1-owl-mcp.truewatch.com/mcp` | `https://us1-owl-api.truewatch.com` | `https://us1-auth.truewatch.com` · `us1-auth-api.truewatch.com` |
| Frankfurt (`eu1`) | `https://eu1-openapi.truewatch.com` | `https://eu1-owl-mcp.truewatch.com/mcp` | `https://eu1-owl-api.truewatch.com` | `https://eu1-auth.truewatch.com` · `eu1-auth-api.truewatch.com` |
| Singapore (`ap1`) | `https://ap1-openapi.truewatch.com` | `https://ap1-owl-mcp.truewatch.com/mcp` | `https://ap1-owl-api.truewatch.com` | `https://ap1-auth.truewatch.com` · `ap1-auth-api.truewatch.com` |
| Singapore (`ap2`) | `https://ap2-openapi.truewatch.com` | `https://ap2-owl-mcp.truewatch.com/mcp` | `https://ap2-owl-api.truewatch.com` | `https://ap2-auth.truewatch.com` · `ap2-auth-api.truewatch.com` |
| South Africa (`za1`) | `https://za1-openapi.truewatch.com` | `https://za1-owl-mcp.truewatch.com/mcp` | `https://za1-owl-api.truewatch.com` | `https://za1-auth.truewatch.com` · `za1-auth-api.truewatch.com` |
| Jakarta (`id1`) | `https://id1-openapi.truewatch.com` | `https://id1-owl-mcp.truewatch.com/mcp` | `https://id1-owl-api.truewatch.com` | `https://id1-auth.truewatch.com` · `id1-auth-api.truewatch.com` |

## 4. Credential Hygiene, Write Confirmation & Safety Rules

- **Credentials**: Load `TRUEWATCH_API_KEY` (`DF-API-KEY`) and `TRUEWATCH_BASE_URL` from env vars or your OS secret manager. Never hardcode, print, or commit keys, and redact `uploadData`, `clientSecret`, `secret`, `privateKey`, `cert`, `certificate`, `password`, `token`, `accessKey`, and `secretKey` before printing API responses.
- **Confirm Before Writes**: Always ask the user for confirmation before executing any create/update/disable/delete mutation (via Owl or OpenAPI). On Owl MCP `503 ft.OwlForwardSignatureUnavailable`, automatic OpenAPI fallback is safe for **read-only** queries, but require explicit user approval before executing OpenAPI fallback writes.
- **Snapshot & Preserve Policy Bindings**: Always save `GET .../get` JSON before modifying any monitor, SIEM rule, alert policy, or SSO provider. Because `GET /checker/{uid}/get` returns `alertPolicyInfos` while `POST /modify` expects `alertPolicyUUIDs`, always map `[p["uuid"] for p in d.get("alertPolicyInfos", [])]` (passing `[]` silently unbinds all policies).
- **Backtest & Verify**: Run a quick 15m live smoke test before deploying basic monitors; for security detections, backtest candidate DQL filters against at least **30 days** of live traffic (chunked per [`references/dql-querying.md`](./references/dql-querying.md), or the full available window if retention is `< 30d`, noting the shorter span). For changes introducing new pipeline fields, backtest the underlying raw fields first, validate via `owl.pipeline.validate`, and observe a post-deploy bake before enabling dependent monitors. Always re-fetch via `/get` after any mutation.

## 5. On-Demand Playbooks (`./references/`)

| Playbook | Load When... |
| :--- | :--- |
| [`references/dql-querying.md`](./references/dql-querying.md) | Writing DQL queries, calling `owl.data.simple_query` *(MCP)*, `owl.data.{simple_query_file,query}` *(CLI)*, or `/api/v1/df/query_data`, paginating >100 rows, or handling 7-day / `group_by` / lag traps. |
| [`references/openapi-crud.md`](./references/openapi-crud.md) | Calling OpenAPI v1 directly, handling `HTTP 406` / `503` MCP fallbacks, or mutating Alert Policies, Notify Objects, Pipelines, Roles, or Log Indexes. |
| [`references/monitors-and-arbiter.md`](./references/monitors-and-arbiter.md) | Creating `simpleCheck` / `programmableCheck` monitors, writing Arbiter DSL scripts, tuning WAF/Bot/Error monitors, or formatting Lark alert cards. |
| [`references/siem-and-pipelines.md`](./references/siem-and-pipelines.md) | Authoring SIEM Security Rules (`srul_*`), shifted tumbling windows, SIEM scripts, or DataKit Pipeline scripts (`pl_*`) and timestamp parsing. |
| [`references/log-triage-and-forensics.md`](./references/log-triage-and-forensics.md) | Triaging alerts, classifying attacks vs. false positives, or building forensic log export bundles. |
| [`references/dashboards.md`](./references/dashboards.md) | Building or fixing Dashboard JSON (24-column grid, Singlestat spinner, monochrome series colors, gauge rollup multi-counting). |
| [`references/agent-meter.md`](./references/agent-meter.md) | Querying `M::agent_runtime`, building AgentMeter dashboards, writing quota/cost/burst monitors, or troubleshooting AgentMeter ingestion. |
| [`references/sso-troubleshooting.md`](./references/sso-troubleshooting.md) | Diagnosing SAML 2.0 login failures, `/redirect_error` codes, Microsoft Entra ID claim mappings, or SAML `AuthnRequest` verification. |
