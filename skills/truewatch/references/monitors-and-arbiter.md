# TrueWatch Monitors & Arbiter DSL Authoring Guide

Use this reference when creating, tuning, or debugging TrueWatch Monitors (`rul_*`) — both `simpleCheck` and `programmableCheck` (Arbiter DSL).

## 1. Choosing the Right Detection Layer

| Layer | Best For | When to Avoid |
| :--- | :--- | :--- |
| **`simpleCheck` Monitor (`rul_*`)** | Single-metric/log count thresholds, `noData` silence/heartbeat checks, straightforward status/field filters. | Multi-query ratios, dynamic top-N breakdowns, custom alert deep links. |
| **`programmableCheck` Monitor (`rul_*`)** | Multi-query ratios (e.g., 5XX error rate = `errors / total`), top-N offender breakdowns, dynamic URLs, cross-checks inside one evaluation. | Multi-stage stateful correlations across heterogeneous log sources. |
| **SIEM Security Rule (`srul_*`)** | Stateful multi-event correlations, JSON payload parsing with fallback, shifted zero-overlap audit windows. | High-frequency 1m–5m volumetric traffic thresholds. |

**Best Practice**: When your workspace already has proven `programmableCheck` monitors, list them (`owl.monitor.list`), fetch one (`owl.monitor.get`), and adapt only the query filter, thresholds, or breakdown fields. In a new workspace, start from the minimal templates below.

## 2. Minimal Starter Templates

### A. Creating a `simpleCheck` Monitor (`POST /api/v1/checker/add` or `owl.monitor.upsert`)
```json
{
  "type": "simpleCheck",
  "title": "[App] High 5XX Error Count on {{ host }}",
  "every": "5m",
  "interval": 300,
  "groupBy": ["host"],
  "targets": [
    {
      "alias": "Result",
      "dql": "L('default')::`nginx`:(count(*)){status >= 500 and status <= 599} BY `host`",
      "qtype": "dql"
    }
  ],
  "checkerOpt": {
    "infoEvent": false,
    "rules": [
      {
        "conditionLogic": "and",
        "conditions": [{ "alias": "Result", "operands": ["50"], "operator": ">=" }],
        "status": "error"
      },
      {
        "conditionLogic": "and",
        "conditions": [{ "alias": "Result", "operands": ["10"], "operator": ">=" }],
        "status": "warning"
      }
    ]
  },
  "message": "Host {{ host }} recorded {{ Result }} 5XX responses in the last 5m."
}
```
- When using `owl.monitor.upsert`, pass this object as `json_script` (omitting `subUri`), plus optional `alert_policy_uuids` and `status: 0`.
- When using `POST /api/v1/checker/add`, wrap it under `{"jsonScript": ..., "extend": {}, "alertPolicyUUIDs": ["altpl_<policy_uuid>"]}` (`"extend": {}` works for API-created monitors; Studio UI populates visual-editor query metadata inside `extend`).
- **`simpleCheck` Template Variables & Empty-String `BY` Guards**: `simpleCheck` alert templates only resolve `{{ field }}` variables present in the DQL `BY` clause (secondary `last()` projections do not populate group template tags). TrueWatch can render an empty-string (`""`) `BY` dimension tag as the literal string `"{{ field }}"` in alert templates, bypassing standard truthy and `not in ['<nil>', '-', '']` checks. Never initialize optional `BY` fields to `""` in pipelines (coalesce to `"-"` instead), and guard optional `BY` fields in templates with `{% if field and field not in ['<nil>', '-', '', '{{ field }}'] %}` (and wrap `"IP · Label"` formatting accordingly to avoid leading `" · Unknown"`).

