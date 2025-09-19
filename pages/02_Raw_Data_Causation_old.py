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
def run_backfill(dry_run_only: bool = True, max_days: int = 400) -> Dict:
    """Scan (and optionally fill) wind + overnight weather gaps from 2025-07-01 onward.

    Execution mode fetches only missing dates (per-category) to minimize API usage.
    Includes rate limiting and retry logic.
    
    Args:
        dry_run_only: If True, only scan for gaps without fetching data. This allows you to see
                     what data is missing before committing to API calls. Shows wind gaps 
                     (days with <90% of expected 5-minute readings during morning hours) and
                     weather gaps (days missing overnight temperature data from NOAA stations).
        max_days: Maximum historical days to consider  
        
    Returns:
        Dict: Structured result with counts and sample gap lists.
    """
    from database import WindDatabase
    import sqlite3
    from config import DATABASE_CONFIG
    from data_collector import EcowittCollector
    from noaa_weather_collector import NOAAWeatherCollector  # Use NOAA for all weather data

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
        }

    # Execute filling
    db = WindDatabase()
    wind_collector = EcowittCollector()
    weather_collector = NOAAWeatherCollector()  # Use NOAA for consistent data sources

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
    for d in weather_gaps:
        prev = (datetime.fromisoformat(d) - timedelta(days=1)).strftime('%Y-%m-%d')
        try:
            records = weather_collector.collect_historical_weather(prev, d, ['morrison_area', 'evergreen_area'])
            api_calls_made += 1
            if records:
                inserted_weather += weather_collector.store_weather_data(records)
                weather_fetched_dates.append(d)
            time.sleep(3)  # Conservative rate limiting for NOAA (3s between requests)
        except Exception as e:
            error_msg = str(e).lower()
            if "429" in error_msg or "rate limit" in error_msg:
                st.warning(f"⚠️ NOAA rate limit hit at {d}. Waiting 30 seconds...")
                failed_weather_dates.append(d)
                time.sleep(30)  # Brief wait for NOAA retry
                # Retry once
                try:
                    records = weather_collector.collect_historical_weather(prev, d, ['morrison_area', 'evergreen_area'])
                    api_calls_made += 1
                    if records:
                        inserted_weather += weather_collector.store_weather_data(records)
                        weather_fetched_dates.append(d)
                        failed_weather_dates.remove(d)
                    time.sleep(5)  # Brief delay after successful retry
                except Exception as e2:
                    st.error(f"❌ Weather retry failed after 30s wait for {d}: {e2}")
            else:
                st.warning(f"Weather backfill failed for {d}: {e}")
                failed_weather_dates.append(d)
        completed += 1
        progress.progress(min(100, int(completed / max(total_tasks,1) * 100)))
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
        st.caption("🏔️ Weather Stations: Wheat Ridge 2 (lower elevation) & Evergreen (higher elevation)")
        if weather_raw.empty:
            st.warning("No overnight weather data")
        else:
            wr = weather_raw.copy()
            wr['dt'] = pd.to_datetime(wr['datetime'], format='mixed')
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
                fig2.add_trace(go.Scatter(x=pivot.index, y=pivot[morrison_col], name='Morrison Area (Wheat Ridge 2)'))
                fig2.add_trace(go.Scatter(x=pivot.index, y=pivot[evergreen_col], name='Evergreen Area (Evergreen)'))
                fig2.add_trace(go.Scatter(x=diff.index, y=diff, name='Temp Diff (Evergreen-Wheat Ridge)', line=dict(dash='dot')))
                fig2.update_layout(height=300, margin=dict(l=10,r=10,t=40,b=10))
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("Need both Morrison area & Evergreen area weather stations for differential.")

    with st.expander("Raw Wind Rows"):
        st.dataframe(wind_raw, use_container_width=True)
    with st.expander("Raw Overnight Weather Rows"):
        st.dataframe(weather_raw, use_container_width=True)


# Wind Analysis Helper Functions
def _render_wind_analysis_section(daily: pd.DataFrame, start_date: str, end_date: str):
    """Render comprehensive wind analysis section focused on Ecowitt data"""
    st.markdown("### 🌪️ Wind Analysis (Ecowitt Station)")
    st.caption("Analysis of wind patterns from your local weather station")
    
    if daily.empty:
        st.info("No wind data available for analysis.")
        return
    
    # Configuration controls
    with st.expander("⚙️ Analysis Configuration", expanded=False):
        col1, col2, col3 = st.columns(3)
        
        with col1:
            wind_threshold = st.slider(
                "Strong Wind Threshold (mph)",
                min_value=ANALYSIS_CONFIG['wind_threshold_min'],
                max_value=ANALYSIS_CONFIG['wind_threshold_max'],
                value=ANALYSIS_CONFIG['wind_threshold_mph'],
                help="Wind speed threshold for classifying strong wind events"
            )
        
        with col2:
            excellent_threshold = st.slider(
                "Excellent Day Threshold (minutes)",
                min_value=30, max_value=120, 
                value=ANALYSIS_CONFIG['excellent_day_threshold_minutes'],
                help="Minutes of strong wind needed for 'excellent' classification"
            )
            
        with col3:
            good_threshold = st.slider(
                "Good Day Threshold (minutes)",
                min_value=15, max_value=60,
                value=ANALYSIS_CONFIG['good_day_threshold_minutes'],
                help="Minutes of strong wind needed for 'good' classification"
            )
    
    # Get extended wind analysis
    analyzer = RawDataCausationAnalyzer()
    
    try:
        # Get extended wind metrics with custom threshold
        extended_wind_df = analyzer.get_extended_morning_wind_metrics(start_date, end_date, wind_threshold)
        
        if extended_wind_df.empty:
            st.warning("No extended wind data available for the selected date range.")
            return
            
        # Classify days with custom thresholds
        classified_df = analyzer.classify_wind_days_configurable(
            extended_wind_df, excellent_threshold, good_threshold
        )
        
        _render_wind_day_classification(classified_df, wind_threshold, excellent_threshold, good_threshold)
        _render_extended_time_analysis(classified_df)
        _render_wind_pattern_insights(analyzer, start_date, end_date, classified_df)
        
    except Exception as e:
        st.error(f"Error in wind analysis: {e}")
        logger.error(f"Wind analysis error: {e}")


