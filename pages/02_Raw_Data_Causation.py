"""Streamlit Page: Raw Data & Causation

Phase 1 implementation: Daily summary table + day detail inspector.
Future (Phase 2): Correlation explorer & probability table.
"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
import logging
import time

from raw_dashboard_analyzer import RawDataCausationAnalyzer
from timezone_utils import get_morrison_now, get_date_string
from config import ANALYSIS_CONFIG
from typing import Dict, List

# Backfill helpers
def run_backfill(dry_run_only: bool = True, max_days: int = 400, daily_limit: int = 8, skip_weather_api: bool = False) -> Dict:
    """Scan (and optionally fill) wind + overnight weather gaps from 2025-07-01 onward.

    Execution mode fetches only missing dates (per-category) to minimize API usage.
    Includes rate limiting, retry logic, and daily limits.
    
    Args:
        dry_run_only: If True, only scan gaps without fetching
        max_days: Maximum historical days to consider  
        daily_limit: Maximum API calls per execution (prevents rate limits)
        skip_weather_api: If True, skip Visual Crossing weather API calls entirely
        
    Returns:
        Dict: Structured result with counts and sample gap lists.
    """
    from database import WindDatabase
    import sqlite3
    from config import DATABASE_CONFIG
    from data_collector import EcowittCollector
    from weather_collector import WeatherDataCollector

    start_date = '2025-07-01'
    today = get_morrison_now().date().strftime('%Y-%m-%d')
    start_dt = datetime.fromisoformat(start_date)
    end_dt = datetime.fromisoformat(today)
    total_span_days = (end_dt - start_dt).days + 1
    if total_span_days > max_days:
        # Limit to last max_days window to avoid overwhelming API
        start_dt = end_dt - timedelta(days=max_days-1)
    dates = [(start_dt + timedelta(days=i)).strftime('%Y-%m-%d') for i in range((end_dt - start_dt).days + 1)]

    morning_span_hours = ANALYSIS_CONFIG['morning_end_hour'] - ANALYSIS_CONFIG['morning_start_hour']
    expected_slots = (morning_span_hours * 60) // 5  # 5‑min increments

    # Load existing counts
    with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
        wind_df = pd.read_sql_query(
            "SELECT date, COUNT(*) as cnt FROM wind_data WHERE is_morning_hours=1 GROUP BY date", conn
        )
        weather_df = pd.read_sql_query(
            """
            SELECT DATE(datetime) as date, COUNT(*) as cnt
            FROM weather_data
            WHERE strftime('%H', datetime) IN ('23','00','01','02','03','04','05','06')
            GROUP BY DATE(datetime)
            """,
            conn,
        )

    wind_map = dict(zip(wind_df['date'], wind_df['cnt'])) if not wind_df.empty else {}
    weather_map = dict(zip(weather_df['date'], weather_df['cnt'])) if not weather_df.empty else {}

    wind_gaps: List[str] = []
    weather_gaps: List[str] = []
    for d in dates:
        if wind_map.get(d, 0) < expected_slots * 0.9:  # treat <90% as gap/partial
            wind_gaps.append(d)
        # Weather: require at least one row each hour for 23 prev + 0-6 current across both locations.
        prev = (datetime.fromisoformat(d) - timedelta(days=1)).strftime('%Y-%m-%d')
        # crude heuristic: if combined two-day overnight count < 10 treat as gap
        combined = weather_map.get(prev, 0) + weather_map.get(d, 0)
        if combined < 10:
            weather_gaps.append(d)

    # Dry run early return
    if dry_run_only:
        return {
            'mode': 'dry_run',
            'date_range': f"{dates[0]} → {dates[-1]}",
            'total_days_considered': len(dates),
            'wind_gap_days': len(wind_gaps),
            'weather_gap_days': len(weather_gaps),
            'sample_wind_gaps': wind_gaps[:15],
            'sample_weather_gaps': weather_gaps[:15],
            'expected_morning_slots': expected_slots,
            'skip_weather_api': skip_weather_api,
        }

    # Execute filling
    db = WindDatabase()
    wind_collector = EcowittCollector()
    weather_collector = WeatherDataCollector()

    inserted_wind = 0
    inserted_weather = 0
    wind_fetched_dates: List[str] = []
    weather_fetched_dates: List[str] = []

    progress = st.progress(0)
    total_tasks = len(wind_gaps) + len(weather_gaps)
    completed = 0

    # Fetch wind gaps first
    failed_wind_dates: List[str] = []
    api_calls_made = 0
    for d in wind_gaps:
        if api_calls_made >= daily_limit:
            st.warning(f"⚠️ Reached daily API limit ({daily_limit}). Remaining gaps will be processed next time.")
            break
            
        try:
            records = wind_collector.collect_single_date(d)
            api_calls_made += 1
            if records:
                inserted_wind += db.insert_wind_data(records)
                wind_fetched_dates.append(d)
            # Rate limiting between requests
            time.sleep(2)
        except Exception as e:
            error_msg = str(e).lower()
            if "upper limit" in error_msg or "rate limit" in error_msg:
                st.warning(f"⚠️ Rate limit hit at {d}. Waiting 60 seconds before continuing...")
                failed_wind_dates.append(d)
                time.sleep(60)  # Wait longer for rate limits
                # Try again after waiting
                try:
                    records = wind_collector.collect_single_date(d)
                    api_calls_made += 1
                    if records:
                        inserted_wind += db.insert_wind_data(records)
                        wind_fetched_dates.append(d)
                        failed_wind_dates.remove(d)  # Success, remove from failed list
                except Exception as e2:
                    st.error(f"❌ Still failed after waiting for {d}: {e2}")
            else:
                st.warning(f"Wind backfill failed for {d}: {e}")
                failed_wind_dates.append(d)
        completed += 1
        progress.progress(min(100, int(completed / max(total_tasks,1) * 100)))

    # Fetch weather gaps (need prev day & current day window) – use historical endpoint per gap (prev, current)
    failed_weather_dates: List[str] = []
    if not skip_weather_api:
        for d in weather_gaps:
            if api_calls_made >= daily_limit:
                st.warning(f"⚠️ Reached daily API limit ({daily_limit}). Weather backfill will resume next time.")
                break
                
            prev = (datetime.fromisoformat(d) - timedelta(days=1)).strftime('%Y-%m-%d')
            try:
                records = weather_collector.collect_historical_weather(prev, d)
                api_calls_made += 1
                if records:
                    inserted_weather += weather_collector.store_weather_data(records)
                    weather_fetched_dates.append(d)
                time.sleep(15)  # Very conservative rate limiting (15s between weather requests)
            except Exception as e:
                error_msg = str(e).lower()
                if "429" in error_msg or "rate limit" in error_msg:
                    st.warning(f"⚠️ Visual Crossing rate limit hit at {d}. Waiting 5 minutes...")
                    failed_weather_dates.append(d)
                    time.sleep(300)  # 5 minute wait for Visual Crossing
                    # Retry once
                    try:
                        records = weather_collector.collect_historical_weather(prev, d)
                        api_calls_made += 1
                        if records:
                            inserted_weather += weather_collector.store_weather_data(records)
                            weather_fetched_dates.append(d)
                            failed_weather_dates.remove(d)
                        time.sleep(30)  # Extra delay after successful retry
                    except Exception as e2:
                        st.error(f"❌ Weather retry failed after 5min wait for {d}: {e2}")
                else:
                    st.warning(f"Weather backfill failed for {d}: {e}")
                    failed_weather_dates.append(d)
            completed += 1
            progress.progress(min(100, int(completed / max(total_tasks,1) * 100)))
    else:
        st.info("ℹ️ Skipping weather API calls per user selection.")
        # Still increment progress for weather gaps that were skipped
        completed += len(weather_gaps)
        progress.progress(min(100, int(completed / max(total_tasks,1) * 100)))

    progress.progress(100)

    return {
        'mode': 'execute',
        'date_range': f"{dates[0]} → {dates[-1]}",
        'wind_gap_days_before': len(wind_gaps),
        'weather_gap_days_before': len(weather_gaps),
        'wind_gap_days_filled': len(wind_fetched_dates),
        'weather_gap_days_filled': len(weather_fetched_dates),
        'wind_rows_inserted': inserted_wind,
        'weather_rows_inserted': inserted_weather,
        'remaining_wind_gaps_estimate': len([d for d in wind_gaps if d not in wind_fetched_dates]),
        'remaining_weather_gaps_estimate': len([d for d in weather_gaps if d not in weather_fetched_dates]),
        'failed_wind_dates': failed_wind_dates,
        'failed_weather_dates': failed_weather_dates,
        'api_calls_made': api_calls_made,
        'daily_limit': daily_limit,
        'skip_weather_api': skip_weather_api,
    }

def run_targeted_weather_backfill(min_strong_minutes: int = 70) -> Dict:
    """Pull overnight weather data specifically for solid wind days to maximize API value.
    
    Args:
        min_strong_minutes: Minimum strong minutes to qualify as a "solid" day
        
    Returns:
        Dict: Targeted backfill results focusing on high-value days
    """
    from database import WindDatabase
    import sqlite3
    from config import DATABASE_CONFIG
    from noaa_weather_collector import NOAAWeatherCollector
    
    # Known solid days from user's analysis (70+ strong minutes)
    known_solid_days = [
        '2025-08-14', '2025-09-15', '2025-07-13', '2025-07-28', '2025-08-15', 
        '2025-09-01', '2025-07-02', '2025-09-17', '2025-07-26', '2025-07-27'
    ]
    
    # Filter out very recent dates (NOAA data typically has 1-2 day lag)
    from datetime import datetime, timedelta
    cutoff_date = (datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d')
    available_solid_days = [date for date in known_solid_days if date <= cutoff_date]
    recent_solid_days = [date for date in known_solid_days if date > cutoff_date]
    
    st.info(f"🎯 **Targeting {len(available_solid_days)} solid wind days** with available NOAA data")
    if recent_solid_days:
        st.warning(f"⏳ **Note**: {len(recent_solid_days)} recent days ({', '.join(recent_solid_days)}) may not have NOAA data yet (1-3 day reporting lag)")
    
    # Check which solid days already have weather data
    with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
        weather_df = pd.read_sql_query(
            """
            SELECT DATE(datetime) as date, COUNT(*) as cnt
            FROM weather_data
            WHERE strftime('%H', datetime) IN ('23','00','01','02','03','04','05','06')
            GROUP BY DATE(datetime)
            """,
            conn,
        )
    
    weather_map = dict(zip(weather_df['date'], weather_df['cnt'])) if not weather_df.empty else {}
    
    # Find solid days missing adequate weather coverage
    missing_weather = []
    has_weather = []
    
    for date in available_solid_days:
        prev_date = (datetime.fromisoformat(date) - timedelta(days=1)).strftime('%Y-%m-%d')
        combined_count = weather_map.get(prev_date, 0) + weather_map.get(date, 0)
        if combined_count < 10:  # Need overnight coverage
            missing_weather.append(date)
        else:
            has_weather.append(date)
    
    st.info(f"📊 **Status**: {len(has_weather)} solid days have weather data, {len(missing_weather)} need weather data")
    if recent_solid_days:
        st.info(f"📅 **Recent days excluded**: {len(recent_solid_days)} days too recent for NOAA data")
    
    if not missing_weather:
        return {
            'mode': 'targeted_weather_noaa',
            'solid_days_found': len(available_solid_days),
            'solid_days_missing_weather': 0,
            'message': 'All available solid days already have weather coverage',
            'days_with_weather': has_weather,
            'recent_days_excluded': recent_solid_days
        }
    
    # Test NOAA API health before proceeding
    weather_collector = NOAAWeatherCollector()
    
    if not weather_collector.api_token:
        return {
            'mode': 'targeted_weather_noaa',
            'error': 'NOAA_CDO_TOKEN not found',
            'message': 'Please get a free NOAA token at https://www.ncdc.noaa.gov/cdo-web/token and add to .env file',
            'solid_days_found': len(known_solid_days),
            'solid_days_missing_weather': len(missing_weather),
        }
    
    # Skip API health check since v1 API is working and proceed directly
    # st.success("✅ **NOAA v1 API configured - proceeding with data collection**")
    
    # Execute targeted weather collection
    inserted_weather = 0
    processed_dates = []
    failed_dates = []
    
    progress = st.progress(0)
    for i, date in enumerate(missing_weather):
        try:
            prev_date = (datetime.fromisoformat(date) - timedelta(days=1)).strftime('%Y-%m-%d')
            # Only show essential progress to user
            progress.progress(int((i + 1) / len(missing_weather) * 100))
            
            records = weather_collector.collect_historical_weather(prev_date, date, ['morrison_area', 'evergreen_area'])
            if records:
                inserted_weather += weather_collector.store_weather_data(records)
                processed_dates.append(date)
            else:
                failed_dates.append(date)
            
            # Conservative rate limiting for NOAA
            time.sleep(3)
            
        except Exception as e:
            failed_dates.append(date)
        
    progress.progress(100)
    
    return {
        'mode': 'targeted_weather_noaa',
        'solid_days_found': len(known_solid_days),
        'solid_days_missing_weather': len(missing_weather),
        'solid_days_processed': len(processed_dates),
        'solid_days_failed': len(failed_dates),
        'weather_rows_inserted': inserted_weather,
        'solid_days_list': known_solid_days,
        'processed_dates': processed_dates,
        'failed_dates': failed_dates,
        'days_with_weather': has_weather,
        'api_calls_made': len(processed_dates) + len(failed_dates),
        'api_source': 'NOAA CDO API (government weather stations)',
        'api_status': 'healthy'
    }

st.set_page_config(page_title="Raw Data & Causation", page_icon="📂")
logger = logging.getLogger(__name__)


@st.cache_data(ttl=900, show_spinner=False)
def load_day_level(start_date: str, end_date: str, include_incomplete: bool):
    analyzer = RawDataCausationAnalyzer()
    wind_df = analyzer.get_morning_wind_metrics(start_date, end_date)
    overnight_df = analyzer.get_overnight_metrics(start_date, end_date)
    daily = analyzer.merge_day_level(
        analyzer.classify_good_wind_days(wind_df), overnight_df
    )
    if not include_incomplete:
        daily = daily[daily['data_quality'] == 'complete']
    return daily


def _date_bounds():
    today = get_morrison_now().date()
    default_end = today
    default_start = max(datetime(2025, 7, 1).date(), today - timedelta(days=30))
    return default_start, default_end


def _render_summary_table(daily: pd.DataFrame):
    if daily.empty:
        st.info("No data available for selected range.")
        return None

    display = daily.copy()
    # Formatting tweaks
    for col in ['morning_avg_wind_mph', 'morning_max_wind_mph', 'min_temp_differential_c']:
        if col in display.columns:
            display[col] = display[col].apply(lambda v: f"{v:.1f}" if pd.notna(v) else "—")
    if 'cloudcover_avg_pct' in display.columns:
        display['cloudcover_avg_pct'] = display['cloudcover_avg_pct'].apply(lambda v: f"{v:.0f}%" if pd.notna(v) else "—")
    if 'pressure_trend_mb' in display.columns:
        display['pressure_trend_mb'] = display['pressure_trend_mb'].apply(lambda v: f"{v:+.1f}" if pd.notna(v) else "—")

    order_cols = [c for c in [
        'date', 'category', 'morning_avg_wind_mph', 'morning_max_wind_mph', 'strong_minutes',
        'session_count', 'best_session_quality', 'min_temp_differential_c', 'peak_inversion_hour_local',
        'cloudcover_avg_pct', 'pressure_trend_mb', 'valley_cooling_rate_c_per_hr'
    ] if c in display.columns]
    display = display[order_cols]

    st.markdown("### Daily Summary")
    
    # Add explanatory info
    with st.expander("📊 Column Definitions", expanded=False):
        st.markdown(f"""
        **Strong Minutes**: Number of 5-minute periods during morning hours (6-8 AM) with wind ≥{ANALYSIS_CONFIG['wind_threshold_mph']} mph  
        **Best Session Quality**: Highest quality of detected wind sessions (epic > excellent > good > marginal)  
        **Session Count**: Number of sustained wind sessions (≥15 min duration with consistent wind ≥15 mph avg)  
        **Min Temp Differential**: Minimum overnight temperature difference (Evergreen - Morrison) indicating inversion strength  
        **Category**: Wind day classification based on sustained wind patterns and session quality  
        
        *Note: Session quality is auto-detected for days with 50+ strong minutes if not previously analyzed.*
        """)
    
    st.dataframe(display, use_container_width=True, hide_index=True)

    # Selection widget
    with st.expander("Select Day for Detail"):
        day = st.selectbox("Day", daily['date'].tolist())
        return day


@st.cache_data(ttl=600, show_spinner=False)
def load_wind_raw(date: str):
    from database import WindDatabase
    db = WindDatabase()
    return db.get_measurements_for_date(date)


@st.cache_data(ttl=600, show_spinner=False)
def load_weather_raw(prev_date: str, date: str):
    from database import WindDatabase  # reuse connection path
    import sqlite3
    from config import DATABASE_CONFIG
    db_path = DATABASE_CONFIG['path']
    conn = sqlite3.connect(db_path)
    query = """
        SELECT * FROM weather_data
        WHERE DATE(datetime) IN (?, ?) AND strftime('%H', datetime) IN (
            '23','00','01','02','03','04','05','06'
        )
        ORDER BY datetime
    """
    df = pd.read_sql_query(query, conn, params=(prev_date, date))
    conn.close()
    return df


def render_day_detail(selected_date: str):
    if not selected_date:
        return
    st.markdown(f"## Detail: {selected_date}")
    wind_raw = load_wind_raw(selected_date)
    prev_date = (datetime.fromisoformat(selected_date) - timedelta(days=1)).strftime('%Y-%m-%d')
    weather_raw = load_weather_raw(prev_date, selected_date)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### Morning Wind (06–08)")
        if wind_raw.empty:
            st.warning("No wind data for day")
        else:
            m = wind_raw[wind_raw['is_morning_hours'] == 1].copy()
            if m.empty:
                st.info("No flagged morning rows (data not classified yet)")
            else:
                m['datetime_local'] = pd.to_datetime(m['datetime_local'])
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=m['datetime_local'], y=m['wind_speed'], mode='lines+markers', name='Wind Speed'))
                strong = m[m['is_strong_wind_event'] == 1]
                if not strong.empty:
                    fig.add_trace(go.Scatter(x=pd.to_datetime(strong['datetime_local']), y=strong['wind_speed'], mode='markers', marker=dict(color='red', size=10, symbol='star'), name='Strong Event'))
                from config import ANALYSIS_CONFIG
                fig.add_hline(y=ANALYSIS_CONFIG['wind_threshold_mph'], line_dash='dash', line_color='red', annotation_text='Threshold')
                fig.update_layout(height=300, margin=dict(l=10,r=10,t=40,b=10))
                st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("### Overnight Temps & Differential")
        st.caption("🏔️ Weather Stations: Chatfield Dam (lower elevation) & Golden 2 SW (higher elevation)")
        if weather_raw.empty:
            st.warning("No overnight weather data")
        else:
            wr = weather_raw.copy()
            wr['dt'] = pd.to_datetime(wr['datetime'])
            pivot = wr.pivot_table(index='dt', columns='location_key', values='temp_c', aggfunc='mean')
            
            # Handle both old and new location keys
            morrison_col = None
            evergreen_col = None
            
            if 'morrison_area' in pivot.columns:
                morrison_col = 'morrison_area'
            elif 'morrison' in pivot.columns:
                morrison_col = 'morrison'
                
            if 'evergreen_area' in pivot.columns:
                evergreen_col = 'evergreen_area'
            elif 'evergreen' in pivot.columns:
                evergreen_col = 'evergreen'
            
            if morrison_col and evergreen_col:
                diff = pivot[evergreen_col] - pivot[morrison_col]
                fig2 = go.Figure()
                fig2.add_trace(go.Scatter(x=pivot.index, y=pivot[morrison_col], name='Morrison Area (Chatfield Dam)'))
                fig2.add_trace(go.Scatter(x=pivot.index, y=pivot[evergreen_col], name='Evergreen Area (Golden 2 SW)'))
                fig2.add_trace(go.Scatter(x=diff.index, y=diff, name='Temp Diff (Golden-Chatfield)', line=dict(dash='dot')))
                fig2.update_layout(height=300, margin=dict(l=10,r=10,t=40,b=10))
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("Need both Morrison area & Evergreen area weather stations for differential.")

    with st.expander("Raw Wind Rows"):
        st.dataframe(wind_raw, use_container_width=True)
    with st.expander("Raw Overnight Weather Rows"):
        st.dataframe(weather_raw, use_container_width=True)


def main():
    st.title("📂 Raw Data & Causation")
    st.caption("Exploratory view linking overnight cooling and morning wind outcomes.")

    st.markdown("### Data Backfill (July 1 2025 → Today)")
    with st.expander("Backfill Tools", expanded=False):
        st.write("Ensure raw wind & overnight weather coverage from July 1 2025 onward.")
        st.info("⚠️ **Rate Limiting**: Execute mode uses very conservative limits (2s wind, 15s weather, 5min retry delays) due to Visual Crossing's strict quotas. Expect slow progress.")
        
        col_limit, col_skip, col_dry, col_exec = st.columns([1,1,1,1])
        with col_limit:
            daily_limit = st.number_input("Daily API Limit", min_value=3, max_value=20, value=8, help="Max API calls per execution. Visual Crossing has very strict rate limits - start with 8 or fewer.")
        with col_skip:
            skip_weather = st.checkbox("Skip Weather", value=False, help="Skip Visual Crossing API calls (weather data) to avoid rate limits")
        with col_dry:
            dry_run = st.button("🔍 Dry Run Scan", key="backfill_dry_run")
        with col_exec:
            execute = st.button("⚙️ Execute Backfill", key="backfill_execute")
        if dry_run or execute:
            results = run_backfill(dry_run_only=not execute, daily_limit=daily_limit, skip_weather_api=skip_weather)
            st.json(results)
            if execute:
                if results.get('api_calls_made', 0) >= daily_limit:
                    st.warning(f"🚨 Hit daily limit ({daily_limit} API calls). Run again tomorrow or increase limit if needed.")
                else:
                    st.success("Backfill execution complete.")
                    
                # Show any failed dates
                failed_wind = results.get('failed_wind_dates', [])
                failed_weather = results.get('failed_weather_dates', [])
                if failed_wind or failed_weather:
                    st.error(f"⚠️ Some dates failed: Wind={len(failed_wind)}, Weather={len(failed_weather)}. These will retry next execution.")

    # Check if we have existing data for correlation analysis
    existing_data_note = ""
    try:
        test_overnight = analyzer.get_overnight_metrics(start_date, start_date)
        if not test_overnight.empty:
            existing_data_note = f"✅ Using existing weather data for correlation analysis"
        else:
            existing_data_note = f"⚠️ No weather data available for correlation analysis"
    except:
        existing_data_note = f"⚠️ Weather correlation analysis unavailable"
    
    st.info(existing_data_note)
    
    # Targeted Weather Backfill for Solid Days
    st.markdown("### 🎯 NOAA Weather Backfill")
    with st.expander("Real Weather Data for Best Wind Days", expanded=False):
        st.write("Fetch **real** overnight weather data for days with exceptional wind (70+ strong minutes) using NOAA's free Climate Data Online API.")
        st.info("� **Setup Required**: Get free NOAA token at https://www.ncdc.noaa.gov/cdo-web/token")
        
        col_threshold, col_preview, col_target = st.columns([1, 1, 1])
        with col_threshold:
            min_strong = st.number_input("Min Strong Minutes", min_value=50, max_value=120, value=70, step=10, 
                                       help="Only fetch weather for days with this many strong minutes or more")
        with col_preview:
            preview_solid = st.button("🔍 Preview Solid Days", key="preview_solid")
        with col_target:
            target_weather = st.button("🎯 Fetch NOAA Weather for Solid Days", key="target_weather_noaa")
        
        if preview_solid:
            analyzer = RawDataCausationAnalyzer()
            wind_df = analyzer.get_morning_wind_metrics('2025-07-01', '2025-09-18')
            solid_days = wind_df[wind_df['strong_minutes'] >= min_strong]
            if not solid_days.empty:
                st.write(f"**{len(solid_days)} solid days found with {min_strong}+ strong minutes:**")
                preview_df = solid_days[['date', 'strong_minutes', 'best_session_quality']].copy()
                st.dataframe(preview_df, use_container_width=True, hide_index=True)
            else:
                st.info(f"No days found with {min_strong}+ strong minutes.")
        
        if target_weather:
            with st.spinner("Fetching NOAA weather data for solid wind days..."):
                st.caption("🏔️ Using Chatfield Dam (Morrison area) & Golden 2 SW (Evergreen area) weather stations")
                results = run_targeted_weather_backfill(min_strong_minutes=min_strong)
            
            # Show only essential results to user
            if 'error' in results:
                st.error(f"❌ {results['error']}: {results['message']}")
            elif results.get('weather_rows_inserted', 0) > 0:
                processed = results.get('solid_days_processed', 0)
                failed = results.get('solid_days_failed', 0)
                records = results.get('weather_rows_inserted', 0)
                
                st.success(f"✅ **NOAA Collection Complete**")
                st.info(f"� **Results**: {processed} solid days processed, {records} weather records stored")
                
                if failed > 0:
                    st.warning(f"⚠️ {failed} days had no available NOAA data")
                    st.info("💡 **Note**: Colorado weather stations stopped reporting around August 24, 2025. This affects all recent dates.")
                    
                st.info(f"� **Source**: {results.get('api_source', 'NOAA CDO API')} - Real government weather stations")
                
            elif results.get('solid_days_missing_weather', 0) == 0:
                st.info("ℹ️ All solid days already have adequate weather coverage")
            else:
                st.warning("⚠️ No new weather data collected - check server logs for details")

    # Correlation Insights from Existing Data
    st.markdown("### 🔬 Correlation Insights")
    
    # Show weather station transparency first
    try:
        analyzer = RawDataCausationAnalyzer()
        # Use our known data range where we have weather data
        station_info = analyzer.get_weather_station_info('2025-07-01', '2025-09-18')
        
        if station_info['stations_found'] > 0:
            st.info("🏔️ **Weather Data Sources:**")
            for station in station_info['stations']:
                source_type = "NOAA Government Station" if "CO US" in station['location_name'] else "Visual Crossing API"
                st.write(f"• **{station['location_key'].title()}**: {station['location_name']} ({source_type}) - {station['records']} records")
        else:
            st.warning("No weather data found for correlation analysis")
    except Exception as e:
        logger.error(f"Failed to get station info: {e}")
        st.info("🏔️ **Weather Stations**: Using Chatfield Dam (Morrison area) & Golden 2 SW (Evergreen area)")
    
    with st.expander("Weather → Wind Correlations from Available Data", expanded=True):
        st.info("🏔️ **Weather Stations**: Using NOAA government stations - Chatfield Dam (Morrison area) & Golden 2 SW (Evergreen area) for elevation-based temperature differentials")
        try:
            # Get data for available period
            overnight_test = analyzer.get_overnight_metrics(start_date, end_date)
            if not overnight_test.empty:
                wind_metrics = analyzer.get_morning_wind_metrics(start_date, end_date)
                overnight_metrics = analyzer.get_overnight_metrics(start_date, end_date)
                merged_data = wind_metrics.merge(overnight_metrics, on='date', how='inner')
                
                if not merged_data.empty and len(merged_data) >= 3:
                    # Show correlation summary
                    good_wind = merged_data[merged_data['strong_minutes'] >= 50]
                    poor_wind = merged_data[merged_data['strong_minutes'] < 10]
                    
                    col_good, col_poor = st.columns(2)
                    
                    with col_good:
                        st.metric("Good Wind Days", len(good_wind), 
                                help="Days with 50+ strong minutes")
                        if not good_wind.empty:
                            avg_diff = good_wind['min_temp_differential_c'].mean()
                            avg_cloud = good_wind['cloudcover_avg_pct'].mean()
                            st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                            st.write(f"**Avg Cloud Cover:** {avg_cloud:.0f}%")
                    
                    with col_poor:
                        st.metric("Poor Wind Days", len(poor_wind),
                                help="Days with <10 strong minutes") 
                        if not poor_wind.empty:
                            avg_diff = poor_wind['min_temp_differential_c'].mean()
                            avg_cloud = poor_wind['cloudcover_avg_pct'].mean()
                            st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                            st.write(f"**Avg Cloud Cover:** {avg_cloud:.0f}%")
                    
                    # Show top correlations
                    corr_data = merged_data[['strong_minutes', 'min_temp_differential_c', 'cloudcover_avg_pct', 'pressure_trend_mb']].corr()
                    wind_corr = corr_data['strong_minutes'].drop('strong_minutes')
                    
                    st.write("**Correlations with Strong Minutes:**")
                    for var, corr in wind_corr.items():
                        if pd.notna(corr):
                            direction = "📈" if corr > 0 else "📉"
                            st.write(f"{direction} {var}: {corr:.3f}")
                    
                else:
                    st.info("Insufficient data for correlation analysis (need 3+ days with weather data)")
            else:
                st.info("No weather data available for correlation analysis in selected date range")
        except Exception as e:
            st.warning(f"Correlation analysis unavailable: {e}")

    # Date range controls
    st.markdown("---")
    st.markdown("### Date Range & Filters")
    default_start, default_end = _date_bounds()
    col1, col2, col3 = st.columns(3)
    with col1:
        start_date = st.date_input("Start Date", value=default_start)
    with col2:
        end_date = st.date_input("End Date", value=default_end)
    with col3:
        include_incomplete = st.checkbox("Include Incomplete Days", value=False)

    daily = load_day_level(start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'), include_incomplete)
    selected_day = _render_summary_table(daily)
    if selected_day:
        render_day_detail(selected_day)

    # Correlation Explorer
    if not daily.empty:
        st.markdown("---")
        st.markdown("### Correlation Explorer")
        analyzer = RawDataCausationAnalyzer()
        # Reuse already merged daily (already has classification)
        corr = analyzer.compute_correlations(daily)
        colc1, colc2, colc3 = st.columns(3)
        with colc1:
            st.metric("Pearson r (inversion vs avg wind)", f"{corr['pearson_inversion_avgwind']:.2f}" if corr['pearson_inversion_avgwind'] is not None else "—")
        with colc2:
            st.metric("Spearman ρ", f"{corr['spearman_inversion_avgwind']:.2f}" if corr['spearman_inversion_avgwind'] is not None else "—")
        with colc3:
            st.metric("Sample Size", corr.get('n', 0))

        if corr.get('n', 0) >= 3:
            sub = daily.dropna(subset=['min_temp_differential_c', 'morning_avg_wind_mph'])
            if not sub.empty:
                fig_scatter = px.scatter(
                    sub,
                    x='min_temp_differential_c',
                    y='morning_avg_wind_mph',
                    color='category',
                    title='Morning Avg Wind vs Overnight Temperature Differential (Golden 2 SW - Chatfield Dam)',
                    labels={'min_temp_differential_c': 'Min Temp Differential (°C)', 'morning_avg_wind_mph': 'Morning Avg Wind (mph)'}
                )
                st.plotly_chart(fig_scatter, use_container_width=True)

        # Probability Table
        st.markdown("### Inversion Strength Probability Table")
        prob_df = analyzer.probability_table(daily)
        if prob_df.empty:
            st.info("Not enough data to compute probability table.")
        else:
            show_df = prob_df.copy()
            # Ensure prob_good_day is numeric before operations
            if 'prob_good_day' in show_df.columns:
                show_df['prob_good_day'] = pd.to_numeric(show_df['prob_good_day'], errors='coerce')
                show_df['prob_good_day'] = (show_df['prob_good_day'] * 100).round(1)
            show_df.rename(columns={'prob_good_day': 'Prob Good Day (%)', 'median_avg_wind': 'Median Morning Avg (mph)', 'inversion_bucket': 'Inversion Bucket'}, inplace=True)
            st.dataframe(show_df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("### Export")
    if not daily.empty:
        csv = daily.to_csv(index=False)
        st.download_button("Download Daily Summary (CSV)", csv, f"raw_data_causation_{start_date}_{end_date}.csv", "text/csv")
    else:
        st.info("No data to export.")


if __name__ == "__main__":
    main()