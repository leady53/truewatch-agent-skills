# TrueWatch AgentMeter AI Telemetry, Dashboards & Monitors

Use this reference when querying AI coding agent runtime telemetry (`M::agent_runtime`), building AgentMeter dashboards, writing AgentMeter monitors, or troubleshooting AgentMeter ingestion.

## 1. `agent_runtime` Data Model

All AgentMeter interaction and quota metrics reside in the **`agent_runtime`** metric source under the Metrics namespace (**`M`**).

### Common Tags
- `user_name`: Developer email (e.g., `alice@example.com`).
- `account_email`: Provider / TrueWatch account email.
- `model_name`: Model ID (e.g., `claude-sonnet-4-6`).
- `provider_name`: Client/provider name (e.g., `Claude Code`, `Codex`, `WorkBuddy`, `Kiro IDE`, `QwenWork`, `Cursor`). *(Note: `WorkBuddy` does not currently emit token history or rolling quota windows — missing fields are omitted rather than zero-filled.)*
- `quota_window`: Quota duration (`5h` for session limit, `7d` for weekly limit).
- `data_source`: Telemetry origin (e.g., `claude_status_line`).

### Key Metrics & Semantics

| Metric Field | Type | Description |
| :--- | :--- | :--- |
| `agent_meter_turn_tokens_input` | Per-turn delta (Counter) | Prompt input tokens for a turn. |
| `agent_meter_turn_tokens_output` | Per-turn delta (Counter) | Generated completion tokens for a turn. |
| `agent_meter_turn_tokens_cached_input` | Per-turn delta (Counter) | Prompt tokens read from cache for a turn. |
| `agent_meter_turn_tokens_total` | Per-turn delta (Counter) | Total tokens for a turn (`input + output + cached`, noting that whether `cached` is included in `input` or separate varies by upstream provider, e.g., OpenAI vs. Anthropic). |
| `agent_meter_turn_metrics_count` | Per-turn delta (Counter) | Number of interaction turns. |
| `agent_meter_turn_cost_total` | Per-turn delta (Counter) | Estimated interaction cost in USD for a turn. |
| `agent_meter_rate_limit_primary_used` | Gauge (%) | **5-Hour Session Limit Used** (0–100%). |
| `agent_meter_rate_limit_primary_remaining` | Gauge (%) | **5-Hour Session Limit Remaining** (0–100%). |
| `agent_meter_rate_limit_primary_reset_time` | Gauge (s) | 5-Hour window reset timestamp (Unix epoch seconds). |
| `agent_meter_rate_limit_secondary_used` | Gauge (%) | **Weekly Limit Used** (0–100%). |
| `agent_meter_rate_limit_secondary_remaining` | Gauge (%) | **Weekly Limit Remaining** (0–100%). |
| `agent_meter_rate_limit_secondary_reset_time` | Gauge (s) | Weekly reset timestamp (Unix epoch seconds). |

> **Quota Semantic Invariant**: AgentMeter emits **both** `_used` and `_remaining` (`used + remaining = 100`). Always label widgets and alerts explicitly (*"5-Hour Limit Used (%)"* vs *"5-Hour Limit Remaining (%)"*) so users do not misread inverted numbers.

## 2. DQL Query Patterns

- **Prompt Cache Efficiency (%)** *(for providers reporting `cached_input` separately from uncached `input`; adjust denominator if your provider includes cached tokens in `input`)*:
  ```sql
  M::`agent_runtime`:(SUM(`agent_meter_turn_tokens_cached_input`) * 100 / (SUM(`agent_meter_turn_tokens_input`) + SUM(`agent_meter_turn_tokens_cached_input`)) AS `Cache Efficiency`)
  ```
- **User Token Trajectory (Time-Series)**:
  ```sql
  M::`agent_runtime`:(SUM(`agent_meter_turn_tokens_total`)) BY `user_name`
  ```
- **Active Users (Cardinality)**:
  ```sql
  M::`agent_runtime`:(COUNT_DISTINCT(`user_name`) AS `Active Users`)
  ```
- **Peak Single-Turn Burst**:
  ```sql
  M::`agent_runtime`:(MAX(`agent_meter_turn_tokens_total`)) BY `user_name`
  ```
