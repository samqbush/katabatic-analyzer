## AI Assistant Project Instructions (Katabatic Analyzer)
Focused, project-specific guidance for automated coding agents. Keep changes minimal, explicit, and testable.

### Core Principles
1. Never fabricate data: if API/DB returns nothing, surface a clear user-facing message (no placeholders or synthetic rows).
2. Preserve transparency: any derived metric must be traceable to raw fields stored in `wind_data` (add columns only if populated from source or explicitly computed and documented).
3. Edit in place. Do not create parallel modules when extending behavior; extend existing classes (`WindDatabase`, `EcowittCollector`, `WindAnalyzer`, `WindAnalyzerDashboard`) unless a new cohesive concern justifies a file.
4. Keep morning logic authoritative in `ANALYSIS_CONFIG` (threshold, hour window). Duplicate constants are a bug—import from `config.py`.
5. Favor incremental DB migrations inside `_init_database()` (pattern already used). Never drop columns; add + backfill.

### Katabatic Wind Physics (CRITICAL - Never Confuse This)
**Katabatic winds require HIGHER elevation to be COLDER than lower elevation.**
- Cold dense air at higher elevation flows downhill to lower elevation
- Normal temperature gradient (colder with altitude) = GOOD for katabatic winds
- Temperature inversion (warmer with altitude) = BAD for katabatic winds
- Evergreen (7200ft) should be colder than Morrison (5500ft) for optimal katabatic conditions
- Temperature difference calculation: Evergreen - Morrison (negative values = good katabatic potential)

### Architecture Snapshot
Data Flow: Ecowitt API (`data_collector.py`) → normalized records → SQLite (`database.py`) → analysis (`analyzer.py`, `session_analyzer.py`) → presentation (`app.py` Streamlit). Prediction + verification tables: `katabatic_predictions`, `prediction_verifications`; sustained wind sessions: `wind_sessions`.
Key Tables (minimal subset): `wind_data` (primary measurements + flags), `wind_sessions`, `katabatic_predictions`, `prediction_verifications`.
Morning Window: 06:00–08:00 America/Denver; strong event threshold default 15 mph; additional strength tiers computed in analyzer.

**Weather Data Sources**:
- **Historical Analysis & Backfill**: NOAA government stations ONLY (`noaa_weather_collector.py`) using Wheat Ridge 2 CO US (USC00058995) for Morrison area & Evergreen CO US (USC00052790) for higher elevation area
- **Predictions Only**: Visual Crossing API (`weather_collector.py`) for forecast data in prediction workflows within `app.py`
- **Correlation Analysis**: Use only NOAA data to ensure consistent geographic reference points and data quality
- **No Fallback Stations**: Do not fallback to deprecated stations (Chatfield Dam USC00051294, Golden 2 SW USC00052759) or other weather sources

### When Adding Features
Use existing patterns: 
- DB: Add new columns via ALTER in `_init_database()` with safe existence checks (`PRAGMA table_info`). Create indexes mirroring naming convention `idx_<table>_<column>`.
- Analysis: Put new derived trend/stat logic in `WindAnalyzer` unless it's multi-entity (then a focused helper module ending with `_analyzer.py`).
- Dashboard: Add a discrete render method `_render_<feature>()` and invoke from `_render_main_content()` maintaining section separators (`st.markdown("---")`).
- Background/auto tasks: Reuse `_check_and_collect_today()` gating logic; avoid duplicate implicit collection triggers.
- Weather Data: Use NOAA collector (`noaa_weather_collector.py`) for all historical weather analysis with current active stations (Wheat Ridge 2 & Evergreen); use Visual Crossing (`weather_collector.py`) only for predictions within `app.py`

### Conventions & Patterns
- Time Handling: Always convert using helpers in `timezone_utils.py` before classification; never assume UTC offset directly.
- Flag Logic: `is_morning_hours` and `is_strong_wind_event` are determined at insert or downstream analysis—do not recompute ad hoc inside visual components; reuse DB fields or analyzer outputs.
- Strength Categorization: Use `_categorize_event_strength()`; extend there if adding classes.
- Sessions: Access via `session_analyzer.WindSessionAnalyzer`; do not reimplement session duration calculations.
- Prediction Lifecycle: Insert new prediction rows marking previous `is_latest_version=0` when updating; do not overwrite existing rows.

### Testing Guidance
- Place tests in `tests/` mirroring filename (e.g., new module `overnight_cooling_analyzer.py` → `test_overnight_cooling_analyzer.py`).
- Minimal test shape: initialization, one happy-path computation, one empty/no-data branch.
- Use temporary DB (see `test_database.py` fixture pattern with `tempfile.NamedTemporaryFile`).

### Performance & Safety
- Batch inserts: Prefer single `INSERT` loop using `executemany` pattern already present (reuse `insert_wind_data`). Avoid per-row commits.
- Avoid N+1 queries from dashboard methods—fetch bulk DataFrame then slice for display.
- Rate Limiting: Respect existing pacing in collector (sleep/backoff); never introduce parallel API calls unless config-gated.

### Logging & Errors
- Use module logger; log concise context: action + date range + counts. Avoid dumping full payloads.
- User-facing Streamlit errors: concise, actionable (“No wind data for 2025-09-12–2025-09-14; run collection first”).

### Build & Run
- Local env only: `pip install -r requirements.txt`; never suggest global (`-g`) installs.
- Launch dashboard: `streamlit run app.py` (ensure `.env` + credentials). 
- Core scripts: `daily_verification.py` (prediction verification), `quick_export.py`, `export_debug_data.py`.

### Data Export / Transparency
- Any new export must include raw measurement linkage (date + `datetime_local`). Avoid aggregations without underlying counts.
- Keep filenames consistent: snake_case with date range suffix.

### Cleanup & Temporary Artifacts
- Prefix ad hoc debug scripts or logs with `debug_` and document removal in PR description.
- If refactoring a file wholesale, delete the old file in same commit (no duplicates lingering).

### Existing Guidelines (Preserved)
- No mock data; surface real availability issues.
- Reference `docs/api-docs` for endpoint details; ask before inventing parameters.
- Mark completed steps in FEATURE implementation plans (modify `FEATURES/*.md`).

### Quick Decision Checklist (Before Commit)
1. Introduced any duplicate config constant? (Remove & import.)
2. Added DB column migration path & index? (If query-filtered.)
3. Tests cover empty data branch? (Add if missing.)
4. Any new metric traceable to raw field? (Document if computed.)
5. Dashboard section isolated & idempotent? (Re-renders safely.)

Keep instructions concise—update this file immediately when patterns evolve so agents remain aligned.