def _render_wind_day_classification(classified_df: pd.DataFrame, wind_threshold: float, 
                                  excellent_threshold: int, good_threshold: int):
    """Render wind day classification breakdown"""
    st.markdown("#### 📊 Wind Day Classification")
    
    # Count days by category
    category_counts = classified_df['wind_day_category'].value_counts()
    total_days = len(classified_df)
    
    # Display metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        excellent_count = category_counts.get('excellent', 0)
        st.metric("🌟 Excellent Days", excellent_count, 
                 delta=f"{excellent_count/total_days*100:.1f}%" if total_days > 0 else "0%")
        
    with col2:
        good_count = category_counts.get('good', 0)
        st.metric("✅ Good Days", good_count,
                 delta=f"{good_count/total_days*100:.1f}%" if total_days > 0 else "0%")
        
    with col3:
        marginal_count = category_counts.get('marginal', 0)
        st.metric("⚠️ Marginal Days", marginal_count,
                 delta=f"{marginal_count/total_days*100:.1f}%" if total_days > 0 else "0%")
        
    with col4:
        poor_count = category_counts.get('poor', 0)
        st.metric("❌ Poor Days", poor_count,
                 delta=f"{poor_count/total_days*100:.1f}%" if total_days > 0 else "0%")
        
    with col5:
        flyable_days = excellent_count + good_count
        st.metric("🪁 Flyable Days", flyable_days,
                 delta=f"{flyable_days/total_days*100:.1f}%" if total_days > 0 else "0%")
    
    # Classification definitions
    st.info(f"""
    **Classification Criteria** (using {wind_threshold} mph threshold):  
    🌟 **Excellent**: {excellent_threshold}+ minutes of strong wind - Epic wing foiling conditions  
    ✅ **Good**: {good_threshold}-{excellent_threshold-1} minutes - Great conditions, solid wind window  
    ⚠️ **Marginal**: {ANALYSIS_CONFIG['marginal_day_threshold_minutes']}-{good_threshold-1} minutes - Short wind windows, marginal conditions  
    ❌ **Poor**: <{ANALYSIS_CONFIG['marginal_day_threshold_minutes']} minutes - Unflyable conditions
    """)
    
    # Show sample dates for each category
    if st.checkbox("Show sample dates by category"):
        for category in ['excellent', 'good', 'marginal', 'poor']:
            if category in category_counts and category_counts[category] > 0:
                sample_dates = classified_df[classified_df['wind_day_category'] == category]['date'].head(5).tolist()
                st.write(f"**{category.title()} days sample**: {', '.join(sample_dates)}")


def _render_extended_time_analysis(classified_df: pd.DataFrame):
    """Render 6-8am vs 8-9am time window comparison"""
    st.markdown("#### ⏰ Extended Time Window Analysis")
    st.caption("Comparing traditional morning hours (6-8am) with extended period (8-9am)")
    
    # Calculate averages
    avg_6_8_strong = classified_df['morning_6_8_strong_minutes'].mean()
    avg_8_9_strong = classified_df['morning_8_9_strong_minutes'].mean()
    avg_full_strong = classified_df['morning_full_strong_minutes'].mean()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Avg Strong Minutes (6-8am)", f"{avg_6_8_strong:.1f}" if pd.notna(avg_6_8_strong) else "—")
        
    with col2:
        st.metric("Avg Strong Minutes (8-9am)", f"{avg_8_9_strong:.1f}" if pd.notna(avg_8_9_strong) else "—")
        
    with col3:
        st.metric("Avg Strong Minutes (6-9am Full)", f"{avg_full_strong:.1f}" if pd.notna(avg_full_strong) else "—")
    
    # Time window effectiveness
    if pd.notna(avg_6_8_strong) and pd.notna(avg_8_9_strong):
        if avg_8_9_strong > avg_6_8_strong * 0.5:  # 8-9am has >50% of 6-8am strength
            st.success(f"💨 **Extended window effective**: 8-9am maintains {avg_8_9_strong/avg_6_8_strong*100:.0f}% of morning wind strength")
        else:
            st.info(f"📉 **Wind drops off**: 8-9am averages only {avg_8_9_strong/avg_6_8_strong*100:.0f}% of morning wind strength")
    
    # Show breakdown by day category
    if st.checkbox("Show time window breakdown by day quality"):
        for category in ['excellent', 'good', 'marginal']:
            cat_data = classified_df[classified_df['wind_day_category'] == category]
            if not cat_data.empty:
                cat_6_8 = cat_data['morning_6_8_strong_minutes'].mean()
                cat_8_9 = cat_data['morning_8_9_strong_minutes'].mean()
                st.write(f"**{category.title()} days**: 6-8am avg {cat_6_8:.1f}min, 8-9am avg {cat_8_9:.1f}min")


