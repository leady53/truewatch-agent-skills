# TrueWatch Dashboards Reference

Use this reference when designing, building, deploying, or debugging TrueWatch Dashboard JSON templates — via **Owl CLI** (`owl.dashboard.{list,get,create,replace}`, which are **CLI-only** and not exposed in Owl MCP) or via Console template import / OpenAPI when using MCP.

## 1. 24-Column Responsive Grid Layout

TrueWatch dashboards use a **24-column** grid (`x` spans `0` to `23`):

| Widget Type | Recommended Size | Notes |
| :--- | :--- | :--- |
| **KPI Singlestat Row (Top)** | `w: 6`, `h: 6` | 4 cards per row; ensures legible typography and sparklines. |
| **Split Charts (Sequence / Bar / Pie)** | `w: 12`, `h: 12` | 2 charts per row for side-by-side comparison. |
| **Full-Width Timelines** | `w: 24`, `h: 12` | Best for high-density multi-series time-series. |
| **Audit & Matrix Tables** | `w: 24`, `h: 12` | Prevents horizontal scrolling and column truncation. |

## 2. Common Dashboard JSON Configuration Pitfalls

### A. Monochrome Series Coloring
- **Symptom**: Grouped time-series charts render all lines in identical or faint shades when `query.color = ""`.
- **Fix**: Define explicit high-contrast hex colors in chart `settings` using **both**:
  1. **`settings.alias`** — map all three matching forms so TrueWatch matches regardless of how the series key is formatted:
     ```json
     [
       {"key": "service-a", "alias": "Service A", "color": "#1890FF"},
       {"key": "metric{service: service-a}", "alias": "Service A", "color": "#1890FF"},
       {"key": "metric{\"service\": \"service-a\"}", "alias": "Service A", "color": "#1890FF"}
     ]
     ```
  2. **`settings.colors`** — fallback series binding array:
     ```json
     [
       {"name": "Service A", "color": "#1890FF"},
       {"name": "service-a", "color": "#1890FF"}
     ]
     ```

### B. Singlestat Loading Spinner (Unit Key Mismatch)
- **Symptom**: A Singlestat card spins indefinitely instead of rendering the metric value.
- **Cause**: Mismatch between `query.alias`, `settings.units[0].key`, and `globalUnit`.
- **Fix**:
  1. Set `downsample: "last"` and `isTimeInterval: false`.
  2. Reference the exact `query.alias` in `settings.units`:
     ```json
     "units": [
       {
         "key": "Cache Efficiency",
         "name": "%",
         "unit": "%",
         "units": ["custom", "%"]
       }
     ]
     ```
  3. Remove conflicting `globalUnit` declarations (e.g., `"globalUnit": ["percent", "%"]`).

### C. Multi-Day Gauge Rollup Inflation
- **Symptom**: Gauge snapshot metrics (percentages, utilization, limits) balloon into artificial millions/billions on multi-day ranges.
- **Cause**: Applying `SUM()` to gauge snapshot metrics across multiple intervals or series.
- **Fix**: Use `LAST()` or `MAX()` within downsampling, or partition queries using `series_sum()` across grouped series. Reserve `SUM()` strictly for monotonic counters.
