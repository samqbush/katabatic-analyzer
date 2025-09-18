# Raw Data & Overnight Causation Dashboard – Implementation Plan

Created: 2025-09-17  
Owner: Internal (Morrison Wind Analyzer)  
Status: Active – Phase 1 COMPLETE; Correlation & Probability (Phase 2 item 4) delivered early; Backfill with rate-limit + resume implemented

## 1. Goal / Purpose
Build a separate Streamlit multi‑page dashboard (NOT on the existing home page) to:
1. Identify and review "good wind days" using raw Ecowitt measurements and derived session metrics.
2. Inspect what happened the preceding night (temperature inversion / cooling, cloud cover, pressure, winds aloft surrogate) using Visual Crossing `weather_data` and existing `overnight_temperature_evolution` logic.
3. Enable exploratory correlation between overnight conditions and morning wind outcomes to refine katabatic prediction logic.

## 2. Key User Questions
| Question | Data Needed | Output Form |
|----------|-------------|-------------|
| Which days had good wing foiling wind? | `wind_data` (06–08 local), `wind_sessions` | Ranked table + filters |
| How strong / consistent was the wind? | session stats, strong event counts | Metrics + distribution plot |
| What was the temperature differential overnight before those days? | `weather_data` (Morrison vs Evergreen) or `overnight_temperature_evolution` | Time series + summary badges |
| Did strong cooling / inversion strength correlate with morning avg wind? | Derived daily aggregates | Scatter + correlation coefficient |
| Are there threshold patterns (e.g., differential > X°C leads to ≥15 mph)? | Aggregate + binning | Conditional probability table |
| Was cloud cover / pressure trend suppressing events? | Cloud cover %, pressure change | Comparative plots / heatmap |

## 3. Data Sources & Existing Tables
Primary tables already in DB (no new table required for Phase 1):
- `wind_data` – 5‑min observations (already flagged: `is_morning_hours`, `is_strong_wind_event`).
- `wind_sessions` – Sustained session summaries (quality, duration, avg/max speed).
- `weather_data` – Hourly Visual Crossing (multiple locations; includes temp, wind, pressure, humidity, cloudcover, conditions, solarradiation; forecast or historical).
- `overnight_temperature_evolution` – Hourly differential evolution (11pm–6am) if previously generated.

Traceability Principle: All new derived metrics will show their formula and link back to raw source rows (by date + time) per project guidance.

## 4. Definitions (Draft – adjustable after first data review)
Good Wind Day (initial classification logic – order of precedence):
1. Morning Avg Wind (06:00–08:00) ≥ 15 mph (ANALYSIS_CONFIG threshold) AND
2. At least one wind session with `quality_rating` in {`good`, `excellent`, `epic`} OR total minutes of strong wind events (`is_strong_wind_event=1`) ≥ 20 minutes.

Enhanced Categories (display only; not stored yet):
- Epic Day: Any session quality `epic` OR morning avg ≥ 20 mph.
- Solid Foiling: Avg 15–19.9 mph AND ≥10 minutes strong wind events.
- Marginal: Avg 12–14.9 mph OR sessions only `marginal`.
- Light: Avg < 12 mph.

Overnight Window for Day D: 23:00 local on D-1 through 06:00 local on D.

Overnight Metrics (per day D):
- `min_temp_differential_c` (Evergreen – Morrison) → more negative = stronger inversion.
- `peak_inversion_hour_local`.
- `cloudcover_avg_pct` (overnight hours; Morrison site primary).
- `pressure_trend_mb` (Morrison pressure 23:00 to 06:00 difference).
- `valley_cooling_rate_c_per_hr` (linear fit or mean delta of Morrison temp).
- `differential_change_rate_c_per_hr` (trend of differential – from `overnight_temperature_evolution` if populated; else computed ad hoc).
- `overnight_wind_along_valley_kph_mean` (Morrison windspeed 23–06).
- `overnight_wind_opposing_kph_mean` (Evergreen; optional comparison).

