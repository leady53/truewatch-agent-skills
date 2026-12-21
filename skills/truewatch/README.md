# TrueWatch Agent Skill

**Version:** `1.2.1` · **Last verified:** `2026-12`

A customer-ready, cross-agent skill pack that teaches AI coding agents how to work effectively with **TrueWatch** alongside **Owl MCP** or **Owl CLI** (with direct OpenAPI REST fallback).

Rather than duplicating volatile reference documentation, this skill delegates live schema discovery and official documentation lookups (`mdsearch` / `https://docs.truewatch.com/en/` — and optionally `https://docs.guance.com/en/` as a secondary upstream English docs mirror, always keeping `*.truewatch.com` regional endpoints) to Owl, while teaching the authoring patterns, starter templates, workflows, and non-obvious platform gotchas that Owl alone does not cover:

- **DQL Querying Primer & Guardrails** (`owl.data.simple_query` *(MCP)* / `owl.data.{simple_query_file,query}` *(CLI)*, `/api/v1/df/query_data`, 100-row pagination, 7-day chunking, unranked `group_by`)
- **Monitors & Arbiter DSL** (`simpleCheck` vs `programmableCheck`, starter skeletons, compiler traps, regex escaping, live backtesting)
- **SIEM Security Rules & DataKit Pipelines** (OpenAPI `/add` vs console import, zero-overlap shifted tumbling windows, pipeline timestamp traps)
- **OpenAPI v1 CRUD Quirks** (`HTTP 406` headers, silent policy-unbind prevention, `/modify_v2` full-set replacement, MCP `503` fallback)
- **Log/Alert Triage & Forensics** (180s ingestion lag, `200 OK` probe verification, `OriginResponseStatus = 0`, forensic bundle conventions)
- **Dashboards & AgentMeter** (24-column grid, Singlestat/color/gauge configuration pitfalls, `M::agent_runtime` queries & monitors)
- **SAML 2.0 SSO Troubleshooting** (`/redirect_error` matrix, Entra ID & SAML 2.0 claim mapping, `AuthnRequest` verification)

## Installation

Copy the `truewatch/` directory into your agent's skills folder:

| Agent | Skill Path |
| :--- | :--- |
| **Claude Code** | `~/.claude/skills/truewatch/` (or `.claude/skills/truewatch/` in a project) |
| **Antigravity / Codex** | `~/.agents/skills/truewatch/` (or `.agents/skills/truewatch/`) |
| **Cursor** | `.cursor/skills/truewatch/` (or `~/.cursor/skills/truewatch/`) |

*(Note: Skill discovery paths for Antigravity, Cursor, and Codex can vary by setup or release—check your client's documentation if `.agents/skills/` or `.cursor/skills/` is not auto-loaded.)*

## Getting Started & Connectivity Check

1. **Identify Your Region**: Check your TrueWatch console URL (`https://<region>-console.truewatch.com`) — `<region>` is one of `us1`, `eu1`, `ap1`, `ap2`, `za1`, or `id1`.
2. **Create a Workspace API Key**: In TrueWatch, go to **Manage > API Key Management** and create a Workspace API Key (recommended over Personal API Keys for clear audit attribution). Grant read permissions for querying/triage, plus Monitor/SIEM/Pipeline/Alert Policy write permissions if authoring rules.
3. **Configure Owl MCP, Owl CLI, or OpenAPI**:

### Option A: Owl MCP (Recommended for AI Agents)
- **Transport**: `streamableHttp`
- **URL**: `https://<region>-owl-mcp.truewatch.com/mcp`
- **Header**: `Authorization: Bearer <your-truewatch-api-key>` *(remote `streamableHttp` Owl MCP rejects `DF-API-KEY` with `401 Unauthorized` and `WWW-Authenticate: Bearer realm="mcp"`; `DF-API-KEY` is used only by Owl CLI and direct OpenAPI REST. Avoid storing plaintext keys in committed MCP config files — prefer environment-variable interpolation or an OS secret manager)*

### Option B: Owl CLI
Install Owl CLI per the official guide (`https://docs.truewatch.com/en/owl/install-owl/`). Authenticate with **DPoP** (recommended — short-lived Studio code via `owl login --dpop` or `owl profile add <alias>`, avoiding static keys on disk) or with an API key (`OWL_API_KEY` / `OWL_TOKEN`, prompting with `read -rs` / `Read-Host -AsSecureString` to avoid shell history):
```bash
# macOS / Linux (zsh/bash)
export OWL_REGISTRY_ENDPOINT="https://<region>-owl-api.truewatch.com"
printf "Enter TrueWatch API Key: " && read -rs OWL_TOKEN && export OWL_TOKEN && echo
owl sync
owl exec owl.data.show_dql_namespace -p '{}' -f json
```
```powershell
# Windows (PowerShell)
$env:OWL_REGISTRY_ENDPOINT = "https://<region>-owl-api.truewatch.com"
$sec = Read-Host -AsSecureString "Enter TrueWatch API Key"
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try { $env:OWL_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
owl sync
owl exec owl.data.show_dql_namespace -p '{}' -f json
```

### Option C: Direct OpenAPI REST + Smoke Test
```bash
# macOS / Linux (zsh/bash)
export TRUEWATCH_BASE_URL="https://<region>-openapi.truewatch.com"
printf "Enter TrueWatch API Key: " && read -rs TRUEWATCH_API_KEY && export TRUEWATCH_API_KEY && echo

curl -sS -w "\nHTTP %{http_code}\n" "$TRUEWATCH_BASE_URL/api/v1/checker/list?pageIndex=1&pageSize=1" \
  -H "DF-API-KEY: $TRUEWATCH_API_KEY" \
  -H "Accept: application/json" \
  -H "User-Agent: truewatch-agent/1.0"
```
```powershell
# Windows (PowerShell)
$env:TRUEWATCH_BASE_URL = "https://<region>-openapi.truewatch.com"
$sec = Read-Host -AsSecureString "Enter TrueWatch API Key"
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try { $env:TRUEWATCH_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }

Invoke-RestMethod -Uri "$env:TRUEWATCH_BASE_URL/api/v1/checker/list?pageIndex=1&pageSize=1" `
  -Headers @{ "DF-API-KEY" = $env:TRUEWATCH_API_KEY; "Accept" = "application/json"; "User-Agent" = "truewatch-agent/1.0" }
```

- **`401 Unauthorized`**: Invalid/expired API key or wrong `<region>` endpoint.
- **`403 Forbidden`**: API key lacks the required workspace role/permission.
- **`406 Not Acceptable`**: Missing `Accept: application/json` or `User-Agent` header.

## Directory Layout

```text
truewatch/
├── SKILL.md
├── README.md
└── references/
    ├── dql-querying.md
    ├── openapi-crud.md
    ├── monitors-and-arbiter.md
    ├── siem-and-pipelines.md
    ├── log-triage-and-forensics.md
    ├── dashboards.md
    ├── agent-meter.md
    └── sso-troubleshooting.md
```

## Support & Safety

- **Verify Before Production Writes**: Always test DQL filters, Arbiter scripts, and OpenAPI payloads in a staging or non-production workspace before applying changes to production monitors, SIEM rules, pipelines, or alert policies.
- **Customer-Shareable Packaging**: This skill pack contains only general TrueWatch workflows and example patterns (no workspace credentials, tenant IDs, or private endpoints).