### B. Minimal `programmableCheck` (Arbiter DSL) Skeleton
```python
time_range_second = 300
now_time = time_now('s')
start_time = (now_time - 180 - time_range_second) * 1000 * 1000 * 1000
end_time = (now_time - 180) * 1000 * 1000 * 1000

# Ensure the DQL lookback covers at least time_range_second + 180s (e.g., [15m] or explicit time_ns bounds)
q = strfmt("L('default')::`nginx`:(count(*) AS `cnt`){status >= 500 and time_ns >= %v and time_ns < %v} BY `host`", start_time, end_time)
res = dql(q)

for s in res['series'] {
    host = ''
    cnt = 0
    for elem in s {
        host = elem['tags']['host']
        cnt = elem['columns']['cnt']
    }
    if (cnt >= 50) {
        trigger(
            result=cnt,
            status='error',
            dimension_tags={'host': host},
            related_data={'host': host, 'count': cnt}
        )
    }
}
```
- Reference `{{ related_data.host }}` and `{{ related_data.count }}` inside `jsonScript.message`.
- **High-Cardinality `BY` Burst & Overlap Trap**: Grouping `simpleCheck` `BY` a per-event unique field (timestamp, resource ID, or audit ID) turns a single multi-record burst into N separate alert cards — and when `interval > every`, also causes `interval / every` duplicate alerts per event. Prefer grouping by `(actor, source, product, action)` with `×{{ Result }}` count, or match `interval = every` if per-event grouping is explicitly required.
- **Silence (`noData`) Calibration**: Always match `noDataInterval = interval` when using `noDataAction: "checkAs0"`, and set the lookback window to `>= 2×` the max observed 7-day quiet gap (measured via 1h buckets) to avoid overnight/weekend false alarms.
- **Snapshot-Polled Alert Dedup (`programmableCheck`)**: For collectors that repeatedly poll active alerts (e.g., Graph Security Alerts), query a shifted zero-overlap `curr` window and subtract alert `id`s seen in a 24h `prior` query (`seen_ids = {}`) so each new alert fires once without requiring ISO-8601 date parsing in Arbiter.

## 3. Arbiter DSL Compilation & Syntax Rules

1. **Timestamps (`time_now('s')`)**: Always use `time_now('s')` (with `- 180` ingestion buffer). **FORBIDDEN**: `NOW()` (fails with `unsupported func: NOW`).
2. **Single-Line `strfmt(...)` Templates**: Keep `strfmt("...", ...)` on a single line. Literal newlines inside double-quoted strings trigger `unterminated quoted string within lexString`.
   - **Percent-Encoding Trap (`%2`)**: Never embed literal `%2` (such as `%2[eE]env`) inside a `strfmt("...", ...)` format template; store the regex in a plain Arbiter string variable and interpolate it via `%v`.
3. **Regex Escaping (Go Lexer Rules)**:
   - Arbiter string literals are lexed with Go rules. Any backslash preceding a non-standard escape (`\.`, `\+`, `\-`, `\*`) causes a fatal compile error (`unknown escape sequence`). Double-escape inside Arbiter string literals: `match(hostname, 'example\\.com$')`.
   - **Python `re.sub()` Trap**: When templating Arbiter scripts in Python, never pass a replacement string containing backslashes directly to `re.sub(pattern, repl, script)` — pass a callable: `re.sub(pattern, lambda _: repl, script)`.
   - **Pre-Flight Escape Linter**: Scan every script line with `(?<!\\)\\[^"'\\abfnrtv0-7xuU]` before deploying.
4. **Regex Tuple Unpacking**: Always unpack: `_, ok = match(x, '...')`. Never index directly (`match(...)[1]`).
5. **DQL `re()` vs `match()`**:
   - In DQL `where` clauses, never use `match('a|b')` with `|` (`match()` treats `|` literally and returns 0 rows). Use `re('.*(a|b).*')`.
   - **Scope difference**: `simpleCheck` OpenAPI rejects match-all leading wildcards (`wildcard('*/*')`, `re('.*/.*')` → `HTTP 406`), whereas `programmableCheck` Arbiter `dql()` strings allow `re('.*pattern.*')`.
   - **Escaping context**: In `owl.data.simple_query` / `owl.data.simple_query_file` JSON arguments, the decoded DQL string has one backslash `\.` (written `\\.` in raw JSON text); inside Arbiter `strfmt("...")` string literals, Go-lexing requires `\\.` in the script itself.
