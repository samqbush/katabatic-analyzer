"""
Wind Session Analyzer
Detects and analyzes sustained wind sessions for wing foiling conditions
"""
import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
import statistics

from config import ANALYSIS_CONFIG
from timezone_utils import get_morrison_now, get_date_string

# Set up logging
logger = logging.getLogger(__name__)

class WindSessionAnalyzer:
    """Analyzes wind data to detect sustained wind sessions"""
    
    def __init__(self, database):
        """
        Initialize session analyzer
        
        Args:
            database: WindDatabase instance
        """
        self.db = database
        self.session_config = {
            'min_duration_minutes': 15,          # Minimum session duration
            'min_speed_threshold': 13.0,         # Minimum wind speed (mph) - lowered to capture brief dips
            'max_gap_minutes': 15,               # Maximum gap between readings - increased tolerance
            'consistency_threshold': 0.3,        # Speed variation tolerance (0-1)
            'morning_start_hour': ANALYSIS_CONFIG['morning_start_hour'],
            'morning_end_hour': ANALYSIS_CONFIG['morning_end_hour'],
            'session_avg_threshold': 15.0        # Session average must be >= this for quality sessions
        }
        
        # Session quality thresholds
        self.quality_thresholds = {
            'epic': {'min_duration': 45, 'min_avg_speed': 20.0, 'max_consistency': 0.25},
            'excellent': {'min_duration': 30, 'min_avg_speed': 18.0, 'max_consistency': 0.35},
            'good': {'min_duration': 15, 'min_avg_speed': 15.0, 'max_consistency': 0.5},
            'marginal': {'min_duration': 5, 'min_avg_speed': 12.0, 'max_consistency': 1.0}
        }
        
        logger.info("Wind session analyzer initialized")
    
    def detect_sessions(self, date: str, morning_only: bool = True) -> List[Dict]:
        """
        Detect sustained wind sessions for a given date
        
        Args:
            date (str): Date in YYYY-MM-DD format
            morning_only (bool): Only analyze morning hours (6-8am)
            
        Returns:
            List[Dict]: Detected wind sessions with metadata
        """
        logger.info(f"Detecting wind sessions for {date}")
        
        # Get wind data for the date
        df = self.db.get_wind_data(
            start_date=date,
            end_date=date,
            morning_only=morning_only
        )
        
        if df.empty:
            logger.warning(f"No wind data found for {date}")
            return []
        
        # Sort by datetime and reset index
        df = df.sort_values('datetime_local').reset_index(drop=True)
        
        # Convert datetime_local to datetime objects for processing
        df['datetime_obj'] = pd.to_datetime(df['datetime_local'])
        
        # Find continuous wind periods above threshold
        sessions = []
        current_session = None
        
        for idx, row in df.iterrows():
            wind_speed = row.get('wind_speed')
            timestamp = row['datetime_obj']
            
            # Skip if no wind speed data
            if pd.isna(wind_speed):
                continue
            
            # Check if this reading qualifies for a session
            if wind_speed >= self.session_config['min_speed_threshold']:
                
                if current_session is None:
                    # Start new session
                    current_session = {
                        'start_time': timestamp,
                        'end_time': timestamp,
                        'readings': [wind_speed],
                        'timestamps': [timestamp]
                    }
                else:
                    # Check if this reading continues the current session
                    time_gap = (timestamp - current_session['end_time']).total_seconds() / 60
                    
                    if time_gap <= self.session_config['max_gap_minutes']:
                        # Continue current session
                        current_session['end_time'] = timestamp
                        current_session['readings'].append(wind_speed)
                        current_session['timestamps'].append(timestamp)
                    else:
                        # Gap too large, end current session and start new one
                        if self._is_valid_session(current_session):
                            sessions.append(self._process_session(current_session, date))
                        
                        # Start new session
                        current_session = {
                            'start_time': timestamp,
                            'end_time': timestamp,
                            'readings': [wind_speed],
                            'timestamps': [timestamp]
                        }
            else:
                # Wind speed below threshold, end current session if exists
                if current_session is not None:
                    if self._is_valid_session(current_session):
                        sessions.append(self._process_session(current_session, date))
                    current_session = None
        
        # Don't forget to process the last session
        if current_session is not None and self._is_valid_session(current_session):
            sessions.append(self._process_session(current_session, date))
        
        logger.info(f"Detected {len(sessions)} wind sessions for {date}")
        return sessions
    
    def _is_valid_session(self, session_data: Dict) -> bool:
        """
        Check if a session meets minimum requirements
        
        Args:
            session_data (Dict): Raw session data
            
        Returns:
            bool: True if session is valid
        """
        duration_minutes = (session_data['end_time'] - session_data['start_time']).total_seconds() / 60
        avg_speed = statistics.mean(session_data['readings']) if session_data['readings'] else 0
        
        return (
            duration_minutes >= self.session_config['min_duration_minutes'] and
            len(session_data['readings']) >= 3 and  # At least 3 readings
            avg_speed >= self.session_config['session_avg_threshold']  # Session average must be good
        )
    
    def _process_session(self, session_data: Dict, date: str) -> Dict:
        """
        Process raw session data into analyzed session
        
        Args:
            session_data (Dict): Raw session data
            date (str): Date string
            
        Returns:
            Dict: Processed session with analysis
        """
        readings = session_data['readings']
        start_time = session_data['start_time']
        end_time = session_data['end_time']
        
        # Calculate session metrics
        duration_minutes = int((end_time - start_time).total_seconds() / 60)
        avg_speed = statistics.mean(readings)
        max_speed = max(readings)
        min_speed = min(readings)
        
        # Calculate consistency score (lower = more consistent)
        if len(readings) > 1:
            speed_variance = statistics.stdev(readings)
            consistency_score = speed_variance / avg_speed  # Coefficient of variation
        else:
            consistency_score = 0.0
        
        # Determine session quality
        quality_rating = self._rate_session_quality(duration_minutes, avg_speed, consistency_score)
        
        # Generate gear recommendation
        gear_recommendation = self._get_gear_recommendation(avg_speed, max_speed, quality_rating)
        
        # Determine session type
        session_type = self._determine_session_type(start_time, end_time)
        
        return {
            'date': date,
            'start_time': start_time.strftime('%H:%M:%S'),
            'end_time': end_time.strftime('%H:%M:%S'),
            'duration_minutes': duration_minutes,
            'avg_speed': round(avg_speed, 1),
            'max_speed': round(max_speed, 1),
            'min_speed': round(min_speed, 1),
            'consistency_score': round(consistency_score, 3),
            'quality_rating': quality_rating,
            'session_type': session_type,
            'gear_recommendation': gear_recommendation
        }
    
    def _rate_session_quality(self, duration: int, avg_speed: float, consistency: float) -> str:
        """
        Rate session quality based on duration, speed, and consistency
        
        Args:
            duration (int): Session duration in minutes
            avg_speed (float): Average wind speed
            consistency (float): Consistency score (lower is better)
            
        Returns:
            str: Quality rating (epic, excellent, good, marginal)
        """
        # Check from highest to lowest quality
        for quality, thresholds in self.quality_thresholds.items():
            if (duration >= thresholds['min_duration'] and
                avg_speed >= thresholds['min_avg_speed'] and
                consistency <= thresholds['max_consistency']):
                return quality
        
        return 'marginal'
    
    def _get_gear_recommendation(self, avg_speed: float, max_speed: float, quality: str) -> str:
        """
        Generate gear recommendation based on wind conditions
        
        Args:
            avg_speed (float): Average wind speed
            max_speed (float): Maximum wind speed
            quality (str): Session quality rating
            
        Returns:
            str: Gear recommendation
        """
        if avg_speed >= 25:
            return "Small wing (3-4m), Compact board"
        elif avg_speed >= 20:
            return "Small-Medium wing (4-5m), Standard board"
        elif avg_speed >= 18:
            return "Medium wing (5-6m), Standard board"
        elif avg_speed >= 15:
            return "Medium-Large wing (6-7m), Large board"
        else:
            return "Large wing (7m+), Large board"
    
    def _determine_session_type(self, start_time: datetime, end_time: datetime) -> str:
        """
        Determine the type of session based on timing
        
        Args:
            start_time (datetime): Session start time
            end_time (datetime): Session end time
            
        Returns:
            str: Session type
        """
        start_hour = start_time.hour
        end_hour = end_time.hour
        
        if (start_hour >= self.session_config['morning_start_hour'] and 
            end_hour < self.session_config['morning_end_hour']):
            return "morning_katabatic"
        elif start_hour < 10:
            return "early_morning"
        elif start_hour < 14:
            return "midday"
        elif start_hour < 18:
            return "afternoon"
        else:
            return "evening"
    
    def analyze_sessions_for_date_range(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Analyze sessions for a date range
        
        Args:
            start_date (str): Start date (YYYY-MM-DD)
            end_date (str): End date (YYYY-MM-DD)
            
        Returns:
            List[Dict]: All detected sessions in the date range
        """
        all_sessions = []
        
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        while current_date <= end_dt:
            date_str = current_date.strftime('%Y-%m-%d')
            sessions = self.detect_sessions(date_str)
            all_sessions.extend(sessions)
            current_date += timedelta(days=1)
        
        logger.info(f"Analyzed {len(all_sessions)} total sessions from {start_date} to {end_date}")
        return all_sessions
    
    def get_session_summary(self, sessions: List[Dict]) -> Dict:
        """
        Generate summary statistics for a list of sessions
        
        Args:
            sessions (List[Dict]): List of session dictionaries
            
        Returns:
            Dict: Summary statistics
        """
        if not sessions:
            return {
                'total_sessions': 0,
                'total_session_time': 0,
                'avg_session_duration': 0,
                'avg_session_speed': 0,
                'best_session': None,
                'quality_breakdown': {},
                'gear_recommendations': {}
            }
        
        # Basic statistics
        total_sessions = len(sessions)
        total_time = sum(s['duration_minutes'] for s in sessions)
        avg_duration = total_time / total_sessions if total_sessions > 0 else 0
        avg_speed = sum(s['avg_speed'] for s in sessions) / total_sessions if total_sessions > 0 else 0
        
        # Find best session (by duration * avg_speed score)
        best_session = max(sessions, key=lambda s: s['duration_minutes'] * s['avg_speed'])
        
        # Quality breakdown
        quality_counts = {}
        for session in sessions:
            quality = session['quality_rating']
            quality_counts[quality] = quality_counts.get(quality, 0) + 1
        
        # Gear recommendation frequency
        gear_counts = {}
        for session in sessions:
            gear = session['gear_recommendation']
            gear_counts[gear] = gear_counts.get(gear, 0) + 1
        
        return {
            'total_sessions': total_sessions,
            'total_session_time': total_time,
            'avg_session_duration': round(avg_duration, 1),
            'avg_session_speed': round(avg_speed, 1),
            'best_session': best_session,
            'quality_breakdown': quality_counts,
            'gear_recommendations': gear_counts
        }