def _render_wind_pattern_insights(analyzer: RawDataCausationAnalyzer, start_date: str, end_date: str, 
                                classified_df: pd.DataFrame):
    """Render wind pattern insights for excellent days"""
    st.markdown("#### 🎯 Wind Pattern Insights")
    st.caption("Detailed analysis of wind patterns during excellent conditions")
    
    # Focus on excellent days
    excellent_days = classified_df[classified_df['wind_day_category'] == 'excellent']
    
    if excellent_days.empty:
        st.info("No excellent days found in the selected range for pattern analysis.")
        return
    
    try:
        pattern_analysis = analyzer.get_wind_pattern_analysis(start_date, end_date, 'excellent')
        
        if 'error' in pattern_analysis:
            st.warning(pattern_analysis['error'])
            return
            
        # Display key insights
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Excellent Days Analyzed", pattern_analysis['total_days'])
            
        with col2:
            if 'predominant_direction' in pattern_analysis:
                direction = pattern_analysis['predominant_direction']
                st.metric("Predominant Wind Direction", f"{direction:.0f}°" if pd.notna(direction) else "—")
                
        with col3:
            if 'direction_consistency' in pattern_analysis:
                consistency = pattern_analysis['direction_consistency']
                st.metric("Direction Consistency", f"{consistency:.1%}" if pd.notna(consistency) else "—")
        
        # Transition analysis
        if 'transition_analysis' in pattern_analysis:
            trans = pattern_analysis['transition_analysis']
            st.markdown("##### 🔄 Wind Transition Patterns")
            
            cont_rate = trans.get('continuation_rate', 0)
            if cont_rate > 0.7:
                st.success(f"🎯 **Strong continuation**: {cont_rate:.1%} of excellent mornings maintain strong winds into 8-9am")
            elif cont_rate > 0.4:
                st.info(f"⚡ **Moderate continuation**: {cont_rate:.1%} of excellent mornings continue strong into 8-9am")
            else:
                st.warning(f"📉 **Wind drops off**: Only {cont_rate:.1%} of excellent mornings continue strong into 8-9am")
        
        # Hourly patterns
        if 'hourly_patterns' in pattern_analysis:
            st.markdown("##### 📈 Hourly Wind Strength (Excellent Days Only)")
            hourly = pattern_analysis['hourly_patterns']
            
            if hourly:
                hours = sorted(hourly.keys())
                for hour in hours:
                    avg_wind = hourly[hour]['mean']
                    count = hourly[hour]['count']
                    st.write(f"**{hour}:00-{hour}:59**: {avg_wind:.1f} mph avg ({count} strong wind readings)")
                    
    except Exception as e:
        st.error(f"Error analyzing wind patterns: {e}")
        logger.error(f"Wind pattern analysis error: {e}")


# Weather Correlation Helper Functions
def _render_weather_correlation_section(daily: pd.DataFrame, start_date: str, end_date: str):
    """Render weather correlation analysis focused on NOAA data and excellent day prediction"""
    st.markdown("### 🏔️ Weather Correlation Analysis (NOAA Stations)")
    st.caption("Understanding what weather patterns cause excellent wind days")
    
    if daily.empty:
        st.info("No data available for weather correlation analysis.")
        return
    
    analyzer = RawDataCausationAnalyzer()
    
    # Show weather station info
    try:
        station_info = analyzer.get_weather_station_info(start_date, end_date)
        if station_info['stations_found'] > 0:
            st.info("🏔️ **NOAA Weather Data Sources:**")
            for station in station_info['stations']:
                if "CO US" in station['location_name']:  # Only show NOAA stations
                    elevation = "Lower elevation" if "Wheat Ridge" in station['location_name'] else "Higher elevation"
                    st.write(f"• **{station['location_key'].title()}**: {station['location_name']} ({elevation}) - {station['records']} records")
        else:
            st.info("🏔️ **Weather Stations**: Using Wheat Ridge 2 (Morrison area) & Evergreen (higher elevation)")
    except Exception as e:
        st.info("🏔️ **Weather Stations**: Using Wheat Ridge 2 (Morrison area) & Evergreen (higher elevation)")
        logger.warning(f"Could not get station info: {e}")
    
    # Filter data for correlation analysis
    valid_data = daily.dropna(subset=['min_temp_differential_c', 'strong_minutes'])
    
    if len(valid_data) < 5:
        st.warning(f"⚠️ Insufficient data for correlation analysis: Only {len(valid_data)} days with complete weather + wind data. Need at least 5 days.")
        return
    
    try:
        _render_correlation_statistics(valid_data)
        _render_temperature_differential_analysis(valid_data)
        _render_causal_insights(valid_data, analyzer)
        
    except Exception as e:
        st.error(f"Error in weather correlation analysis: {e}")
        logger.error(f"Weather correlation error: {e}")


def _render_correlation_statistics(valid_data: pd.DataFrame):
    """Render statistical correlation metrics"""
    st.markdown("#### 📊 Statistical Correlations")
    
    # Basic correlation statistics
    pearson_corr = valid_data['min_temp_differential_c'].corr(valid_data['strong_minutes'])
    spearman_corr = valid_data['min_temp_differential_c'].corr(valid_data['strong_minutes'], method='spearman')
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Pearson Correlation", f"{pearson_corr:.3f}" if pd.notna(pearson_corr) else "—")
        
    with col2:
        st.metric("Spearman Correlation", f"{spearman_corr:.3f}" if pd.notna(spearman_corr) else "—")
        
    with col3:
        st.metric("Sample Size", len(valid_data))
    
    # Interpret correlation strength
    if pd.notna(pearson_corr):
        abs_corr = abs(pearson_corr)
        if abs_corr > 0.7:
            strength = "Strong"
            color = "success" if pearson_corr < 0 else "error"
        elif abs_corr > 0.5:
            strength = "Moderate"
            color = "info"
        elif abs_corr > 0.3:
            strength = "Weak"
            color = "warning"
        else:
            strength = "Very Weak"
            color = "warning"
            
        direction = "negative" if pearson_corr < 0 else "positive"
        
        if pearson_corr < 0:
            st.success(f"✅ **{strength} {direction} correlation** - Supports katabatic theory: stronger temperature inversions → stronger winds")
        else:
            st.warning(f"⚠️ **{strength} {direction} correlation** - Unexpected result: may indicate other wind drivers beyond temperature differential")


