# TrueWatch Alert Triage & Forensics

Use this reference alongside [`dql-querying.md`](./dql-querying.md) when classifying Event Center alerts (`owl.event.list` / `owl.event.get`) or preparing forensic log export bundles.

> **Schema Note**: The HTTP/WAF field examples below (`ClientIP`, `EdgeResponseStatus`, `OriginResponseStatus`, `BotScore`, `JA4`, `RayID`) assume a **Cloudflare HTTP Logpush** log schema; adapt field names for your CDN, WAF, or reverse proxy.

## 1. Alert Triage Classification Craft

A suggested verdict taxonomy for security & availability triage:
- **`REAL_ATTACK`**: Malicious scrapers, vulnerability/recon scanners (`.env`, `.git`, `xmlrpc.php`, `/proc/self/environ`), or exploiters from cloud/VPS IPs or non-browser tools (`curl`, `Go-http-client`).
- **`REAL_OUTAGE`**: Genuine backend `5XX` errors affecting legitimate human/app traffic on valid endpoints.
- **`MALICIOUS_SCANNER_FP`**: Malicious scanner probing non-existent paths where the origin returned `503`/`500` instead of `404`, skewing operational error-rate alerts.
- **`FALSE_POSITIVE`**: Benign business traffic (internal microservices, authorized RPC consoles, static asset fan-out, or minor threshold margin spikes).

### Triage Verification Checklist
- **Verify the Live Monitor Filter First**: Fetch the triggering monitor (`owl.monitor.get`) and apply its exact DQL filter predicates when querying raw logs — never attribute an alert to rows the monitor already excluded.
- **Filter by Exact Sub-Window & Top Fingerprint**: Because `owl.data.simple_query` *(MCP)* / `owl.data.simple_query_file` *(CLI)* `group_by` is unranked (see [`dql-querying.md`](./dql-querying.md)), extract the exact trigger window and top IP/UA/fingerprint from the alert message before classifying (or use CLI `owl.data.query` with `SORDER BY <alias> DESC SLIMIT <N>` for ranked Top-N groups).
- **Never Assume a `5XX` Flood Failed**: Edge security event logs often record only blocked/challenged requests (`403`), not allowed `200 OK` traffic. Always query unsampled logs for `ClientIP = '<attacker_ip>' and EdgeResponseStatus = 200` across `±2 hours` around the spike to verify whether any probes succeeded or new shells/files were accessed afterward.
- **Inspect Full `ClientRequestURI` & `Content-Type` + Body Bytes**: Check `ClientRequestURI` (capturing full query strings like `?c=whoami`, `?q=SELECT ...`) alongside `OriginResponseStatus`, `EdgeResponseContentType`, and `EdgeResponseBodyBytes` to distinguish live command execution/file disclosure from SPA catch-all fallbacks (uniform HTML size with `text/html`) or fixed-byte empty-`Content-Type` API stubs.
- **Edge/Origin Timeout Signature (`OriginResponseStatus = 0`)**: On `503`/`504` alerts with `0%` origin hit rate, check `OriginResponseStatus = 0` (integer) to confirm edge-to-origin unreachable/timeout failures rather than cached origin errors.
- **Never Trust `0%` IP Reputation Alone**: Fresh cloud VPS scanners often score `0%` on threat-intel feeds. If origin-pass ratio is high (`> 85%`) or WAF trigger rate `> 0%`, inspect `ClientRequestPath` directly via DQL before marking `FALSE_POSITIVE`.
- **Verify Scanner Ownership**: Treat scanner User-Agents (`Tenable`, `Qualys`, `Nuclei`) as potential attacker spoofing unless the source IP matches your verified authorized-scanner CIDR list.
- **Wait for Real Telemetry**: Never cite generic documentation IPs or guessed `RayID`s before the actual query returns.

## 2. Forensic Log Export Standard

When exporting logs for incident response or external forensic teams:
1. **Expand Scope Beyond the Loudest IP**: Query the full incident window across **all source IPs** hitting the targeted/admin/vulnerable endpoints to capture early reconnaissance (days prior) and post-containment proxy rotations (correlating via TLS fingerprints like `JA4` and ASN/subnet overlap).
2. **Measured Timelines & Raw Sample**: Compute actual measured 5-minute interval counts via `/api/v1/df/query_data` rather than averaging totals across minutes, and pair high-volume floods with a 1,000-row raw sample file.
3. **Suggested Export Bundle Structure**:
   - `00_README_FORENSIC_MANIFEST.txt`: Clean 80-column plain text (readable in any editor — no Mermaid or wide Markdown tables) containing **only objective facts**: log counts, UTC/local timestamps, column definitions, exact filter criteria, and SHA-256 hashes (avoid speculative narratives or AI-filler section labels).
   - `01_Excel_CSV_Logs/`: Numbered `.csv` files (include a `Decoded_Payload_Or_Query` column for URL-decoded query strings).
   - `02_Raw_JSONL_For_SIEM/`: Raw `.jsonl` exports for SIEM ingestion.
4. **Verify on Disk**: Confirm non-empty populated files exist (`ls -lh` on macOS/Linux or `Get-ChildItem` in PowerShell) before reporting an export is ready.
