"""
Wind analysis for morning wind patterns
Analyzes wind patterns to identify strong wind events during morning hours
"""
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional

from config import ANALYSIS_CONFIG
from database import WindDatabase
from session_analyzer import WindSessionAnalyzer
from timezone_utils import get_morrison_now, get_date_string

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WindAnalyzer:
    """Analyzes wind data to detect strong morning wind events"""
    
    def __init__(self, database: WindDatabase = None):
        """
        Initialize the analyzer
        
        Args:
            database (WindDatabase): Database instance for data access
        """
        self.db = database or WindDatabase()
        self.session_analyzer = WindSessionAnalyzer(self.db)
        self.threshold_mph = ANALYSIS_CONFIG['wind_threshold_mph']
        self.morning_start = ANALYSIS_CONFIG['morning_start_hour']
        self.morning_end = ANALYSIS_CONFIG['morning_end_hour']
        
        logger.info(f"Wind analyzer initialized with threshold {self.threshold_mph} mph")
    
    def detect_strong_wind_events(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        Detect strong wind events in the given date range
        
        Args:
            start_date (str): Start date (YYYY-MM-DD), defaults to last 7 days
            end_date (str): End date (YYYY-MM-DD), defaults to yesterday
            
        Returns:
            pd.DataFrame: Detected strong wind events
        """
        # Set default date range if not provided
        if not end_date:
            end_date = get_date_string(get_morrison_now() - timedelta(days=1))
        if not start_date:
            start_date = get_date_string(get_morrison_now() - timedelta(days=7))
        
        # Get morning wind data
        df = self.db.get_wind_data(start_date, end_date, morning_only=True)
        
        if df.empty:
            logger.warning(f"No morning wind data found for {start_date} to {end_date}")
            return pd.DataFrame()
        
        # Filter for strong wind events (wind speed > threshold during morning hours)
        strong_wind_mask = (df['wind_speed'] > self.threshold_mph) & df['is_morning_hours']
        strong_wind_events = df[strong_wind_mask].copy()
        
        if not strong_wind_events.empty:
            # Add derived columns
            strong_wind_events['event_strength'] = self._categorize_event_strength(strong_wind_events['wind_speed'])
            strong_wind_events['time_of_day'] = pd.to_datetime(strong_wind_events['datetime_local']).dt.strftime('%H:%M')
            
        logger.info(f"Detected {len(strong_wind_events)} strong wind events between {start_date} and {end_date}")
        return strong_wind_events
    
    def _categorize_event_strength(self, wind_speeds: pd.Series) -> pd.Series:
        """
        Categorize strong wind event strength based on wind speed
        
        Args:
            wind_speeds (pd.Series): Wind speed values
            
        Returns:
            pd.Series: Event strength categories
        """
        conditions = [
            wind_speeds < 20,
            (wind_speeds >= 20) & (wind_speeds < 30),
            (wind_speeds >= 30) & (wind_speeds < 40),
            wind_speeds >= 40
        ]
        
        choices = ['Moderate', 'Strong', 'Very Strong', 'Extreme']
        
        return pd.Series(np.select(conditions, choices, default='Unknown'), index=wind_speeds.index)
    
    def analyze_daily_patterns(self, start_date: str = None, end_date: str = None, morning_only: bool = False) -> Dict:
        """
        Analyze daily wind patterns
        
        Args:
            start_date (str): Start date (YYYY-MM-DD)
            end_date (str): End date (YYYY-MM-DD)
            morning_only (bool): Only analyze morning hours data (6-8am)
            
        Returns:
            Dict: Daily pattern analysis results
        """
        # Set default date range
        if not end_date:
            end_date = get_date_string(get_morrison_now() - timedelta(days=1))
        if not start_date:
            start_date = get_date_string(get_morrison_now() - timedelta(days=7))
        
        # Get wind data for the period with optional morning filtering
        df = self.db.get_wind_data(start_date, end_date, morning_only=morning_only)
        
        if df.empty:
            return {}
        
        # Convert datetime for analysis
        df['datetime_local'] = pd.to_datetime(df['datetime_local'])
        df['hour'] = df['datetime_local'].dt.hour
        df['day_of_week'] = df['datetime_local'].dt.day_name()
        
        # Analyze by date
        daily_stats = df.groupby('date').agg({
            'wind_speed': ['mean', 'max', 'min', 'std'],
            'is_morning_hours': 'sum',  # Count of morning measurements
            'is_strong_wind_event': 'sum'  # Count of strong wind events
        }).round(2)
        
        # Flatten column names
        daily_stats.columns = ['_'.join(col).strip() for col in daily_stats.columns]
        
        # Analyze by hour (morning hours focus)
        morning_data = df[df['is_morning_hours'] == True]
        hourly_stats = morning_data.groupby('hour')['wind_speed'].agg(['mean', 'max', 'count']).round(2)
        
        # Day of week patterns
        dow_stats = df.groupby('day_of_week').agg({
            'wind_speed': 'mean',
            'is_strong_wind_event': 'sum'
        }).round(2)
        
        return {
            'daily_summary': daily_stats.to_dict('index'),
            'hourly_morning_patterns': hourly_stats.to_dict('index'),
            'day_of_week_patterns': dow_stats.to_dict('index'),
            'total_strong_wind_events': int(df['is_strong_wind_event'].sum()),
            'analysis_period': f"{start_date} to {end_date}",
            'morning_only': morning_only,
            'data_scope': 'Morning Hours (6-8am)' if morning_only else 'All Day (24 Hours)'
        }
    
    def get_event_summary(self, days: int = 7) -> Dict:
        """
        Get summary of strong wind events for recent period
        
        Args:
            days (int): Number of recent days to analyze
            
        Returns:
            Dict: Event summary statistics
        """
        end_date = get_date_string(get_morrison_now() - timedelta(days=1))
        start_date = get_date_string(get_morrison_now() - timedelta(days=days))
        
        events_df = self.detect_strong_wind_events(start_date, end_date)
        
        if events_df.empty:
            return {
                'total_events': 0,
                'strongest_wind_mph': 0,
                'latest_event_date': None,
                'average_wind_speed': 0,
                'events_by_day': {},
                'analysis_period': f"{start_date} to {end_date}"
            }
        
        # Calculate statistics
        total_events = len(events_df)
        strongest_wind = events_df['wind_speed'].max()
        latest_event = events_df['datetime_local'].max()
        avg_wind_speed = events_df['wind_speed'].mean()
        
        # Events by day
        events_by_day = events_df.groupby('date').size().to_dict()
        
        return {
            'total_events': total_events,
            'strongest_wind_mph': round(strongest_wind, 1),
            'latest_event_date': latest_event,
            'average_wind_speed': round(avg_wind_speed, 1),
            'events_by_day': events_by_day,
            'analysis_period': f"{start_date} to {end_date}"
        }
    
    def get_wind_direction_analysis(self, start_date: str = None, end_date: str = None) -> Dict:
        """
        Analyze wind direction patterns during strong wind events
        
        Args:
            start_date (str): Start date (YYYY-MM-DD)
            end_date (str): End date (YYYY-MM-DD)
            
        Returns:
            Dict: Wind direction analysis
        """
        events_df = self.detect_strong_wind_events(start_date, end_date)
        
        if events_df.empty or 'wind_direction' not in events_df.columns:
            return {}
        
        # Filter out null directions
        valid_directions = events_df.dropna(subset=['wind_direction'])
        
        if valid_directions.empty:
            return {'message': 'No valid wind direction data available'}
        
        # Categorize wind directions
        directions = valid_directions['wind_direction']
        direction_categories = pd.cut(
            directions,
            bins=[0, 45, 90, 135, 180, 225, 270, 315, 360],
            labels=['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'],
            include_lowest=True
        )
        
        direction_counts = direction_categories.value_counts().to_dict()
        
        return {
            'predominant_direction': direction_categories.mode().iloc[0] if not direction_categories.empty else None,
            'direction_distribution': direction_counts,
            'average_direction': round(directions.mean(), 1),
            'direction_std': round(directions.std(), 1)
        }
    
    def identify_trend_patterns(self, days: int = 30) -> Dict:
        """
        Identify trends in katabatic wind patterns over time
        
        Args:
            days (int): Number of days to analyze for trends
            
        Returns:
            Dict: Trend analysis results
        """
        end_date = get_date_string(get_morrison_now() - timedelta(days=1))
        start_date = get_date_string(get_morrison_now() - timedelta(days=days))
        
        # Get daily aggregated data
        df = self.db.get_wind_data(start_date, end_date, morning_only=True)
        
        if df.empty:
            return {'message': 'Insufficient data for trend analysis'}
        
        # Group by date and calculate daily metrics
        daily_metrics = df.groupby('date').agg({
            'wind_speed': ['max', 'mean'],
            'is_strong_wind_event': 'sum'
        })
        
        daily_metrics.columns = ['max_wind', 'avg_wind', 'katabatic_count']
        daily_metrics = daily_metrics.reset_index()
        daily_metrics['date'] = pd.to_datetime(daily_metrics['date'])
        
        # Calculate trends (simple linear regression)
        if len(daily_metrics) > 2:
            days_numeric = (daily_metrics['date'] - daily_metrics['date'].min()).dt.days
            
            # Wind speed trend
            wind_trend = np.polyfit(days_numeric, daily_metrics['avg_wind'], 1)[0]
            
            # Event frequency trend  
            event_trend = np.polyfit(days_numeric, daily_metrics['katabatic_count'], 1)[0]
            
            return {
                'wind_speed_trend_mph_per_day': round(wind_trend, 3),
                'event_frequency_trend_per_day': round(event_trend, 3),
                'trend_direction': 'increasing' if wind_trend > 0 else 'decreasing' if wind_trend < 0 else 'stable',
                'analysis_days': days,
                'data_points': len(daily_metrics)
            }
        
        return {'message': 'Insufficient data points for trend calculation'}
    
    def generate_analysis_report(self, days: int = 7) -> Dict:
        """
        Generate comprehensive analysis report
        
        Args:
            days (int): Number of recent days to analyze
            
        Returns:
            Dict: Complete analysis report
        """
        logger.info(f"Generating analysis report for last {days} days")
        
        # Get all analysis components
        event_summary = self.get_event_summary(days)
        daily_patterns = self.analyze_daily_patterns()
        direction_analysis = self.get_wind_direction_analysis()
        trend_patterns = self.identify_trend_patterns(min(days * 4, 30))  # Longer period for trends
        
        return {
            'event_summary': event_summary,
            'daily_patterns': daily_patterns,
            'wind_direction_analysis': direction_analysis,
            'trend_analysis': trend_patterns,
            'generated_at': get_morrison_now().isoformat(),
            'analysis_parameters': {
                'wind_threshold_mph': self.threshold_mph,
                'morning_hours': f"{self.morning_start}:00-{self.morning_end}:00",
                'analysis_days': days
            }
        }
    
    def analyze_sessions_for_date(self, date: str) -> List[Dict]:
        """
        Analyze wind sessions for a specific date
        
        Args:
            date (str): Date in YYYY-MM-DD format
            
        Returns:
            List[Dict]: Detected wind sessions
        """
        sessions = self.session_analyzer.detect_sessions(date)
        
        # Save sessions to database
        if sessions:
            self.db.insert_wind_sessions(sessions)
            logger.info(f"Saved {len(sessions)} sessions for {date}")
        
        return sessions
    
    def get_session_summary(self, days: int = 7) -> Dict:
        """
        Get session summary for recent days
        
        Args:
            days (int): Number of recent days to analyze
            
        Returns:
            Dict: Session summary statistics
        """
        return self.db.get_session_summary(days)
    
    def get_recent_sessions(self, limit: int = 10) -> pd.DataFrame:
        """
        Get recent wind sessions
        
        Args:
            limit (int): Maximum number of sessions to return
            
        Returns:
            pd.DataFrame: Recent wind sessions
        """
        end_date = get_date_string(get_morrison_now())
        start_date = get_date_string(get_morrison_now() - timedelta(days=30))
        
        return self.db.get_wind_sessions(
            start_date=start_date,
            end_date=end_date,
            limit=limit
        )
    
    def get_sessions_for_date_range(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        Get wind sessions for a date range
        
        Args:
            start_date (str): Start date (YYYY-MM-DD)
            end_date (str): End date (YYYY-MM-DD)
            
        Returns:
            pd.DataFrame: Wind sessions in the date range
        """
        return self.db.get_wind_sessions(start_date=start_date, end_date=end_date)

# Backward compatibility / typo alias expected by some legacy tests
KatabticAnalyzer = WindAnalyzer  # NOTE: original misspelling preserved for compatibility