6. **DQL List Type Homogeneity**: Elements in `in [...]` must have identical types: `ClientASN not in [64512]` (integer), `ClientIP not in ['192.0.2.1', '198.51.100.2']` (quoted strings).
7. **Empty-Series Safe Reads**: Initialize `cnt = 0` and iterate `for s in res['series'] { for elem in s { cnt = elem['columns']['Col'] } }` instead of calling `len(...)` or indexing `res['series'][0][0]` directly, as empty results raise runtime exceptions.
8. **Summary Fields & Deep-Link Parity**: Never define summary breakdown fields contradicting the monitor's DQL filter; align denominators across the full `[start_time, end_time]` window; mirror core filter predicates into any linked log query so log links match the triggering cohort.
9. **Conditional Secondary Lookups & Safe Interpolation**: When a `programmableCheck` enriches triggering events with a wider-window `dql("... [24h] ...")` or `[7d]` lookup, collect candidates first and run secondary queries only inside `if (len(candidates) > 0)` so quiet ticks execute a single query. Validate any extracted ID with `match(id, "^[0-9a-fA-F-]+$")` before `strfmt` interpolation into DQL, and strip JSON-encoded quotes via proven `match(val, '^"(.*)"$')` rather than assuming unverified string builtins.
10. **Float Division for Percentages (`* 100.0`)**: Dividing two integer counts (`(cnt / total) * 100`) performs `int64` integer division — truncating fractional shares (`1/2 → 0`) and causing Go `strfmt('%.2f%%', pct)` to render `%!f(int64=100)%`. Always force float arithmetic first: `pct = (cnt * 100.0) / total`.

## 4. Webhook & Chat Notification Formatting Hygiene