Morning Outcome Metrics (Day D):
- `morning_avg_wind_mph` (06–08).
- `morning_max_wind_mph`.
- `strong_event_count` (# rows with `is_strong_wind_event=1`).
- `strong_minutes` (count * 5 minutes).
- `session_count`, `best_session_quality`, `total_session_minutes`.

## 5. Derived Metric Computation Strategy
Phase 1: Compute on demand (cached) in Python – NO new persistent daily summary table to avoid premature schema changes.
Potential Phase 2: Add `daily_wind_summary` table once formulas settle (with forward‑populate migration).

## 6. Backfill & Data Acquisition Plan (Start Date: 2025-07-01)
Because user wants analysis from July 1, 2025 forward.

Steps:
1. Determine `start_date = '2025-07-01'`, `end_date = today()`.
2. For each date in range:
   - Ensure morning wind data present: query `wind_data` for date; if missing any 06:00–07:55 slots (expected 25 readings @5-min) trigger Ecowitt historical collection (existing `collect_date_range` interface per day or `collect_single_date`).
   - Ensure overnight weather coverage: fetch Visual Crossing historical for date-1 to date (single API request using existing `collect_historical_weather(date_minus_1, date)` which already returns hourly entries). Store if gaps detected (hours 23,0..6 for both `morrison`, `evergreen`).
3. After populating raw weather_data, optionally generate `overnight_temperature_evolution` entries via a batch function that reuses logic in `OvernightCoolingAnalyzer.calculate_cooling_evolution` and stores with `store_evolution_data` (skip if already exists rows for (date, hour)).
4. Implement resumable progress: maintain last processed date in a lightweight local marker file `data/backfill_state/raw_dashboard_backfill.txt` (not required for normal operation; optional).
5. Rate limiting: Visual Crossing has constraints – reuse existing delay; add per 7 days chunk to avoid large single request (e.g., process 7-day slices).

Edge Cases:
- Missing one location (e.g., Evergreen) → mark differential metrics as null with reason note.
- Partial wind coverage (<60% expected morning readings) → classify `data_quality = 'incomplete'` and exclude from correlation by default (toggle to include).
- API failures mid-backfill → log and continue; present a “gaps remaining” table in UI.

## 7. Page Architecture (Streamlit Multipage)
File: `pages/02_Raw_Data_Causation.py` (prefix numeric to control ordering – existing single page app may need enabling multipage via directory). The main `app.py` remains unchanged.

High-Level Sections (vertical order):
1. Header & Date Range Selector
   - Date picker (start/end) default: max(start_date, today - 30d) to today.
   - Checkbox: Include incomplete days.
   - Button: “Run Backfill From July 1 2025 (Dry Run / Execute)” – with safety confirm.
2. Good Wind Day Summary Table
   - DataFrame with columns: Date, Morning Avg, Morning Max, Strong Minutes, Sessions, Best Quality, Category, Inversion Strength (abs min diff), Peak Inversion Hour, Pressure Trend, Cloudcover Avg.
   - Conditional coloring: categories, inversion magnitude.
3. Day Detail Inspector (when selecting a row)
   - Left: Morning wind 5‑minute chart (threshold line, strong event markers).
   - Right: Overnight differential / temperatures line chart (two temps + differential shaded).
   - Below: Session timeline/segments.
4. Correlation Explorer
   - Scatter: |x|min_temp_differential| vs morning_avg_wind.
   - Scatter: differential_change_rate vs strong_minutes.
   - Box plot: morning_avg_wind grouped by inversion strength buckets (e.g., <1C, 1–1.9C, 2–2.9C, ≥3C absolute).
   - Display Pearson r, Spearman ρ (handle n<3 gracefully).
5. Threshold / Probability Table
   - For each inversion bucket → probability(good_wind_day), median morning_avg_wind.
6. Raw Data Tabs
   - Wind Raw (filtered date range) – minimal query.
   - Overnight Weather (two locations stacked).
   - Evolution (if table populated) else computed.
7. Export
   - CSV export of combined day-level summary + underlying raw for selected days.

Caching: Use `@st.cache_data(ttl=900)` wrappers for expensive daily aggregate functions keyed by (start_date, end_date, include_incomplete, version_tag).

## 8. Core New Python Functions (Proposed)
Add to a new helper module `raw_dashboard_analyzer.py` (justified: cohesive new concern for cross‑table daily aggregation; aligns with instruction to only add a new module if multi-entity logic). Functions:
1. `class RawDataCausationAnalyzer` (depends on `WindDatabase`). Methods:
   - `get_morning_wind_metrics(start_date, end_date)` → DataFrame per day.
   - `get_overnight_metrics(start_date, end_date)` → DataFrame per day (pulls prior night). Falls back to on-the-fly differential calc if `overnight_temperature_evolution` empty.
   - `classify_good_wind_days(wind_df)` → adds category columns.
   - `merge_day_level(wind_df, overnight_df)` → aligned daily summary.
   - `compute_correlations(day_df)` → returns dict of coefficients + sample sizes.
   - `probability_table(day_df)` → bucket summary.
2. Utility inside module (private): `_expected_morning_slot_count()`.

All formulas documented in module docstring referencing raw columns.

## 9. Potential DB Migrations (Deferred for Phase 2)
No immediate schema change. If performance issues observed:
- Add index: `CREATE INDEX IF NOT EXISTS idx_wind_date_morning ON wind_data(date, is_morning_hours)` (already partly covered by existing separate indexes).
- Add a persisted daily summary table with columns mirroring generated metrics.

## 10. Testing / Validation (Deferred Automation)
Automated tests deferred per updated scope. Phase 1 relies on manual validation:
1. Load page with last 14 days – confirm populated table, no errors.
2. Select a known windy day – verify morning chart matches main dashboard values.
3. Select a day lacking Evergreen data – inversion columns blank (no crash).
4. Export CSV – spot check numeric formatting and date ordering.
5. Expand raw data – confirm traceability of a displayed metric (e.g., strong_minutes = count(rows where is_strong_wind_event=1)*5).
6. Large range (>90 days) – warning shown.

Note: Section kept for future reinstatement of automated tests once formulas stabilize.

## 11. Performance Considerations
- All daily aggregation performed in vectorized pandas operations after single bulk query per table & date range.
- Limit default date range to 90 days max; show warning if larger and require confirmation.
- Avoid N+1 by retrieving all required overnight hours in one query: `WHERE datetime BETWEEN (date-1 23:00) AND (date 06:00)` using computed bounds list.

## 12. UX / Visual Conventions
- Keep consistent styling (reuse CSS classes from `app.py` via small import or duplication if multipage isolation requires).
- Use concise tooltips explaining each metric with formula snippet.
- Provide “View Raw Rows” expander for reproducibility (traceability requirement).

## 13. Logging & Transparency
- Log backfill progress: `backfill_raw_dashboard start=YYYY-MM-DD end=YYYY-MM-DD missing_days=N`.
- For each day where metrics incomplete, record reason in an in-memory column `data_quality_note` surfaced in UI tooltip.

## 14. Implementation Phases
Phase 0 (This Plan) – COMPLETE once merged.
Phase 1 (Core Functionality):
1. Add analyzer module (DONE ✅).
2. Implement multipage file with summary table + detail inspector (DONE ✅).
3. Backfill utility (dry run + execute) with rate limit handling & resume state (DONE ✅).

Phase 2 (Analytics Enhancements):
4. Add correlation explorer + probability table (DONE ✅ – implemented early in current release).
5. Optional caching & performance tuning (DEFERRED ⏳).

Phase 3 (Persistence / Optimization):
6. (Optional) Introduce `daily_wind_summary` table + migration/backfill (NOT STARTED).
7. Integrate insights into prediction model tuning (NOT STARTED).

## 15. Risks & Mitigations
| Risk | Impact | Mitigation |
|------|--------|-----------|
| Large historical API pull rate limits | Slow backfill | Chunk by 7 days, resume marker |
| Missing location data breaks differential | Loss of core metric | Null-safe joins + quality flag |
| Classification thresholds need adjustment | Misleading categories | Expose thresholds in UI (read-only now) & iterate |
| Performance with wide date range | Slow UI | Hard cap + confirmation; caching |
| Duplicate logic diverging from home analyzer | Inconsistent metrics | Centralize threshold via `ANALYSIS_CONFIG`; reuse helper functions where feasible |

## 16. Acceptance Criteria (Phase 1) – STATUS: MET ✅
- Separate page appears in sidebar as “Raw Data & Causation” (DONE).
- Daily table loads merged morning + overnight metrics from available data since 2025-07-01 (DONE – subject to raw availability).
- Day detail shows wind timeline & overnight temperature differential (DONE).
- Backfill supports dry run + execute, enforces daily API call cap, persists resume state, halts gracefully on rate limit (DONE).
- Derived values traceable via raw data expanders (DONE – wind & weather raw panes present).
- Manual validation checklist items completed; insufficient data states show informative messages (DONE).

## 17. Open Questions (To Revisit After First Data Review)
1. Should “good wind day” incorporate direction consistency or just speed? (Currently speed + session quality.)
2. Do we need to incorporate gust factor (gust/avg ratio) as a stability measure?
3. Is there value in storing computed differential metrics persistently for model training snapshots?

---
End of Plan.

## 18. Progress Log
| Date (UTC) | Change | Notes |
|------------|--------|-------|
| 2025-09-17 | Analyzer + multipage shell added | Initial Phase 1 scaffold |
| 2025-09-17 | Detail inspector + summary table | Morning & overnight charts working |
| 2025-09-17 | Correlation + probability added | Delivered early (Phase 2 item 4) |
| 2025-09-17 | Initial backfill (dry run) | Scan only, no API calls |
| 2025-09-18 | Executable backfill + rate limit handling | Added `RateLimitExceeded`, resume state file, call cap |
| 2025-09-18 | Plan updated with completion markers | Phase 1 fully complete |

### Current Focus
Stabilize backfill reliability & optionally add caching / performance tuning (Phase 2 item 5).

### Next Recommended Steps
1. Decide whether to persist daily summaries (performance improvement for large ranges).
2. Evaluate necessity of caching heavy queries (`@st.cache_data` already mitigates most user reload cost).
3. Consider extending classification to include directional consistency & gust stability.
4. Add automated regression tests once metrics stabilize (revisit deferred test plan section 10).
