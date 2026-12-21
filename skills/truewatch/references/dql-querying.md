# TrueWatch DQL Querying Primer & Guardrails

Use this reference whenever writing or executing DQL (DataKit Query Language) queries via Owl MCP (`owl.data.simple_query`), Owl CLI (`owl.data.simple_query_file` / `owl.data.query`), or TrueWatch OpenAPI (`POST /api/v1/df/query_data`).

## 1. DQL Syntax Primer

A DQL query follows this structure:

```text
<Namespace>('<index_name>')::<source>:(<select_fields>){<where_filter>}[<timeframe>] BY <group_tags>
```

- **Namespace** (`L`, `SL`, `M`, `E`, `S`, `D`, `O`, `T`, `R`, `N`, `P`, `LLM`, `AM`): Required data domain. Discover available namespaces with `owl.data.show_dql_namespace`.
- **`('<index_name>')`**: Optional log index (e.g., `L('web-access')::...`). Omitting `('<index_name>')` (`L::...`) queries the `default` index. In `owl.data.simple_query` (MCP) and `owl.data.simple_query_file` / `owl.data.query` (CLI), pass `"index": "*"` to search across all accessible log indexes.
- **`<source>`**: Measurement or log `source` name (e.g., `nginx`, `http_requests`, `agent_runtime`). Use `owl.logging.list` / `owl.metric.list` to verify exact names.
- **`(<select_fields>)`**: Columns or aggregations (`*`, `count(*)`, `sum(field)`, `last(field)`, `count_distinct(field)`).
- **`{<where_filter>}`**: Conditions using lowercase `and`, `or`, `not` (e.g., `{status = 'error' and service != ''}`).
- **`[<timeframe>]`**: Optional relative window (e.g., `[15m]`, `[1h]`) when not supplied by API `timeRange`.
- **`BY <group_tags>`**: Grouping dimensions (e.g., `BY host`).

## 2. Runnable Owl Queries (MCP & CLI)

Structured queries expect separate parameters (do not pass `BY` inside `group_by_clause`; timestamps are **13-digit integer milliseconds**):

```json
{
  "namespace": "L",
  "index": "default",
  "source": "nginx",
  "select_clause": "count(*) as total",
  "where_clause": "status >= 500 and status <= 599",
  "group_by_clause": "host",
  "start_time": 1700000000000,
  "end_time": 1700000900000,
  "limit": 100
}
```

- **Owl MCP (`owl.data.simple_query`)**: Returns flat JSON dicts inline (`{"host": "web-01", "total": 42}`).
- **Owl CLI (`owl.data.simple_query_file`)**: Accepts the exact same JSON payload (`owl exec owl.data.simple_query_file -p '{...}' -f json`) and saves output to a local file (`file.absolutePath`), avoiding context bloat on large sweeps.
- **Cursor pagination**: For raw detail rows (`select_clause: "*"`), initialize request `cursor_time` to `end_time` (or `start_time` for `ORDER BY time ASC`), then pass response fields `data.page_info.next_cursor_time` and `data.page_info.next_cursor_token` as request parameters `cursor_time` and `cursor_token` on subsequent pages.
- **Cross-workspace & extended namespaces**: To query authorized peer workspaces without switching API keys, call `owl.workspace.data_authorized.list` first, then pass `workspace_uuids` (and optional `target_region`, keeping any `custom:` prefix intact) to `owl.data.simple_query` *(MCP)* or `owl.data.simple_query_file` / `owl.data.query` *(CLI)*. Security logs (`SL`) and Agent Monitoring traces (`AM`, source `agent_trace`) are also supported namespaces.

### Full DQL / Ranked Top-N via Owl CLI (`owl.data.check_dql` → `owl.data.query`)

Owl CLI exposes full raw DQL/PromQL with local validation and ranked grouped Top-N (`SORDER BY <alias> DESC SLIMIT <N>`). Notice that `owl.data.query` uses **`dql_namespace`** (not `namespace`):

```bash
# 1. Validate first (omit inline window; relative [5m] conflicts with start_time/end_time)
owl exec owl.data.check_dql -p '{
  "query_text": "M::`agent_runtime`:(sum(`agent_meter_turn_tokens_total`) AS tok) BY `user_name` SORDER BY tok DESC SLIMIT 5",
  "start_time": 1700000000000,
  "end_time": 1700003600000
}' -f json

# 2. Execute (saves JSON result to file.absolutePath; supports query_mode="promql" when dql_namespace="M")
owl exec owl.data.query -p '{
  "dql_namespace": "M",
  "query_text": "M::`agent_runtime`:(sum(`agent_meter_turn_tokens_total`) AS tok) BY `user_name` SORDER BY tok DESC SLIMIT 5",
  "start_time": 1700000000000,
  "end_time": 1700003600000
}' -f json
```

- **Metric wildcard trap (`M::`)**: Metric queries reject `count(*)` — always specify an explicit metric field (e.g., `sum(agent_meter_turn_tokens_total)`).
- Pass `start_time` and `end_time` to `owl.data.check_dql` whenever omitting an inline time window in `query_text`.

## 3. Runnable `POST /api/v1/df/query_data` Example (OpenAPI)

Use `POST /api/v1/df/query_data` (or `query_data_v1`) when you need bucketed time-series (`interval`) or Owl is unavailable:

