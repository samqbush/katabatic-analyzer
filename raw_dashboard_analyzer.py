"""Raw Data & Causation Analyzer

Provides day-level aggregation joining morning Ecowitt wind data with prior-night
NOAA weather station metrics to explore causal drivers of good wind days.

Traceability: All derived metrics are computed from raw rows in existing tables:
 - wind_data (5-min) -> morning_* metrics, strong_minutes, strong_event_count
 - wind_sessions -> session_count, best_session_quality, total_session_minutes
 - weather_data (hourly) -> overnight metrics (23:00 prev day to 06:00 target day)
 - overnight_temperature_evolution (optional) -> differential & cooling rates

No persistence: values computed on demand to allow iteration of formulas.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List, Dict, Tuple
from datetime import datetime, timedelta
import sqlite3
import logging
import math
import pandas as pd

from config import ANALYSIS_CONFIG, DATABASE_CONFIG

logger = logging.getLogger(__name__)


EXPECTED_MORNING_SLOTS = (ANALYSIS_CONFIG['morning_end_hour'] - ANALYSIS_CONFIG['morning_start_hour']) * 60 // 5


@dataclass
class DayWindMetrics:
    date: str
    morning_avg_wind_mph: Optional[float]
    morning_max_wind_mph: Optional[float]
    strong_event_count: int
    strong_minutes: int
    strong_minutes_6_8am: int  # Strong minutes in core katabatic window (6-8am)
    strong_minutes_8_9am: int  # Strong minutes in extended window (8-9am)
    strong_minutes_after_9am: int  # Strong minutes after 9am
    session_count: int
    best_session_quality: Optional[str]
    total_session_minutes: int
    data_quality: str
    data_quality_note: Optional[str]


@dataclass
class OvernightMetrics:
    date: str  # Target morning date
    min_temp_differential_c: Optional[float]
    peak_inversion_hour_local: Optional[int]
    cloudcover_avg_pct: Optional[float]
    pressure_trend_mb: Optional[float]
    valley_cooling_rate_c_per_hr: Optional[float]
    differential_change_rate_c_per_hr: Optional[float]
    sources: List[str]


class RawDataCausationAnalyzer:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_CONFIG['path']

    # --- Low-level helpers ---
    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=DATABASE_CONFIG.get('timeout', 30))

    # --- Morning wind metrics ---
    def get_morning_wind_metrics(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Aggregate morning wind metrics per day.

        Returns DataFrame with columns defined in DayWindMetrics + slot_count.
        """
        query = """
            SELECT date, datetime_local, wind_speed, is_strong_wind_event,
                   strftime('%H', datetime_local) as hour
            FROM wind_data
            WHERE date BETWEEN ? AND ? AND is_morning_hours = 1
            ORDER BY datetime_local
        """
        with self._connect() as conn:
            df = pd.read_sql_query(query, conn, params=(start_date, end_date))

        if df.empty:
            return pd.DataFrame(columns=[f.name for f in DayWindMetrics.__dataclass_fields__.values()])

        grouped = []
        for date, g in df.groupby('date'):
            speeds = g['wind_speed'].dropna()
            slot_count = len(g)
            strong_events = g['is_strong_wind_event'].sum()
            strong_minutes = int(strong_events * 5)
            
            # Calculate time-based breakdown of strong wind events
            strong_6_8am = g[g['hour'].isin(['06', '07'])]['is_strong_wind_event'].sum() * 5
            strong_8_9am = g[g['hour'] == '08']['is_strong_wind_event'].sum() * 5
            strong_after_9am = g[g['hour'].astype(int) >= 9]['is_strong_wind_event'].sum() * 5
            
            if speeds.empty:
                avg_speed = None
                max_speed = None
            else:
                avg_speed = float(speeds.mean())
                max_speed = float(speeds.max())

            # Data quality assessment
            completeness = slot_count / EXPECTED_MORNING_SLOTS if EXPECTED_MORNING_SLOTS else 0
            if completeness >= 0.9:
                quality = 'complete'
                note = None
            elif completeness >= 0.6:
                quality = 'partial'
                note = f"{slot_count} of {EXPECTED_MORNING_SLOTS} expected 5-min slots"
            else:
                quality = 'incomplete'
                note = f"Only {slot_count} of {EXPECTED_MORNING_SLOTS} slots"  # severe gap

            # Sessions - try to get existing, or detect on-demand for days with strong wind
            sessions_df = self._get_sessions_for_date(date)
            if sessions_df.empty and strong_events >= 10:  # If no sessions but significant wind, detect them
                sessions_df = self._detect_sessions_on_demand(date)
            
            session_count = len(sessions_df)
            total_session_minutes = int(sessions_df['duration_minutes'].sum()) if not sessions_df.empty else 0
            best_quality = None if sessions_df.empty else sessions_df.sort_values(
                'quality_rating', key=lambda s: s.map({'epic': 3, 'excellent': 2, 'good': 1, 'marginal': 0})
            ).iloc[-1]['quality_rating']

            grouped.append({
                'date': date,
                'morning_avg_wind_mph': avg_speed,
                'morning_max_wind_mph': max_speed,
                'strong_event_count': int(strong_events),
                'strong_minutes': strong_minutes,
                'strong_minutes_6_8am': int(strong_6_8am),
                'strong_minutes_8_9am': int(strong_8_9am),
                'strong_minutes_after_9am': int(strong_after_9am),
                'session_count': session_count,
                'best_session_quality': best_quality,
                'total_session_minutes': total_session_minutes,
                'data_quality': quality,
                'data_quality_note': note,
            })

        return pd.DataFrame(grouped)

    def get_weather_station_info(self, start_date: str, end_date: str) -> Dict:
        """Get information about weather stations used for temperature differentials"""
        with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
            query = """
                SELECT location_key, location_name, datetime, 
                       COUNT(*) as record_count,
                       MIN(datetime) as first_record,
                       MAX(datetime) as last_record
                FROM weather_data 
                WHERE DATE(datetime) BETWEEN ? AND ?
                  AND strftime('%H', datetime) IN ('23','00','01','02','03','04','05','06')
                GROUP BY location_key, location_name
                ORDER BY location_key
            """
            df = pd.read_sql_query(query, conn, params=[start_date, end_date])
            
            result = {
                'stations_found': len(df),
                'date_range': f"{start_date} to {end_date}",
                'stations': []
            }
            
            for _, row in df.iterrows():
                result['stations'].append({
                    'location_key': row['location_key'],
                    'location_name': row['location_name'],
                    'records': int(row['record_count']),
                    'first_data': row['first_record'],
                    'last_data': row['last_record']
                })
            
            return result

    def _detect_sessions_on_demand(self, date: str) -> pd.DataFrame:
        """Detect sessions on-demand for days with significant wind activity but no stored sessions"""
        try:
            from session_analyzer import WindSessionAnalyzer
            from database import WindDatabase
            db = WindDatabase()
            session_analyzer = WindSessionAnalyzer(db)
            sessions = session_analyzer.detect_sessions(date, morning_only=True)
            
            # Convert to DataFrame format matching stored sessions
            if sessions:
                session_data = []
                for session in sessions:
                    session_data.append({
                        'date': date,
                        'start_time': session.get('start_time', ''),
                        'end_time': session.get('end_time', ''),
                        'duration_minutes': session.get('duration_minutes', 0),
                        'avg_speed': session.get('avg_speed', 0),
                        'max_speed': session.get('max_speed', 0),
                        'min_speed': session.get('min_speed', 0),
                        'quality_rating': session.get('quality_rating', 'marginal'),
                        'session_type': 'morning_katabatic'
                    })
                return pd.DataFrame(session_data)
            return pd.DataFrame()
        except Exception as e:
            logger.warning(f"Failed to detect sessions on-demand for {date}: {e}")
            return pd.DataFrame()

    def _get_sessions_for_date(self, date: str) -> pd.DataFrame:
        query = """
            SELECT date, start_time, end_time, duration_minutes, avg_speed, max_speed,
                   min_speed, quality_rating, session_type
            FROM wind_sessions WHERE date = ?
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=(date,))

    # --- Overnight metrics ---
    def get_overnight_metrics(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Compute overnight metrics for each morning date.

        Overnight window for day D: 23:00 previous day to 06:00 D local.
        We rely on weather_data rows (hourly) for locations 'morrison' & 'evergreen'.
        """
        # We need weather rows covering (start_date -1) 23:00 through (end_date) 06:00
        start_prev = (datetime.fromisoformat(start_date) - timedelta(days=1)).strftime('%Y-%m-%d')
        query = """
            SELECT location_key, datetime, temp_c, pressure_mb, cloudcover, windspeed_kph
            FROM weather_data
            WHERE DATE(datetime) BETWEEN ? AND ?
        """
        with self._connect() as conn:
            wdf = pd.read_sql_query(query, conn, params=(start_prev, end_date))

        if wdf.empty:
            return pd.DataFrame(columns=[f.name for f in OvernightMetrics.__dataclass_fields__.values()])

        # Parse datetime with mixed formats
        wdf['dt'] = pd.to_datetime(wdf['datetime'], format='mixed')
        wdf['date'] = wdf['dt'].dt.strftime('%Y-%m-%d')
        wdf['hour'] = wdf['dt'].dt.hour

        results: List[Dict] = []
        target_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        for target in target_dates:
            target_str = target.strftime('%Y-%m-%d')
            prev_str = (target - timedelta(days=1)).strftime('%Y-%m-%d')

            # Filter rows for window
            window_rows = wdf[(
                ((wdf['date'] == prev_str) & (wdf['hour'] == 23)) |
                ((wdf['date'] == target_str) & (wdf['hour'].isin([0,1,2,3,4,5,6])))
            )]
            if window_rows.empty:
                results.append({
                    'date': target_str,
                    'min_temp_differential_c': None,
                    'peak_inversion_hour_local': None,
                    'cloudcover_avg_pct': None,
                    'pressure_trend_mb': None,
                    'valley_cooling_rate_c_per_hr': None,
                    'differential_change_rate_c_per_hr': None,
                    'sources': [],
                })
                continue

            # Pivot by location
            pivot = window_rows.pivot_table(index='dt', columns='location_key', values='temp_c', aggfunc='mean')
            differential = None
            min_diff = None
            peak_hour = None
            diff_change_rate = None
            cooling_rate = None
            sources = ['weather_data']
            
            # Check for new NOAA location keys first, then fall back to old keys
            morrison_col = None
            evergreen_col = None
            
            if 'morrison_area' in pivot.columns and 'evergreen_area' in pivot.columns:
                morrison_col = 'morrison_area'
                evergreen_col = 'evergreen_area'
            elif 'morrison' in pivot.columns and 'evergreen' in pivot.columns:
                morrison_col = 'morrison'
                evergreen_col = 'evergreen'
            
            if morrison_col and evergreen_col:
                differential_series = pivot[evergreen_col] - pivot[morrison_col]
                if not differential_series.empty:
                    min_diff = float(differential_series.min())  # most negative = strongest inversion
                    peak_ts = differential_series.idxmin()
                    peak_hour = int(peak_ts.hour)
                    # Differential change rate via simple linear fit (hours vs differential)
                    hours = (differential_series.index - differential_series.index[0]).total_seconds() / 3600.0
                    if len(hours) > 1:
                        # linear regression slope
                        x = hours.values
                        y = differential_series.values
                        x_mean = x.mean(); y_mean = y.mean()
                        denom = ((x - x_mean)**2).sum()
                        if denom != 0:
                            slope = ((x - x_mean) * (y - y_mean)).sum() / denom
                            diff_change_rate = float(slope)
            else:
                min_diff = None
                peak_hour = None

            # Cloud cover average (Morrison preferred else first available)
            morrison_rows = window_rows[window_rows['location_key'] == (morrison_col or 'morrison')]
            cloudcover_avg = float(morrison_rows['cloudcover'].mean()) if not morrison_rows['cloudcover'].dropna().empty else None

            # Pressure trend (Morrison) 23:00 prev to latest <=06:00 target
            pressure_trend = None
            if not morrison_rows.empty:
                first_row = morrison_rows.sort_values('dt').iloc[0]
                last_row = morrison_rows.sort_values('dt').iloc[-1]
                if pd.notna(first_row['pressure_mb']) and pd.notna(last_row['pressure_mb']):
                    pressure_trend = float(last_row['pressure_mb'] - first_row['pressure_mb'])

            # Valley cooling rate: morrison temp linear slope if enough points
            if not morrison_rows.empty and morrison_rows['temp_c'].notna().sum() > 1:
                tseries = morrison_rows.set_index('dt')['temp_c'].dropna()
                hours = (tseries.index - tseries.index[0]).total_seconds() / 3600.0
                x = hours.values; y = tseries.values
                x_mean = x.mean(); y_mean = y.mean()
                denom = ((x - x_mean)**2).sum()
                if denom != 0:
                    cooling_rate = float(((x - x_mean) * (y - y_mean)).sum() / denom)

            results.append({
                'date': target_str,
                'min_temp_differential_c': min_diff,
                'peak_inversion_hour_local': peak_hour,
                'cloudcover_avg_pct': cloudcover_avg,
                'pressure_trend_mb': pressure_trend,
                'valley_cooling_rate_c_per_hr': cooling_rate,
                'differential_change_rate_c_per_hr': diff_change_rate,
                'sources': sources,
            })

        return pd.DataFrame(results)

    # --- Classification ---
    def classify_good_wind_days(self, daily_df: pd.DataFrame) -> pd.DataFrame:
        if daily_df.empty:
            daily_df['category'] = []
            return daily_df

        def classify(row):
            avg_w = row['morning_avg_wind_mph'] or 0
            strong_minutes = row['strong_minutes']
            best_q = row['best_session_quality'] or ''
            if avg_w >= 20 or best_q == 'epic':
                return 'epic'
            if avg_w >= 15 and (best_q in {'excellent', 'good', 'epic'} or strong_minutes >= 20):
                return 'solid'
            if avg_w >= 12 or best_q == 'marginal':
                return 'marginal'
            return 'light'

        daily_df['category'] = daily_df.apply(classify, axis=1)
        daily_df['is_good_wind_day'] = daily_df['category'].isin(['epic', 'solid'])
        return daily_df

    # --- Merge ---
    def merge_day_level(self, wind_df: pd.DataFrame, overnight_df: pd.DataFrame) -> pd.DataFrame:
        if wind_df.empty and overnight_df.empty:
            return pd.DataFrame()
        merged = pd.merge(wind_df, overnight_df, on='date', how='outer')
        merged = merged.sort_values('date')
        return merged

    # --- Correlations (basic) ---
    def compute_correlations(self, day_df: pd.DataFrame) -> Dict[str, Optional[float]]:
        if day_df.empty:
            return {'pearson_inversion_avgwind': None, 'spearman_inversion_avgwind': None, 'n': 0}
        sub = day_df.dropna(subset=['min_temp_differential_c', 'morning_avg_wind_mph'])
        if len(sub) < 3:
            return {'pearson_inversion_avgwind': None, 'spearman_inversion_avgwind': None, 'n': len(sub)}
        
        try:
            from scipy.stats import pearsonr, spearmanr  # optional dependency
            pr, _ = pearsonr(sub['min_temp_differential_c'], sub['morning_avg_wind_mph'])
            sr, _ = spearmanr(sub['min_temp_differential_c'], sub['morning_avg_wind_mph'])
            return {
                'pearson_inversion_avgwind': float(pr),
                'spearman_inversion_avgwind': float(sr),
                'n': len(sub)
            }
        except ImportError:
            # Fallback manual Pearson (no scipy available)
            x = sub['min_temp_differential_c'].values
            y = sub['morning_avg_wind_mph'].values
            
            x_mean = x.mean()
            y_mean = y.mean()
            numerator = ((x - x_mean) * (y - y_mean)).sum()
            x_sq = ((x - x_mean) ** 2).sum()
            y_sq = ((y - y_mean) ** 2).sum()
            if x_sq == 0 or y_sq == 0:
                pr = 0
            else:
                pr = numerator / (x_sq * y_sq) ** 0.5
            
            return {
                'pearson_inversion_avgwind': float(pr),
                'spearman_inversion_avgwind': None,  # Would need scipy for Spearman
                'n': len(sub)
            }
        except Exception:
            return {'pearson_inversion_avgwind': None, 'spearman_inversion_avgwind': None, 'n': len(sub)}
            x_mean = x.mean(); y_mean = y.mean()
            num = ((x - x_mean) * (y - y_mean)).sum()
            denom = math.sqrt(((x - x_mean)**2).sum() * ((y - y_mean)**2).sum()) or 0
            pr = num / denom if denom else None
            return {
                'pearson_inversion_avgwind': float(pr) if pr is not None else None,
                'spearman_inversion_avgwind': None,
                'n': len(sub)
            }

    def probability_table(self, day_df: pd.DataFrame) -> pd.DataFrame:
        if day_df.empty:
            return pd.DataFrame()
        df = day_df.dropna(subset=['min_temp_differential_c']).copy()
        if df.empty:
            return pd.DataFrame()
        # Bucket absolute inversion strength
        def bucket(val):
            if val is None or pd.isna(val):
                return None
            a = abs(val)
            if a < 1: return '<1C'
            if a < 2: return '1-1.9C'
            if a < 3: return '2-2.9C'
            return '>=3C'
        df['inversion_bucket'] = df['min_temp_differential_c'].apply(bucket)
        g = df.groupby('inversion_bucket').agg(
            days=('date', 'count'),
            good_days=('is_good_wind_day', 'sum'),
            median_avg_wind=('morning_avg_wind_mph', 'median')
        )
        g['prob_good_day'] = g['good_days'] / g['days']
        return g.reset_index()
    
    def get_extended_morning_wind_metrics(self, start_date: str, end_date: str, 
                                        wind_threshold: float = None) -> pd.DataFrame:
        """Get morning wind metrics including extended time window (6-9am)
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)  
            wind_threshold: Custom wind threshold (defaults to config value)
            
        Returns:
            DataFrame with extended morning metrics including 6-8am and 8-9am analysis
        """
        if wind_threshold is None:
            wind_threshold = ANALYSIS_CONFIG['wind_threshold_mph']
            
        with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
            # Get all morning data (6-9am)
            query = """
                SELECT 
                    date,
                    strftime('%H', datetime_local) as hour,
                    wind_speed,
                    wind_direction,
                    CASE WHEN wind_speed >= ? THEN 1 ELSE 0 END as is_strong_wind
                FROM wind_data 
                WHERE date BETWEEN ? AND ?
                AND strftime('%H', datetime_local) IN ('06', '07', '08')
                ORDER BY date, datetime_local
            """
            df = pd.read_sql_query(query, conn, params=(wind_threshold, start_date, end_date))
            
        if df.empty:
            return pd.DataFrame()
            
        # Analyze by date and time window
        results = []
        for date in df['date'].unique():
            day_data = df[df['date'] == date]
            
            # 6-8am analysis (traditional)
            morning_6_8 = day_data[day_data['hour'].isin(['06', '07'])]
            # 8-9am analysis (extended)  
            morning_8_9 = day_data[day_data['hour'] == '08']
            # Full 6-9am analysis
            morning_full = day_data
            
            result = {
                'date': date,
                # Traditional 6-8am metrics
                'morning_6_8_avg_wind': morning_6_8['wind_speed'].mean() if not morning_6_8.empty else None,
                'morning_6_8_max_wind': morning_6_8['wind_speed'].max() if not morning_6_8.empty else None,
                'morning_6_8_strong_minutes': morning_6_8['is_strong_wind'].sum() * 5,  # Convert to minutes
                'morning_6_8_measurements': len(morning_6_8),
                
                # Extended 8-9am metrics
                'morning_8_9_avg_wind': morning_8_9['wind_speed'].mean() if not morning_8_9.empty else None,
                'morning_8_9_max_wind': morning_8_9['wind_speed'].max() if not morning_8_9.empty else None,
                'morning_8_9_strong_minutes': morning_8_9['is_strong_wind'].sum() * 5,
                'morning_8_9_measurements': len(morning_8_9),
                
                # Full 6-9am metrics
                'morning_full_avg_wind': morning_full['wind_speed'].mean() if not morning_full.empty else None,
                'morning_full_max_wind': morning_full['wind_speed'].max() if not morning_full.empty else None,
                'morning_full_strong_minutes': morning_full['is_strong_wind'].sum() * 5,
                'morning_full_measurements': len(morning_full),
            }
            results.append(result)
            
        return pd.DataFrame(results)
    
    def classify_wind_days_configurable(self, wind_df: pd.DataFrame, 
                                      excellent_threshold: int = None,
                                      good_threshold: int = None,
                                      marginal_threshold: int = None) -> pd.DataFrame:
        """Classify wind days using configurable thresholds
        
        Args:
            wind_df: DataFrame with strong_minutes column
            excellent_threshold: Minutes threshold for excellent days (default from config)
            good_threshold: Minutes threshold for good days (default from config)
            marginal_threshold: Minutes threshold for marginal days (default from config)
            
        Returns:
            DataFrame with wind day classifications
        """
        df = wind_df.copy()
        
        # Use config defaults if not provided
        if excellent_threshold is None:
            excellent_threshold = ANALYSIS_CONFIG['excellent_day_threshold_minutes']
        if good_threshold is None:
            good_threshold = ANALYSIS_CONFIG['good_day_threshold_minutes'] 
        if marginal_threshold is None:
            marginal_threshold = ANALYSIS_CONFIG['marginal_day_threshold_minutes']
            
        # Classify days based on strong minutes
        def classify_day(strong_minutes):
            if pd.isna(strong_minutes):
                return 'unknown'
            elif strong_minutes >= excellent_threshold:
                return 'excellent'
            elif strong_minutes >= good_threshold:
                return 'good'
            elif strong_minutes >= marginal_threshold:
                return 'marginal'
            else:
                return 'poor'
        
        # Use morning_6_8_strong_minutes if available, fallback to strong_minutes
        minutes_col = 'morning_6_8_strong_minutes' if 'morning_6_8_strong_minutes' in df.columns else 'strong_minutes'
        df['wind_day_category'] = df[minutes_col].apply(classify_day)
        
        return df
    
    def get_wind_pattern_analysis(self, start_date: str, end_date: str, 
                                category_filter: str = 'excellent') -> Dict:
        """Analyze wind patterns for specific day categories
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            category_filter: Wind day category to analyze ('excellent', 'good', etc.)
            
        Returns:
            Dict with wind pattern insights for the specified category
        """
        # Get extended wind metrics and classify days
        wind_df = self.get_extended_morning_wind_metrics(start_date, end_date)
        if wind_df.empty:
            return {'error': 'No wind data available'}
            
        classified_df = self.classify_wind_days_configurable(wind_df)
        
        # Filter to specific category
        category_days = classified_df[classified_df['wind_day_category'] == category_filter]
        
        if category_days.empty:
            return {
                'category': category_filter,
                'total_days': 0,
                'message': f'No {category_filter} days found in date range'
            }
            
        # Get detailed wind data for category days
        category_dates = category_days['date'].tolist()
        
        with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
            placeholders = ','.join(['?'] * len(category_dates))
            query = f"""
                SELECT 
                    date,
                    strftime('%H', datetime_local) as hour,
                    wind_speed,
                    wind_direction
                FROM wind_data 
                WHERE date IN ({placeholders})
                AND strftime('%H', datetime_local) IN ('06', '07', '08')
                AND wind_speed >= ?
                ORDER BY date, datetime_local
            """
            params = category_dates + [ANALYSIS_CONFIG['wind_threshold_mph']]
            strong_wind_data = pd.read_sql_query(query, conn, params=params)
        
        analysis = {
            'category': category_filter,
            'total_days': len(category_days),
            'date_range': f"{start_date} to {end_date}",
            'avg_strong_minutes_6_8': category_days['morning_6_8_strong_minutes'].mean(),
            'avg_strong_minutes_8_9': category_days['morning_8_9_strong_minutes'].mean(),
            'avg_strong_minutes_full': category_days['morning_full_strong_minutes'].mean(),
        }
        
        if not strong_wind_data.empty:
            # Wind direction analysis
            valid_directions = strong_wind_data.dropna(subset=['wind_direction'])
            if not valid_directions.empty:
                analysis['predominant_direction'] = valid_directions['wind_direction'].mode().iloc[0] if not valid_directions['wind_direction'].mode().empty else None
                analysis['avg_direction'] = valid_directions['wind_direction'].mean()
                analysis['direction_consistency'] = 1 - (valid_directions['wind_direction'].std() / 180)  # Normalized consistency
            
            # Hour-by-hour patterns
            hourly_patterns = strong_wind_data.groupby('hour')['wind_speed'].agg(['mean', 'count']).round(2)
            analysis['hourly_patterns'] = hourly_patterns.to_dict('index')
            
            # Transition analysis (6-8am vs 8-9am strength)
            transition_data = []
            for date in category_dates:
                day_6_8 = category_days[category_days['date'] == date]['morning_6_8_strong_minutes'].iloc[0]
                day_8_9 = category_days[category_days['date'] == date]['morning_8_9_strong_minutes'].iloc[0]
                if pd.notna(day_6_8) and pd.notna(day_8_9):
                    transition_data.append({
                        'date': date,
                        'continues_strong': day_8_9 >= 15,  # 8-9am has at least 15 min strong wind
                        'ratio_8_9_to_6_8': day_8_9 / max(day_6_8, 1)  # Avoid division by zero
                    })
            
            if transition_data:
                transition_df = pd.DataFrame(transition_data)
                analysis['transition_analysis'] = {
                    'days_continuing_strong': transition_df['continues_strong'].sum(),
                    'continuation_rate': transition_df['continues_strong'].mean(),
                    'avg_strength_ratio': transition_df['ratio_8_9_to_6_8'].mean()
                }
        
        return analysis


__all__ = [
    'RawDataCausationAnalyzer'
]