Different notification targets format payloads differently (e.g., Slack `mrkdwn` does **not** render `<br>`, Microsoft Teams supports Markdown/Adaptive Cards, and Email renders standard HTML/Markdown). If your workspace delivers monitor alerts to **Lark (Feishu)** webhook cards *(as of v1.2.2 / 2026-12)*:
- **Flat Inline Bullets**: Render breakdown fields as top-level bullets (`• **Field**: ...`, `• **Field #2**: ...`) — avoid nested `- ` sub-bullets or `\t` tabs.
- **Inline `<br>` Spacing**: Lark collapses `\n\n` to zero space and turns standalone `<br>` lines into multi-line gaps. Attach `<br>` inline at line ends (`...<br>\n{{ related_data.summary }}<br>`) and keep interpolated summary blocks free of leading `\n\n`.
- **8 KB Card Payload Budget**: Lark truncates markdown around 8,192 characters. Keep alert messages within 2,500–5,500 characters by omitting long custom column URL parameters from log links, formatting timestamps as `%.0f,%.0f`, and rendering header rates as plain percentages (`strfmt('%.2f%%', rate)`).
- **Lark Card 1.0 (`lark_md`) — No Backticks & Link-Label Sanitization**: TrueWatch sends alerts to Lark using **Card 1.0 `lark_md`** *(as of v1.2.2 / 2026-12)*, which does **not** render `` `inline code` `` — backticks print literally as raw `` ` `` characters on mobile and desktop and provide no escaping. Render structured fields (IPs, emails, actors, event names, resources) as plain text; when sanitizing untrusted HTTP fields (paths, User-Agents) inside `[label](url)` Markdown links in Arbiter or a DataKit Pipeline, replace `[` `]` with ASCII `{` `}` (and validate values against a strict allowlist such as `^[a-zA-Z0-9._:/-]+$` before interpolating into URL query parameters) to prevent Markdown link injection without the wide visual spacing artifacts caused by CJK fullwidth punctuation.
- **Recommended Concise Titles**: Keep alert titles short (~60 chars, e.g., `[Platform] <What happened>`) and place actors, IPs, and volatile counts (`×{{ Result }}`) in the card body to avoid wrapping and chat-preview truncation.

## 5. SecOps & Web/WAF Monitor Craft

> **Schema Note**: The examples below assume a **Cloudflare HTTP Logpush** schema (`ClientRequestHost`, `EdgeResponseStatus`, `BotScore`, `CacheCacheStatus`, `JA4`); adapt field names to your CDN/WAF log schema.

- **Anti-Spoofing User-Agent Policy**: Never whitelist vulnerability scanners (`Tenable`, `Qualys`, `Nuclei`, `Nessus`) by User-Agent alone — verify authorized scanner CIDRs from your firewall/CDN IP list (validating regex boundaries with Python `ipaddress`), and require owner confirmation before whitelisting crawlers/unfurlers.
- **Dual-Condition RPC Whitelisting**: For non-browser internal consoles/SDKs triggering low `BotScore` or WAF ML rules, bind **Host + Path + User-Agent** rather than UA or Path alone.
- **Cross-Pillar Parity Audit**: Whenever adding an exclusion to one monitor pillar (e.g., WAF Attack), audit sibling pillars (Bot, Recon, High Error Rate) against live logs so the same traffic does not trigger a neighboring monitor.
- **CMS / WordPress & Edge-Cached Asset Hygiene**:
  - Never exclude `/wp-content`, `/wp-includes`, or `/wp-admin` broadly in Recon or Error monitors; target explicit exploit files (`wp-config|xmlrpc|wp-login`) and exclude only benign entrypoints (`/index.php`, `/wp-admin/admin-ajax.php`, `/wp-cron.php`), paired with `(EdgeResponseStatus >= 400 or (BotScore >= 1 and BotScore <= 29))` (always include `BotScore >= 1` so unscored `BotScore = 0` traffic is not misclassified).
  - In Bot monitors, exclude strictly edge-cached static assets (`CacheCacheStatus = 'hit'` + `.css`, `.js`, `.woff2?`, `.svg`, `.png`, `.jpe?g`, `.webp`, `.ico`) to cut static fan-out noise without blinding origin-hitting scrapers.
- **Recon Outage-Bleed Isolation**: In low-`BotScore` (`1..29`) `5XX` recon branches, exclude edge/origin/SSL timeout codes (`521–526`), root `/` `502` polling, and synthetic probe IPs, and cross-check human `BotScore >= 30` error rates so outages page `High Error Rate` instead of `Recon`.
- **Telemetry-Driven Host Scoping & Pre-Onboarding Gate**: Before adding hosts to a shared monitor, run a 7-day bucketed query (`interval: 300` / `900`) via `/api/v1/df/query_data` to confirm active traffic, check peak bot/WAF volume against thresholds, and guard chronic broken endpoints.

## 6. 5-Step Verification Workflow

1. **Snapshot**: Save pre-change `GET /checker/{uuid}/get` JSON to a timestamped backup.
2. **Live Historical Backtest**: Run a quick 15m live smoke test via `owl.data.simple_query` *(MCP)* or `owl.data.simple_query_file` / `owl.data.query` *(CLI)* (`namespace='L'`) to confirm benign traffic drops below Warning while real anomalies remain above threshold; for security detections, backtest against at least **30 days** of live traffic (or full available retention if `< 30d`).
3. **Zero-Leak Exclusion Check**: For any new IP/ASN/path exclusion, query `<target_criteria> and <excluded_entity> and (<monitor_dql_filter>)` and assert `0` rows returned.
4. **Post-Deploy Verification**: Re-fetch via `/get` to verify `alertPolicyInfos` and `status in [0, 2]`, verify template variable parity (`{{ related_data.<var> }}` tokens exist in `trigger(..., related_data={...})`), check balanced quotes/parentheses, and confirm `0` fault events in Event Center (`owl.event.list`) after the next scheduled tick.
5. **Zero-Hit Positive-Control Gate**: Before deploying any new detection that backtests to `0` hits (e.g., Cloud IAM persistence), run a service-level positive control (`count(*)` for that cloud/IAM service over 30d) to verify upstream logs actually ingest — `0` hits alone cannot distinguish "quiet estate" from "not ingested". Apply the same check when auditing **existing** `status = 0` monitors that show `0` recent events (e.g., run `SHOW_MEASUREMENT()` for metric monitors or `count(*)` on the upstream source) — an enabled monitor with zero alerts can mask a broken collector.