def _render_temperature_differential_analysis(valid_data: pd.DataFrame):
    """Render temperature differential distribution and binned analysis"""
    st.markdown("#### 🌡️ Temperature Differential Analysis")
    st.caption("How overnight temperature differences (Evergreen - Morrison) affect wind strength")
    
    # Create temperature differential bins
    valid_data_copy = valid_data.copy()
    valid_data_copy['temp_diff_bin'] = pd.cut(
        valid_data_copy['min_temp_differential_c'], 
        bins=[-15, -8, -4, -1, 2, 10], 
        labels=['Very Strong Inversion (-15 to -8°C)', 'Strong Inversion (-8 to -4°C)', 
                'Moderate Inversion (-4 to -1°C)', 'Weak Inversion (-1 to 2°C)', 'No Inversion (2+ °C)']
    )
    
    # Analyze by temperature bins
    bin_analysis = valid_data_copy.groupby('temp_diff_bin', observed=True).agg({
        'strong_minutes': ['mean', 'count'],
        'morning_avg_wind_mph': 'mean'
    }).round(2)
    
    bin_analysis.columns = ['Avg Strong Minutes', 'Days', 'Avg Wind Speed (mph)']
    bin_analysis = bin_analysis.reset_index()
    
    if not bin_analysis.empty:
        st.dataframe(bin_analysis, use_container_width=True, hide_index=True)
        
        # Highlight optimal conditions
        best_idx = bin_analysis['Avg Strong Minutes'].idxmax()
        worst_idx = bin_analysis['Avg Strong Minutes'].idxmin()
        
        best_cond = bin_analysis.iloc[best_idx]
        worst_cond = bin_analysis.iloc[worst_idx]
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.success(f"""
            🎯 **Optimal Conditions**  
            **{best_cond['temp_diff_bin']}**  
            → {best_cond['Avg Strong Minutes']:.1f} avg strong minutes  
            → {best_cond['Avg Wind Speed (mph)']:.1f} mph avg wind  
            ({best_cond['Days']} days)
            """)
            
        with col2:
            st.info(f"""
            📉 **Worst Conditions**  
            **{worst_cond['temp_diff_bin']}**  
            → {worst_cond['Avg Strong Minutes']:.1f} avg strong minutes  
            → {worst_cond['Avg Wind Speed (mph)']:.1f} mph avg wind  
            ({worst_cond['Days']} days)
            """)
    
    # Scatter plot visualization
    if st.checkbox("Show scatter plot"):
        try:
            import plotly.express as px
            import plotly.graph_objects as go
            import numpy as np
            
            fig = px.scatter(
                valid_data, 
                x='min_temp_differential_c', 
                y='strong_minutes',
                title='Temperature Differential vs Strong Wind Minutes',
                labels={
                    'min_temp_differential_c': 'Temperature Differential (°C)',
                    'strong_minutes': 'Strong Wind Minutes'
                },
                hover_data=['date']
            )
            
            # Add trend line
            fig.add_trace(
                go.Scatter(
                    x=valid_data['min_temp_differential_c'],
                    y=np.poly1d(np.polyfit(valid_data['min_temp_differential_c'], valid_data['strong_minutes'], 1))(valid_data['min_temp_differential_c']),
                    mode='lines',
                    name='Trend Line',
                    line=dict(dash='dash', color='red')
                )
            )
            
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)
            
        except ImportError:
            st.info("📊 Install plotly for scatter plot visualization: `pip install plotly`")
        except Exception as e:
            st.warning(f"Visualization error: {e}")


def _render_causal_insights(valid_data: pd.DataFrame, analyzer: RawDataCausationAnalyzer):
    """Render insights about what weather patterns predict excellent wind days"""
    st.markdown("#### 🔍 Causal Insights: Predicting Excellent Wind Days")
    st.caption("What weather conditions are most likely to produce excellent wind days?")
    
    # Focus on excellent days (using default 60+ minute threshold)
    excellent_threshold = ANALYSIS_CONFIG['excellent_day_threshold_minutes']
    excellent_days = valid_data[valid_data['strong_minutes'] >= excellent_threshold]
    all_days = valid_data
    
    if excellent_days.empty:
        st.info(f"No excellent days (≥{excellent_threshold} strong minutes) found in the selected range.")
        return
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Excellent Days", len(excellent_days))
        
    with col2:
        excellent_rate = len(excellent_days) / len(all_days) * 100
        st.metric("Excellent Day Rate", f"{excellent_rate:.1f}%")
        
    with col3:
        avg_temp_diff_excellent = excellent_days['min_temp_differential_c'].mean()
        st.metric("Avg Temp Diff (Excellent)", f"{avg_temp_diff_excellent:.1f}°C")
    
    # Compare excellent vs non-excellent days
    non_excellent_days = valid_data[valid_data['strong_minutes'] < excellent_threshold]
    
    if not non_excellent_days.empty:
        avg_temp_diff_non_excellent = non_excellent_days['min_temp_differential_c'].mean()
        temp_diff_difference = avg_temp_diff_excellent - avg_temp_diff_non_excellent
        
        if temp_diff_difference < -1:  # More negative = stronger inversion for excellent days
            st.success(f"""
            ✅ **Strong Pattern Detected**: Excellent wind days have {abs(temp_diff_difference):.1f}°C stronger temperature inversions on average.  
            **Excellent days**: {avg_temp_diff_excellent:.1f}°C avg differential  
            **Other days**: {avg_temp_diff_non_excellent:.1f}°C avg differential
            """)
        elif temp_diff_difference > 1:
            st.warning(f"""
            ⚠️ **Unexpected Pattern**: Excellent wind days have weaker temperature inversions ({temp_diff_difference:.1f}°C less negative).  
            This suggests other factors may be driving excellent wind days.
            """)
        else:
            st.info(f"""
            📊 **Weak Pattern**: Only {abs(temp_diff_difference):.1f}°C difference in average temperature differential between excellent and other days.  
            Temperature inversion strength may not be the primary driver.
            """)
    
    # Probability analysis
    st.markdown("##### 📈 Probability Analysis")
    
    # Create probability bins
    temp_bins = [-15, -8, -4, -1, 2, 10]
    temp_labels = ['Very Strong (-15 to -8°C)', 'Strong (-8 to -4°C)', 'Moderate (-4 to -1°C)', 
                   'Weak (-1 to 2°C)', 'None (2+ °C)']
    
    valid_data_prob = valid_data.copy()
    valid_data_prob['temp_bin'] = pd.cut(valid_data_prob['min_temp_differential_c'], 
                                       bins=temp_bins, labels=temp_labels)
    valid_data_prob['is_excellent'] = valid_data_prob['strong_minutes'] >= excellent_threshold
    
    prob_analysis = valid_data_prob.groupby('temp_bin', observed=True).agg({
        'is_excellent': ['sum', 'count', 'mean']
    }).round(3)
    
    prob_analysis.columns = ['Excellent Days', 'Total Days', 'Probability']
    prob_analysis = prob_analysis.reset_index()
    prob_analysis['Probability %'] = (prob_analysis['Probability'] * 100).round(1)
    
    if not prob_analysis.empty:
        st.dataframe(prob_analysis[['temp_bin', 'Excellent Days', 'Total Days', 'Probability %']], 
                    use_container_width=True, hide_index=True)
        
        # Find best prediction range
        best_prob_idx = prob_analysis['Probability'].idxmax()
        best_prob_row = prob_analysis.iloc[best_prob_idx]
        
        if best_prob_row['Probability'] > 0.3:  # >30% chance
            st.success(f"""
            🎯 **Best Prediction Range**: {best_prob_row['temp_bin']} temperature differential  
            → {best_prob_row['Probability %']:.1f}% chance of excellent wind day  
            → {best_prob_row['Excellent Days']} excellent days out of {best_prob_row['Total Days']} total days
            """)
        else:
            st.info("📊 No temperature range shows strong predictive power for excellent wind days (>30% probability).")