- **Rate Limits & Quota Runway Matrix (Table)**:
  ```sql
  M::`agent_runtime`:(
    LAST(`agent_meter_rate_limit_primary_used`) AS `5h Used (%)`,
    LAST(`agent_meter_rate_limit_primary_remaining`) AS `5h Remaining (%)`,
    LAST(`agent_meter_rate_limit_secondary_used`) AS `Weekly Used (%)`,
    LAST(`agent_meter_rate_limit_secondary_remaining`) AS `Weekly Remaining (%)`,
    LAST(`agent_meter_rate_limit_primary_reset_time`) AS `5h Reset Epoch`
  ) BY `user_name`
  ```

## 3. Writing Monitors for AgentMeter (`rul_*`)

1. **Quota-Burn Monitors (`simpleCheck` — Gauges, NEVER use `SUM()`)**:
   Query `LAST()` or `MAX()` grouped by `user_name` (and `provider_name` if multi-tool) so repeated 60-second snapshots do not multiply the percentage (typical thresholds: Warning `>= 80`, Error/Critical `>= 95`):
   ```sql
   M::`agent_runtime`:(LAST(`agent_meter_rate_limit_primary_used`)) BY `user_name`
   ```
   ```sql
   M::`agent_runtime`:(LAST(`agent_meter_rate_limit_secondary_used`)) BY `user_name`
   ```
   *Stale-Snapshot Guard*: Because local status files retain the last snapshot while a terminal session is idle, use a **`programmableCheck`** (Arbiter DSL) if you want to cross-check `SUM(agent_meter_turn_metrics_count) > 0` before firing.
2. **Cost & Token-Burst Monitors (`simpleCheck` — Per-turn counters)**:
   - **Daily/Hourly Cost Spike** (over `[1h]` or `[1d]`):
     ```sql
     M::`agent_runtime`:(SUM(`agent_meter_turn_cost_total`)) BY `user_name`
     ```
   - **Runaway Loop / Single-Turn Burst** (over `[5m]` or `[15m]`):
     ```sql
     M::`agent_runtime`:(MAX(`agent_meter_turn_tokens_total`)) BY `user_name`
     ```
3. **Cache Efficiency Drop (`programmableCheck`)**:
   Use a `programmableCheck` to combine the cache-efficiency ratio query with an active-turns gate (`SUM(agent_meter_turn_metrics_count) > 5`) so low-volume windows do not trigger noisy alerts.

## 4. Ingestion Architecture & Troubleshooting

The AgentMeter desktop client (macOS/Windows/Linux) discovers supported local AI coding tools and streams metrics (`POST /v1/write/otel-metrics`) to the OpenWay endpoint specified in the configuration JSON generated from the TrueWatch console's **Agent Monitoring** dashboard.

For **Claude Code**, rate-limit snapshots are captured via the terminal `statusLine` hook into a local status file polled every 60s:
- **Rate Limits Frozen / Stale (Claude Code)**: Status line hooks only fire during active **terminal** CLI sessions (GUI desktop apps do not invoke CLI hooks). When the terminal closes or goes idle, the local status JSON preserves the last snapshot until the next terminal prompt.
- **Quota Discrepancy vs. Provider UI**: Check whether the 5-hour rolling window recently reset on the provider side, and confirm the widget displays `% Used` rather than `% Remaining`.

## 5. `AM::agent_trace` (Agent Session & Trace Telemetry)

Separate from `M::agent_runtime` (per-turn token/cost/quota **metrics**), Agent Monitoring stores session and span **traces** in the `AM` namespace (`source: "agent_trace"`), queryable via `owl.data.simple_query` *(MCP)* or `owl.data.simple_query_file` / `owl.data.query` *(CLI)* (`namespace` / `dql_namespace: "AM"`):
- **Session / Span Keys**: `session_id`, `trace_id`, `span_id`, `parent_id`, `duration`, `status`, `user_name`, `agent_name`, `service`, `claude_surface`.
- **GenAI Attributes**: `gen_ai_operation_name`, `gen_ai_provider_name`, `gen_ai_request_model`, `gen_ai_response_model`, `gen_ai_usage_input_tokens`, `gen_ai_usage_output_tokens`, `gen_ai_usage_cache_read_input_tokens`, `gen_ai_usage_cache_creation_input_tokens`.
