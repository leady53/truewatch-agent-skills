# TrueWatch SIEM Security Rules & DataKit Pipelines

Use this reference when creating, modifying, or debugging TrueWatch SIEM Security Rules (`srul_*`) and DataKit Pipeline scripts (`pl_*`).

## 1. SIEM Security Rules (`srul_*`)

TrueWatch SIEM rules run periodically on the backend to query logs, correlate events, and emit security events via `trigger()`. Security Center supports three detection rule types: **`SIEM`** (logs/events), **`CSPM`** (cloud posture checks), and **`ABA`** (Agent Behavior Analysis). Owl MCP/CLI does **not** expose detection rule CRUD — use OpenAPI `/api/v1/security_rule/*` (see [`openapi-crud.md`](./openapi-crud.md)).

### Console Import Format vs. OpenAPI `POST /api/v1/security_rule/add`

- **Console UI Export / Import JSON** wraps rules inside `{"securityRules": [...]}` with `extend`, `tagInfo`, and `is_disable`.
- **OpenAPI `POST /api/v1/security_rule/add`** expects a **flat single-rule JSON object** with `"type": "siem"` and **rejects** `securityRules`, `extend`, `tagInfo`, `is_disable`, and top-level `status` (nested `jsonScript.checkerOpt.status` is valid and required as the rule's default severity, while `trigger(status=...)` in the script sets each emitted security event's severity).

#### Minimal Runnable OpenAPI `/add` Payload
*(Suggested naming convention: `[Tenant] Platform - Event or Threat Description`)*

```json
{
  "name": "[Prod] Auth - Multiple Failed Logins",
  "desc": "{{Result}}",
  "type": "siem",
  "alertPolicyUUIDs": ["altpl_<policy_uuid>"],
  "jsonScript": {
    "every": "15m",
    "interval": 1800,
    "checkerOpt": {
      "status": "medium",
      "script": "now_s = time_now('s')\nadj_s = now_s + 450\nbucket_s = adj_s - (adj_s % 900)\nwin_end_ns = (bucket_s - 180) * 1000 * 1000 * 1000\nwin_start_ns = (bucket_s - 1080) * 1000 * 1000 * 1000\nq = strfmt(\"L('default')::`auth`:(count(*) AS `cnt`){action = 'login_failed' and time_ns >= %v and time_ns < %v} BY `actor_ip`\", win_start_ns, win_end_ns)\nres = dql(q)\nfor s in res['series'] {\n    ip = ''\n    cnt = 0\n    for elem in s {\n        ip = elem['tags']['actor_ip']\n        cnt = elem['columns']['cnt']\n    }\n    if (cnt >= 10) {\n        trigger(result=strfmt('Brute force suspected from %v (%v failures)', ip, cnt), status='high', dimension_tags={'actor_ip': ip})\n    }\n}"
    }
  }
}
```