def main():
    st.title("📂 Raw Data & Causation")
    st.caption("Exploratory view linking overnight cooling and morning wind outcomes.")

    st.markdown("### Data Backfill (July 1 2025 → Today)")
    with st.expander("Backfill Tools", expanded=False):
        st.write("Ensure raw wind & overnight weather coverage from July 1 2025 onward.")
        st.info("ℹ️ **Data Source**: All weather data collection now uses NOAA government stations (Wheat Ridge 2 & Evergreen) for consistent elevation-based analysis.")
        st.success("🚀 **No Daily Limits**: NOAA CDO API has generous rate limits - can process all missing dates in one execution!")
        
        # Add explanation for dry run
        with st.expander("ℹ️ What does Dry Run Scan do?", expanded=False):
            st.markdown("""
            **Dry Run Scan** analyzes your data without making any API calls or changes:
            
            - **Wind Gaps**: Identifies days with <90% of expected 5-minute wind readings during morning hours (6-8 AM)
            - **Weather Gaps**: Finds days missing overnight temperature data from NOAA weather stations
            - **Safe Preview**: Shows exactly what data is missing before you commit to fetching it
            - **No API Usage**: Completely safe to run - only reads your existing database
            
            Use this first to see what's missing, then use Execute Backfill to actually fetch the data.
            """)
        
        col_dry, col_exec = st.columns([1,1])
        with col_dry:
            dry_run = st.button("🔍 Dry Run Scan", key="backfill_dry_run", 
                               help="Preview missing data without making API calls")
        with col_exec:
            execute = st.button("⚙️ Execute Backfill", key="backfill_execute",
                               help="Actually fetch missing wind and weather data")
        
        if dry_run or execute:
            results = run_backfill(dry_run_only=not execute)
            st.json(results)
            if execute:
                st.success("Backfill execution complete.")
                    
                # Show any failed dates
                failed_wind = results.get('failed_wind_dates', [])
                failed_weather = results.get('failed_weather_dates', [])
                if failed_wind or failed_weather:
                    st.error(f"⚠️ Some dates failed: Wind={len(failed_wind)}, Weather={len(failed_weather)}. These will retry next execution.")

    # Check if we have existing data for correlation analysis
    existing_data_note = ""
    try:
        analyzer = RawDataCausationAnalyzer()
        # Check a reasonable recent range for existing data
        recent_start = (get_morrison_now().date() - timedelta(days=60)).strftime('%Y-%m-%d')
        recent_end = get_morrison_now().date().strftime('%Y-%m-%d')
        test_overnight = analyzer.get_overnight_metrics(recent_start, recent_end)
        if not test_overnight.empty:
            existing_data_note = f"✅ Using existing weather data for correlation analysis"
        else:
            existing_data_note = f"⚠️ No weather data available for correlation analysis"
    except:
        existing_data_note = f"⚠️ Weather correlation analysis unavailable"
    
    st.info(existing_data_note)
    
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

    # Correlation Insights from Selected Data Range
    if not daily.empty:
        st.markdown("---")
        st.markdown("### 🔬 Correlation Insights")
        
        # Show weather station transparency using selected date range
        try:
            analyzer = RawDataCausationAnalyzer()
            # Use user's selected date range
            station_info = analyzer.get_weather_station_info(start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
            
            if station_info['stations_found'] > 0:
                st.info("🏔️ **Weather Data Sources:**")
                for station in station_info['stations']:
                    source_type = "NOAA Government Station" if "CO US" in station['location_name'] else "Visual Crossing API"
                    st.write(f"• **{station['location_key'].title()}**: {station['location_name']} ({source_type}) - {station['records']} records")
            else:
                st.warning("No weather data found for correlation analysis in selected date range")
        except Exception as e:
            logger.error(f"Failed to get station info: {e}")
            st.info("🏔️ **Weather Stations**: Using Wheat Ridge 2 (Morrison area) & Evergreen (higher elevation)")
        
        with st.expander("Weather → Wind Correlations from Selected Date Range", expanded=True):
            st.info("🏔️ **Weather Stations**: Using NOAA government stations - Wheat Ridge 2 (Morrison area) & Evergreen (higher elevation) for elevation-based temperature differentials")
            st.warning("⚠️ **Geographic Limitation**: Previous analysis used Golden 2 SW & Chatfield Dam. Updated to use better-positioned stations closer to wind monitor location.")
            try:
                # Use user's selected date range instead of hardcoded dates
                overnight_test = analyzer.get_overnight_metrics(start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
                if not overnight_test.empty:
                    # Get wind data for the same range
                    wind_df = analyzer.get_morning_wind_metrics(start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
                    
                    # Merge and analyze using the daily dataframe that already has the user's date range
                    merged_data = daily.copy()
                    
                    # Filter for days with both wind and weather data
                    valid_data = merged_data.dropna(subset=['min_temp_differential_c', 'strong_minutes'])
                    
                    if len(valid_data) >= 5:  # Need at least 5 days for meaningful correlation
                        st.success(f"✅ **Correlation Analysis Ready**: {len(valid_data)} days with complete weather + wind data")
                        
                        # Basic correlation statistics  
                        if 'min_temp_differential_c' in valid_data.columns and 'strong_minutes' in valid_data.columns:
                            pearson_corr = valid_data['min_temp_differential_c'].corr(valid_data['strong_minutes'])
                            spearman_corr = valid_data['min_temp_differential_c'].corr(valid_data['strong_minutes'], method='spearman')
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Pearson Correlation", f"{pearson_corr:.3f}" if pd.notna(pearson_corr) else "—")
                            with col2:
                                st.metric("Spearman Correlation", f"{spearman_corr:.3f}" if pd.notna(spearman_corr) else "—")
                            with col3:
                                st.metric("Sample Size", len(valid_data))
                        
                        # Wind category breakdown analysis
                        st.markdown("#### 📊 **Wind Quality vs Temperature Differential**")
                        
                        # Create wind quality categories based on strong minutes
                        excellent_wind = valid_data[valid_data['strong_minutes'] >= 80]
                        good_wind = valid_data[(valid_data['strong_minutes'] >= 50) & (valid_data['strong_minutes'] < 80)]
                        moderate_wind = valid_data[(valid_data['strong_minutes'] >= 10) & (valid_data['strong_minutes'] < 50)]
                        poor_wind = valid_data[valid_data['strong_minutes'] < 10]
                        
                        # Add clear definitions
                        st.markdown("#### 🏷️ **Wind Day Categories** (Morning Strong Wind Minutes)")
                        st.markdown("""
                        - **Excellent** (80+ minutes): Epic wing foiling conditions - sustained strong winds throughout morning
                        - **Good** (50+ minutes): Great wing foiling conditions - solid wind window  
                        - **Moderate** (10-49 minutes): Marginal conditions - short wind windows
                        - **Poor** (<10 minutes): Unflyable - minimal or no strong wind
                        """)
                        
                        col1, col2, col3, col4 = st.columns(4)
                        
                        with col1:
                            st.metric("Excellent Days", len(excellent_wind), 
                                    help="80+ strong wind minutes")
                            if not excellent_wind.empty:
                                avg_diff = excellent_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        with col2:
                            st.metric("Good Days", len(good_wind), 
                                    help="50+ strong wind minutes")
                            if not good_wind.empty:
                                avg_diff = good_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        with col3:
                            st.metric("Moderate Days", len(moderate_wind),
                                    help="10-49 strong wind minutes") 
                            if not moderate_wind.empty:
                                avg_diff = moderate_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        with col4:
                            st.metric("Poor Days", len(poor_wind),
                                    help="<10 strong wind minutes") 
                            if not poor_wind.empty:
                                avg_diff = poor_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        # Data quality info
                        missing_weather = len(merged_data) - len(valid_data)
                        if missing_weather > 0:
                            st.warning(f"⚠️ **Data Quality**: {missing_weather} days excluded due to missing temperature differential data")
                        
                        st.info(f"📊 **Analysis Scope**: Based on {len(valid_data)} days with complete weather + wind data from {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
                        
                        # Show comprehensive correlations using all valid data
                        st.markdown("#### 🔬 **All Weather Variable Correlations**")
                        
                        # Calculate correlations for different variables
                        corr_vars = ['strong_minutes', 'min_temp_differential_c']
                        
                        # Add other weather variables if available
                        optional_vars = ['cloudcover_avg_pct', 'pressure_trend_mb', 'morning_avg_wind_mph', 'morning_max_wind_mph']
                        for var in optional_vars:
                            if var in valid_data.columns:
                                corr_vars.append(var)
                        
                        if len(corr_vars) >= 3:
                            corr_data = valid_data[corr_vars].corr()
                            
                            # Focus on correlations with strong_minutes
                            wind_corr = corr_data['strong_minutes'].drop('strong_minutes')
                            
                            st.write("**Correlations with Strong Minutes (Selected Date Range):**")
                            for var, corr in wind_corr.items():
                                if pd.notna(corr):
                                    direction = "📈" if corr > 0 else "📉"
                                    strength = "Strong" if abs(corr) > 0.5 else "Moderate" if abs(corr) > 0.3 else "Weak"
                                    st.write(f"{direction} **{var}**: {corr:.3f} ({strength} correlation)")
                        
                        # Temperature differential distribution analysis
                        st.markdown("#### 📈 **Temperature Differential Distribution**")
                        
                        # Binned analysis 
                        valid_data['temp_diff_bin'] = pd.cut(valid_data['min_temp_differential_c'], 
                                                           bins=[-10, -5, -2, 0, 2, 10], 
                                                           labels=['Very Cold (-10 to -5°C)', 'Cold (-5 to -2°C)', 'Mild (-2 to 0°C)', 'Warm (0 to 2°C)', 'Hot (2+ °C)'])
                        
                        bin_analysis = valid_data.groupby('temp_diff_bin', observed=True)['strong_minutes'].agg(['mean', 'count']).reset_index()
                        bin_analysis.columns = ['Temperature Differential Range', 'Avg Strong Minutes', 'Days']
                        
                        if not bin_analysis.empty:
                            st.dataframe(bin_analysis, use_container_width=True, hide_index=True)
                            
                            # Highlight best/worst conditions
                            best_idx = bin_analysis['Avg Strong Minutes'].idxmax()
                            worst_idx = bin_analysis['Avg Strong Minutes'].idxmin()
                            
                            best_cond = bin_analysis.iloc[best_idx]
                            worst_cond = bin_analysis.iloc[worst_idx]
                            
                            st.info(f"""
                            🎯 **Best Conditions**: {best_cond['Temperature Differential Range']} → {best_cond['Avg Strong Minutes']:.1f} avg strong minutes ({best_cond['Days']} days)  
                            📉 **Worst Conditions**: {worst_cond['Temperature Differential Range']} → {worst_cond['Avg Strong Minutes']:.1f} avg strong minutes ({worst_cond['Days']} days)
                            """)
                    else:
                        st.warning(f"⚠️ Insufficient data for correlation analysis: Only {len(valid_data)} days with complete weather + wind data in selected range. Need at least 5 days.")
                else:
                    st.warning("No overnight weather data available for selected date range")
            except Exception as e:
                st.warning(f"Correlation analysis unavailable: {e}")

    # Correlation Explorer
    
    with st.expander("Weather → Wind Correlations from Available Data", expanded=True):
        st.info("🏔️ **Weather Stations**: Using NOAA government stations - Wheat Ridge 2 (Morrison area) & Evergreen (higher elevation) for elevation-based temperature differentials")
        st.warning("⚠️ **Geographic Limitation**: Previous analysis used Golden 2 SW & Chatfield Dam. Updated to use better-positioned stations closer to wind monitor location.")
        try:
            # Use our known data range to avoid undefined variable issues
            analysis_start_date = '2025-07-01'
            analysis_end_date = '2025-09-18'
            
            # Get data for available period
            overnight_test = analyzer.get_overnight_metrics(analysis_start_date, analysis_end_date)
            if not overnight_test.empty:
                wind_metrics = analyzer.get_morning_wind_metrics(analysis_start_date, analysis_end_date)
                overnight_metrics = analyzer.get_overnight_metrics(analysis_start_date, analysis_end_date)
                merged_data = wind_metrics.merge(overnight_metrics, on='date', how='inner')
                
                if not merged_data.empty and len(merged_data) >= 3:
                    # Filter to only include days with valid temperature differential data
                    valid_data = merged_data.dropna(subset=['min_temp_differential_c'])
                    
                    if len(valid_data) >= 10:  # Need more data for meaningful correlation across all conditions
                        # Show correlation summary across all wind conditions
                        excellent_wind = valid_data[valid_data['strong_minutes'] >= 80]
                        good_wind = valid_data[valid_data['strong_minutes'] >= 50] 
                        poor_wind = valid_data[valid_data['strong_minutes'] < 10]
                        moderate_wind = valid_data[(valid_data['strong_minutes'] >= 10) & (valid_data['strong_minutes'] < 50)]
                        
                        # Add clear definitions
                        st.markdown("#### 🏷️ **Wind Day Categories** (Morning Strong Wind Minutes)")
                        st.markdown("""
                        - **Excellent** (80+ minutes): Epic wing foiling conditions - sustained strong winds throughout morning
                        - **Good** (50+ minutes): Great wing foiling conditions - solid wind window  
                        - **Moderate** (10-49 minutes): Marginal conditions - short wind windows
                        - **Poor** (<10 minutes): Unflyable - minimal or no strong wind
                        """)
                        
                        col1, col2, col3, col4 = st.columns(4)
                        
                        with col1:
                            st.metric("Excellent Days", len(excellent_wind), 
                                    help="80+ strong wind minutes")
                            if not excellent_wind.empty:
                                avg_diff = excellent_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        with col2:
                            st.metric("Good Days", len(good_wind), 
                                    help="50+ strong wind minutes")
                            if not good_wind.empty:
                                avg_diff = good_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        with col3:
                            st.metric("Moderate Days", len(moderate_wind),
                                    help="10-49 strong wind minutes") 
                            if not moderate_wind.empty:
                                avg_diff = moderate_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        with col4:
                            st.metric("Poor Days", len(poor_wind),
                                    help="<10 strong wind minutes") 
                            if not poor_wind.empty:
                                avg_diff = poor_wind['min_temp_differential_c'].mean()
                                st.write(f"**Avg Temp Diff:** {avg_diff:.1f}°C")
                        
                        # Data quality info
                        missing_weather = len(merged_data) - len(valid_data)
                        if missing_weather > 0:
                            st.warning(f"⚠️ **Data Quality**: {missing_weather} days excluded due to missing temperature differential data")
                        
                        st.info(f"📊 **Full Dataset Correlation**: Analysis based on {len(valid_data)} days with complete weather + wind data across all wind conditions")
                    
                        # KEY INSIGHTS SECTION - Highlight the surprising findings
                        st.markdown("#### 🔍 **Key Insights from Temperature Differential Analysis**")
                        
                        # Calculate correlation coefficient
                        correlation_coef = valid_data['min_temp_differential_c'].corr(valid_data['strong_minutes'])
                        
                        if correlation_coef > -0.5:  # Weak or positive correlation
                            st.error(f"""
                            🚨 **UNEXPECTED RESULT**: Temperature differential correlation is {correlation_coef:.3f}
                            
                            **Traditional Katabatic Theory**: Expects STRONG negative correlation (colder mountain air → stronger downslope winds)  
                            **Your Data Shows**: {'Weak negative' if correlation_coef < 0 else 'Positive'} correlation
                            
                            **Possible Explanations**:
                            - Morrison wind patterns may not be pure katabatic flows
                            - Other factors (synoptic weather, local heating) may dominate
                            - Different elevation stations may not capture true mountain-valley differential
                            - Sample size or seasonal effects
                            """)
                        else:
                            st.success(f"""
                            ✅ **EXPECTED RESULT**: Strong negative correlation ({correlation_coef:.3f})
                            
                            This supports traditional katabatic wind theory - stronger temperature inversions produce stronger downslope winds.
                            """)
                        
                        # Highlight the most surprising finding from the temperature bins
                        if 'temp_diff_bin' in valid_data.columns:
                            bin_analysis = valid_data.copy()
                            bin_analysis['temp_diff_bin'] = pd.cut(bin_analysis['min_temp_differential_c'], 
                                                                 bins=[-10, -5, -2, 0, 2, 10], 
                                                                 labels=['Very Cold (-10 to -5°C)', 'Cold (-5 to -2°C)', 'Mild (-2 to 0°C)', 'Warm (0 to 2°C)', 'Hot (2+ °C)'])
                            
                            bin_summary = bin_analysis.groupby('temp_diff_bin', observed=True)['strong_minutes'].agg(['mean', 'count']).reset_index()
                            
                            if not bin_summary.empty:
                                best_bin = bin_summary.loc[bin_summary['mean'].idxmax()]
                                worst_bin = bin_summary.loc[bin_summary['mean'].idxmin()]
                                
                                st.info(f"""
                                🎯 **Best Conditions**: {best_bin['temp_diff_bin']} → {best_bin['mean']:.1f} avg strong minutes ({best_bin['count']} days)  
                                📉 **Worst Conditions**: {worst_bin['temp_diff_bin']} → {worst_bin['mean']:.1f} avg strong minutes ({worst_bin['count']} days)
                                """)
                    
                        # Show comprehensive correlations using all valid data
                        st.markdown("#### 🔬 **All Weather Variable Correlations**")
                        
                        # Calculate correlations for different variables
                        corr_vars = ['strong_minutes', 'min_temp_differential_c']
                        
                        # Add other weather variables if available
                        optional_vars = ['cloudcover_avg_pct', 'pressure_trend_mb', 'morning_avg_wind_mph', 'morning_max_wind_mph']
                        for var in optional_vars:
                            if var in valid_data.columns:
                                corr_vars.append(var)
                        
                        if len(corr_vars) >= 3:
                            corr_data = valid_data[corr_vars].corr()
                            
                            # Focus on correlations with strong_minutes
                            wind_corr = corr_data['strong_minutes'].drop('strong_minutes')
                            
                            st.write("**Correlations with Strong Minutes (All Data):**")
                            for var, corr in wind_corr.items():
                                if pd.notna(corr):
                                    direction = "📈" if corr > 0 else "📉"
                                    strength = "Strong" if abs(corr) > 0.5 else "Moderate" if abs(corr) > 0.3 else "Weak"
                                    st.write(f"{direction} **{var}**: {corr:.3f} ({strength} correlation)")
                        
                        # Temperature differential distribution analysis
                        st.markdown("#### 📈 **Temperature Differential Distribution**")
                        
                        # Binned analysis 
                        valid_data['temp_diff_bin'] = pd.cut(valid_data['min_temp_differential_c'], 
                                                           bins=[-10, -5, -2, 0, 2, 10], 
                                                           labels=['Very Cold (-10 to -5°C)', 'Cold (-5 to -2°C)', 'Mild (-2 to 0°C)', 'Warm (0 to 2°C)', 'Hot (2+ °C)'])
                        
                        bin_analysis = valid_data.groupby('temp_diff_bin', observed=True)['strong_minutes'].agg(['mean', 'count']).reset_index()
                        bin_analysis.columns = ['Temperature Differential Range', 'Avg Strong Minutes', 'Days']
                        
                        if not bin_analysis.empty:
                            st.dataframe(bin_analysis, use_container_width=True, hide_index=True)
                            
                            # Find the optimal temperature differential range
                            best_bin = bin_analysis.loc[bin_analysis['Avg Strong Minutes'].idxmax()]
                            st.success(f"🎯 **Optimal Conditions**: {best_bin['Temperature Differential Range']} produces {best_bin['Avg Strong Minutes']:.1f} average strong minutes ({best_bin['Days']} days)")
                        
                        # Add scatter plot visualization
                        st.markdown("#### 📈 **Temperature Differential vs Wind Strength**")
                        
                        try:
                            import plotly.express as px
                            import plotly.graph_objects as go
                            import numpy as np
                            
                            # Create scatter plot
                            fig = px.scatter(
                                valid_data, 
                                x='min_temp_differential_c', 
                                y='strong_minutes',
                                title='Temperature Differential vs Strong Wind Minutes',
                                labels={
                                    'min_temp_differential_c': 'Temperature Differential (°C)',
                                    'strong_minutes': 'Strong Wind Minutes'
                                },
                                hover_data=['date']
                            )
                            
                            # Add trend line
                            fig.add_trace(
                                go.Scatter(
                                    x=valid_data['min_temp_differential_c'],
                                    y=np.poly1d(np.polyfit(valid_data['min_temp_differential_c'], valid_data['strong_minutes'], 1))(valid_data['min_temp_differential_c']),
                                    mode='lines',
                                    name='Trend Line',
                                    line=dict(dash='dash', color='red')
                                )
                            )
                            
                            fig.update_layout(height=400)
                            st.plotly_chart(fig, use_container_width=True)
                            
                            # Calculate and display correlation coefficient
                            correlation_coef = valid_data['min_temp_differential_c'].corr(valid_data['strong_minutes'])
                            st.info(f"📊 **Correlation Coefficient**: {correlation_coef:.3f} {'(Strong)' if abs(correlation_coef) > 0.7 else '(Moderate)' if abs(correlation_coef) > 0.5 else '(Weak)'}")
                            
                        except ImportError:
                            st.info("Install plotly for scatter plot visualization")
                        except Exception as e:
                            st.warning(f"Visualization error: {e}")
                    else:
                        st.warning(f"⚠️ **Insufficient valid data**: Need at least 10 days with both wind and temperature differential data for comprehensive correlation analysis")
                        st.info(f"Currently have {len(valid_data)} days with complete data out of {len(merged_data)} total days")
                    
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
                    title='Morning Avg Wind vs Overnight Temperature Differential (Evergreen - Wheat Ridge 2)',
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