```json
{
  "queries": [
    {
      "qtype": "dql",
      "query": {
        "q": "L('default')::`nginx`:(count(*)){status >= 500 and status <= 599} BY `host`",
        "timeRange": [1700000000000, 1700000900000],
        "interval": 300,
        "maxPointCount": 2500
      }
    }
  ]
}
```

- **Nest `timeRange` inside `queries[0].query`**: A top-level `timeRange` alone is ignored by standard `L::`/`M::` queries (defaults to 15m); pass `timeRange` inside `queries[0].query` (for `E::` event queries, passing it at both levels ensures compatibility across API versions).
- **Use `interval` instead of inline `[::5m]`**: Passing `[::5m]` inside `q` can raise `ft.DqlParseError`. Pass `'interval': 300` (or `900`) and `'maxPointCount': 2500` in the `query` object.

## 4. Query Guardrails & Pitfalls

1. **Event Center (`E` Namespace — `owl.event.list` vs `E::` DQL)**:
   - `owl.event.list` (`/api/v1/events/abnormal/list`) returns **unrecovered abnormal events only** (`warning`/`error`/`critical`/`fatal`) — it omits `info` audit alerts and recovered events, and returns fields `title`, `status`, `source`, `message`, `time`, `doc_id`.
   - To audit **complete event history** (including `info`, recovered events, and SIEM rules, which store events in `E::` with `df_source = 'security'`, **not** `SL::*`), query `E::*:(<explicit_df_fields>){ `df_source` != 'change' } [<start_s>:<end_s>] ORDER BY time DESC` via `POST /api/v1/df/query_data` with `timeRange` at **both** top-level and `queries[0].query`.
   - Unaggregated `E::` queries cap at **50 rows** per request and return one 2-column series (`['time', '<col>']`) per projected field: zip series by index, recursively split windows whenever `len(rows) >= 50`, and cross-check completeness with `E::*:(count(`__docid`)) BY `df_source``.
2. **Silent 0-Row `order_by` Trap**: Passing an unsupported `order_by` alongside `group_by_clause` in `owl.data.simple_query` / `owl.data.simple_query_file` can silently return 0 rows. Omit `order_by` when grouping (or use CLI `owl.data.query` with `SORDER BY <alias> DESC SLIMIT <N>`).
3. **`re()` vs `match()` & Filter Operators**: In DQL `where_clause` filters, never use `match('a|b')` with a pipe `|` — `match()` is a full-text token operator that treats `|` literally and silently returns 0 rows. Always use `re('.*(a|b).*')`. Because DQL `re()` matches the **full string** (implicitly anchored at both ends), prefix or substring patterns must include `.*` (e.g., `re('^auth_.*')`, not `re('^auth_')` which silently returns 0 rows). Verified filter operators in `owl.data.simple_query` / `owl.data.simple_query_file` also include `field = exists()`, `=~` / `!~`, negated calls (`NOT wildcard(field, 'web-*')`, `NOT match(field, '/api/v1')`, `NOT regexp(field, 'ERR-[0-9]+')`), and unqualified full-text `search('error timeout')` / `query_string('(error OR warn) AND NOT healthcheck')` — do **not** use SQL `LIKE`, infix `CONTAINS`, or Lucene `field:value` syntax.
4. **Unranked `group_by` Pitfall**: `owl.data.simple_query` (MCP) and `owl.data.simple_query_file` (CLI) with `group_by_clause` return **unranked** groups (`group_info.ranked: false`). Querying a 15m window with `limit: 20` can surface low-count background noise instead of the top spike. Filter by the exact sub-window and entity (IP/host/fingerprint) from an alert before concluding — or, on Owl CLI, use `owl.data.query` with `SORDER BY <alias> DESC SLIMIT <N>` for ranked Top-N groups.
5. **100-Row Default Cap & Cursor Pagination**: `owl.data.simple_query` / `owl.data.simple_query_file` default to `limit: 100` (configurable up to `10000` for raw rows in current Owl schemas, whereas some legacy/OpenAPI endpoints cap at `100` per call). Never assume 100 rows is the full dataset — paginate via request `cursor_time` / `cursor_token` (from `data.page_info.next_cursor_time` / `next_cursor_token`) or backward `end_time = min_timestamp - 1` with unique-ID deduplication (`__docid` or request ID).
6. **7-Day Window Limit (`604800000 ms`)**: Single `owl.data.simple_query` / `owl.data.simple_query_file` / `owl.data.query` calls spanning `> 7` days fail parameter validation; chunk multi-day sweeps into `<= 5-day` slices (or `<= 12-hour` slices on high-volume indexes) for both Owl and `/api/v1/df/query_data`.
7. **Monitor Ingestion-Lag Offset**: Programmable checkers commonly query `[event_time - 180s - window, event_time - 180s]` as an ingestion-lag buffer (authoring convention, not platform-enforced). When inspecting raw logs for an alert, query `[event_time - 600s, event_time]` for 5m monitors (or `[event_time - 1200s, event_time]` for 15m monitors) so bursts ending 3–5 minutes before event creation are not missed.
8. **`percentile()` `0–100` Scale Trap**: Use `percentile(field, 95)` or `p95(field)` for P95. Unlike PromQL `quantile(0.95)`, DQL `percentile()` uses a `0–100` percentage scale — passing `0.95` succeeds silently but computes the 0.95th percentile instead of P95.