#### Ordered OpenAPI Deployment Sequence
1. **Create**: `POST /api/v1/security_rule/add` → returns `uuid` (`srul_*`). Newly created rules start **disabled (`status=2`)**.
2. **Enable**: `POST /api/v1/security_rule/set_disable` with **singular** `{"ruleUUID": "srul_<uuid>", "isDisable": false}`.
3. **Verify**: `GET /api/v1/security_rule/srul_<uuid>/get` to confirm `status`, `alertPolicyUUIDs`, and script. *(Note: Ensure the bound Alert Policy's `alertOpt.alertTarget` uses `"ALL"` with `"df_source": "security"` in `/alert_policy/{uid}/modify_v2` — see [`openapi-crud.md`](./openapi-crud.md). Do **not** pass `"ALL"` in `alertPolicyUUIDs`.)*

### Zero-Overlap Shifted Tumbling Window (Standard for `every: "15m"`)
When a pipeline preserves DataKit ingestion time (`time_ns`, no `default_time()`), overlapping `interval: 1020` (17m) with no upper bound causes duplicate alerts on logs ingested at cycle boundaries. Set outer `interval: 1800` (30m, giving wide tolerance for cron jitter without clipping `bucket - 1080`) and snap inside the script to a half-open 15m window shifted back 180s (3m indexing buffer):
```python
now_s = time_now('s')
adj_s = now_s + 450
bucket_s = adj_s - (adj_s % 900)
win_end_ns = (bucket_s - 180) * 1000 * 1000 * 1000
win_start_ns = (bucket_s - 1080) * 1000 * 1000 * 1000
```
Enforce `time_ns >= <win_start_ns> and time_ns < <win_end_ns>` in `dql(...)` for 0% overlap and 0% gap — assuming each scheduled run fires within `0–450s` after its `:00/:15/:30/:45` boundary (a later start pushes `win_end_ns` closer to real time and narrows the 180s buffer, and a completely missed cycle is not automatically backfilled).

### SIEM Scripting Language
- **DQL Fetching**:
  ```python
  # Dedicated log index with custom columns (always filter + DESC LIMIT)
  logs = dql("L('my-audit-index')::my_audit_source:(message, service, action_type, actor_email){status = 'failure'} ORDER BY time DESC LIMIT 200")

  # Default index
  logs = dql("L::my_source:(message){service = 'auth'} ORDER BY time DESC LIMIT 200")
  ```
  Iterate via `for series in logs["series"] { for elem in series { ... } }`, guarding with `if (!(("columns" in elem) && ("message" in elem["columns"]))) { continue }`.
- **Built-ins**:
  - `load_json(str)` → `(obj, ok_bool)` (always check `ok_bool`).
  - `cast(val, "str" | "int" | "float")`, `len(collection)`, `strfmt(...)`.
  - `match(str, regex)` → `(subgroups, is_match_bool)` (always unpack; use `(?i)` for case-insensitive).
  - `trigger(result=str, status="critical"|"high"|"medium"|"low", dimension_tags=dict)`.
  - For the full Arbiter built-in catalog (e.g., `dql_series_get`, `dql_timerange_get`, `gjson`, `cidr`, `trim`, `lowercase`, `dump_json`, `valid_json`, `url_decode`), query `mdsearch_search` (`path_prefix: "en/security/"`) or consult `https://docs.truewatch.com/en/security/builtin-functions/` (or upstream mirror `https://docs.guance.com/en/security/builtin-functions/`). Test less-common built-ins in the console preview/validator before deploying to production rules.
- **Syntax**: `&&`, `||`, `!`, `if (cond) { ... } elif (cond) { ... } else { ... }` (braces `{}` mandatory), `"key" in dict`, `val == nil`. Arbiter DSL has **no ternary operator (`?:`)** — use explicit `if ... { ... } else { ... }` blocks.
- **Server-Side Filtering + `ORDER BY time DESC LIMIT`**: Never run unfiltered `dql("... ORDER BY time ASC")` on high-volume daily streams — row caps keep the *oldest* events and silently drop recent activity. Push indexed filters into DQL and append `ORDER BY time DESC LIMIT <N>`.
- **Variable-Before-Use & Case-Insensitive Allowlists**: Always compute derived display variables (`ip_label`, `src_display`) **above** `result = (...)` (Arbiter crashes silently on undefined variables before `trigger()`). Use `match(val, "(?i)^...$")` for case-insensitive UPN/path matching, and prefer approved-only allowlists (calibrated from 7d live fleet baselines) over narrow blocklists.

### Reusable SIEM Patterns
1. **Robust Custom Fields + JSON Fallback**: Query indexed columns alongside `message`; read `elem["columns"]["Field"]` first, and fall back to `load_json(msg_raw)` only when `field == nil`.
2. **Polymorphic Field Parsing**: Resolve fields that arrive as dicts in one collector and JSON strings in another:
   ```python
   if (nv != nil) {
       nv_str = cast(nv, "str")
       _, is_json = match(nv_str, "^\\s*[\\{\\[]")
       if (is_json) {
           nv_map, ok = load_json(nv_str)
           if (ok) { nv = nv_map }
       }
   }
   ```
3. **Dynamic Dictionary Iteration**: `for key in dict_obj { val_str = cast(dict_obj[key], "str") ... }`.
4. **Multi-Tenant / Regional Filtering**: On shared indexes, filter by account/service tag or case-insensitive domain/email regex before correlation.

## 2. DataKit Pipelines (`pl_*`)

Pipelines parse, scrub, and enrich incoming raw telemetry before indexing.
- **Local Pipeline**: Runs on the DataKit collector to reduce bandwidth/CPU. On DataKit `< 1.5.0`, local pipeline filenames must match the source name (e.g., `nginx.p` for `source = "nginx"`); on `>= 1.5.0`, pipelines can be mapped explicitly. Remote-synced pipelines live under `<datakit_dir>/pipeline_remote/<category>/`.
- **Central Pipeline**: Runs at the TrueWatch ingestion endpoint; ideal for SaaS logpush, access logs, traces, and synthetics.
- **Common Functions**: `add_pattern()`, `grok()`, `json()`, `default_time()`, `geoip()`, `parse_date()`, `datetime()`, `replace()`.
- **Testing, Validation & Creation**:
  - **Owl Workflow (`sample` → `validate` → `create`)**: Call `owl.pipeline.sample` to fetch up to 3 real workspace records returning ready-to-use `dataType` + `testData`, validate with `owl.pipeline.validate` (raw non-base64 `testData` array: `[{"message": "..."}]` for `dataType="json"`, `["raw line"]` for `message`, `["cpu,host=test usage=1"]` for `line_protocol`), and create new pipelines via `owl.pipeline.create` (after user confirmation).
  - **OpenAPI (`/add`, `/{uid}/modify`, `/batch_set_disable`)**: Modifying or disabling existing pipelines still requires OpenAPI, which expects `testData` as **single-line** base64 with no `\n` breaks (strip `"status"`).
  - **Influx Line Protocol**: `measurement,tag1=val1 field1=1.0,field2=2i,field3="str" <timestamp_ns>`.

### Pipeline Gotchas
1. **Fractional ISO Timestamps**: `datetime(ts, 'rfc3339', ...)` fails on fractional seconds (producing `1970`). Strip fractional seconds with `replace`, extract parts with `grok`, parse with `parse_date(ts, _y, _m, _d, _h, _min, _s, "", "UTC")`, then format via `datetime(ts, 'ns', '%Y/%m/%d %H:%M:%S %z', "UTC")`.
2. **Delayed Batch Log Streams (Omit `default_time()`)**: For push/batch audit streams that arrive 1–3 minutes late, do **not** overwrite `time` with `default_time()`. Preserving DataKit ingestion time (`time_ns`) ensures shifted tumbling-window SIEM rules never miss delayed batches.
3. **Schema-Breaking Log Versions**: When an upstream vendor changes field types between v1 and v2 (e.g., result changing from boolean `true`/`false` to string `"success"`/`"failure"`), route v2 to a separate `source` (e.g., `my_audit_v2`) to prevent index type conflicts and allow zero-downtime migration.
4. **Live Ingestion Verification & `BY` Bake Window**: Passing `owl.pipeline.validate` (`run_error: null`) and seeing `status=0` on `GET /pipeline/{uid}/get` does **not** prove a pipeline executes on live OpenWay traffic (e.g., `"type": "local"` silently skips OpenWay ingestion). Always verify post-deploy logs via DQL (`count(*)` vs `count(*) BY <new_field>` strictly after deploy time), and wait a bake window (`>=` longest monitor `interval`) before adding a newly emitted field to monitor `BY` clauses so pre-pipeline rows do not drop or form blank groups.
5. **Vendor Example — Cloudflare Audit Logs v2 Schema & Noise Quirks**: When enriching Cloudflare Audit Logs v2 in a central pipeline, note that read-only dashboard chart queries (`ResourceProduct = "analytics"`, `Query analytics *`) emit `ActionType = "create"`, automated `system` ACME DCV emits `ResourceProduct = "dns"` while human DNS edits emit `"dns_records"`, and high-value events like `SSO_LOGIN` or `Update Token` emit an empty `ResourceProduct` (`""`). Prefer normalizing empty `ActorType`/`ResourceProduct` into non-empty display fields and classifying exact known noise tuples (`system` ACME `_acme-challenge.*` TXT, `system` `certificates`, `analytics` queries, `system` `rulesets.update`) in the pipeline so monitors can stay fail-open (`ActionType != 'view'`) rather than relying on brittle `ResourceProduct IN [...]` allowlists. When extracting readable target names from `ResourceValue` / `ResourceResponse`, extract named metadata fields (`name`, `type`) only — never dump raw `ResourceValue.content`.
6. **Guarding `cidr()` & `strfmt()` on Non-IP / `nil` Values**: Guard `cidr(ip, ...)` with an IPv4/IPv6 regex (`match('''^([0-9]{1,3}\.){3}[0-9]{1,3}$|^[0-9a-fA-F:]+$''', ip)`) so non-IP strings (`""`, `0.0.0.0`, `AWS Internal`, `*.amazonaws.com`) resolve cleanly without errors. Never pass nullable fields straight into `strfmt("%s (%s)", a, b)` — `nil` renders literally as `%!s(<nil>)`; check `!= nil && != ""` first.
7. **`drop_key()` Ordering & Distinct Missing-Value Sentinels**: Never `drop_key()` an extracted fallback variable (e.g., an embedded `ipaddr` attribute) before downstream enrichment blocks read it — doing so silently turns populated events into `"Unknown"`. Use distinct display sentinels so provider-omitted IPs (e.g., system or internal service events) stay distinguishable from unexpected parse failures (`"Unknown"`).
8. **Coalescing Nullable `BY` Fields After `== nil` Logic**: Missing fields in monitor `BY` clauses render literal `<nil>` in alert templates and can split DQL groups. Coalesce empty fields (e.g., `cluster-scope`, `*`) at the **end** of the pipeline — strictly **after** any `field == nil` detection checks (such as cluster-wide `all_ns` flags or `cluster/ns` concatenation). Never coalesce optional monitor `BY` fields to `""` (empty string) — TrueWatch renders empty `BY` tags as literal `"{{ field }}"` in Jinja alert templates; use a non-empty sentinel like `"-"` instead.
9. **`owl.pipeline.validate` `dataType` (`json` vs `message`)**: Pipelines that parse raw JSON via `json(_, field, out)` require `dataType: "message"` with stringified JSON items in `testData`; passing `dataType: "json"` with object items parses top-level keys directly and leaves `json(_, ...)` extractions `null`.
10. **DataKit `ENV_HTTP_PUBLIC_APIS` Strict Delimiter**: DataKit splits `ENV_HTTP_PUBLIC_APIS` strictly on `,` without trimming whitespace — spaces after commas (e.g., `"/, /v1/write/metric"`) cause `HTTP 403 datakit.publicAccessDisabled`. Setting `ENV_HTTP_PUBLIC_APIS` also overrides defaults, so list every required endpoint explicitly without spaces (e.g., `"/,/v1/ping,/v1/write/logstreaming,/v1/write/metric,/metrics"`).
