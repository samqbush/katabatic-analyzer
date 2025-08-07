"""
Database operations for wind data storage and retrieval
Uses SQLite for local data storage
"""
import sqlite3
import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import pandas as pd

from config import DATABASE_CONFIG, ANALYSIS_CONFIG
from timezone_utils import get_morrison_now, get_date_string

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WindDatabase:
    """Handles all database operations for wind data"""
    
    def __init__(self, db_path: str = None):
        """
        Initialize database connection
        
        Args:
            db_path (str): Path to SQLite database file
        """
        self.db_path = db_path or DATABASE_CONFIG['path']
        self.timeout = DATABASE_CONFIG['timeout']
        
        # Ensure data directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        # Initialize database
        self._init_database()
    
    def _init_database(self):
        """Create database tables if they don't exist"""
        with self._get_connection() as conn:
            # Create table with current schema
            conn.execute('''
                CREATE TABLE IF NOT EXISTS wind_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    datetime_utc TEXT NOT NULL,
                    datetime_local TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    wind_speed REAL,
                    wind_gust REAL,
                    wind_direction INTEGER,
                    temperature REAL,
                    humidity REAL,
                    pressure REAL,
                    is_morning_hours INTEGER DEFAULT 0,
                    is_strong_wind_event INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(datetime_local) ON CONFLICT REPLACE
                )
            ''')
            
            # Create wind sessions table for sustained wind period analysis
            conn.execute('''
                CREATE TABLE IF NOT EXISTS wind_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    duration_minutes INTEGER NOT NULL,
                    avg_speed REAL NOT NULL,
                    max_speed REAL NOT NULL,
                    min_speed REAL NOT NULL,
                    consistency_score REAL NOT NULL,
                    quality_rating TEXT NOT NULL,
                    session_type TEXT NOT NULL,
                    gear_recommendation TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(date, start_time, end_time) ON CONFLICT REPLACE
                )
            ''')
            
            # Check if time column exists and add it if missing (migration)
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(wind_data)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'time' not in columns:
                logger.info("Migrating database: adding time column")
                cursor.execute('ALTER TABLE wind_data ADD COLUMN time TEXT NOT NULL DEFAULT "00:00:00"')
                
                # Update existing records to populate time column
                cursor.execute('''
                    UPDATE wind_data 
                    SET time = substr(datetime_local, 12, 8) 
                    WHERE time = "00:00:00"
                ''')
                
            # Check for other missing columns and add them
            missing_columns = []
            expected_columns = ['temperature', 'humidity', 'pressure', 'is_strong_wind_event']
            
            for col in expected_columns:
                if col not in columns:
                    missing_columns.append(col)
            
            for col in missing_columns:
                logger.info(f"Migrating database: adding {col} column")
                if col == 'is_strong_wind_event':
                    cursor.execute(f'ALTER TABLE wind_data ADD COLUMN {col} INTEGER DEFAULT 0')
                else:
                    cursor.execute(f'ALTER TABLE wind_data ADD COLUMN {col} REAL')
            
            # Migrate old katabatic_event column to new strong_wind_event column
            if 'is_strong_wind_event' in columns and 'is_strong_wind_event' not in columns:
                logger.info("Migrating database: renaming is_strong_wind_event to is_strong_wind_event")
                cursor.execute('ALTER TABLE wind_data ADD COLUMN is_strong_wind_event INTEGER DEFAULT 0')
                cursor.execute('UPDATE wind_data SET is_strong_wind_event = is_strong_wind_event')
                # Note: SQLite doesn't support DROP COLUMN, so we leave the old column
            
            # Create indexes for better performance
            conn.execute('CREATE INDEX IF NOT EXISTS idx_date ON wind_data(date)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_datetime_local ON wind_data(datetime_local)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_morning_hours ON wind_data(is_morning_hours)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_strong_wind_events ON wind_data(is_strong_wind_event)')
            
            # Create indexes for wind_sessions table
            conn.execute('CREATE INDEX IF NOT EXISTS idx_sessions_date ON wind_sessions(date)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_sessions_quality ON wind_sessions(quality_rating)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_sessions_duration ON wind_sessions(duration_minutes)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_sessions_speed ON wind_sessions(avg_speed)')
            
            conn.commit()
            logger.info(f"Database initialized at {self.db_path}")
    
    def _get_connection(self):
        """Get database connection with timeout"""
        return sqlite3.connect(self.db_path, timeout=self.timeout)
    
    def insert_wind_data(self, wind_records: List[Dict]) -> int:
        """
        Insert wind data records into database
        
        Args:
            wind_records (List[Dict]): List of wind data dictionaries
            
        Returns:
            int: Number of records inserted
        """
        if not wind_records:
            return 0
            
        with self._get_connection() as conn:
            cursor = conn.cursor()
            inserted_count = 0
            updated_count = 0
            
            for record in wind_records:
                # Extract time from datetime_local
                if 'datetime_local' in record:
                    try:
                        dt = datetime.fromisoformat(record['datetime_local'].replace('Z', ''))
                        time_str = dt.strftime('%H:%M:%S')
                    except:
                        time_str = "00:00:00"
                else:
                    time_str = "00:00:00"
                
                # Calculate derived fields
                is_morning = record.get('is_morning_hours', False)
                wind_speed = record.get('wind_speed', 0)
                is_strong_wind = (is_morning and 
                               wind_speed and 
                               wind_speed > ANALYSIS_CONFIG['wind_threshold_mph'])
                
                # Check if record already exists
                cursor.execute('''
                    SELECT COUNT(*) FROM wind_data WHERE datetime_local = ?
                ''', (record['datetime_local'],))
                exists = cursor.fetchone()[0] > 0
                
                cursor.execute('''
                    INSERT OR REPLACE INTO wind_data 
                    (datetime_utc, datetime_local, date, time, wind_speed, wind_gust, wind_direction,
                     temperature, humidity, pressure, is_morning_hours, is_strong_wind_event, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    record['datetime_utc'],
                    record['datetime_local'], 
                    record['date'],
                    time_str,
                    record.get('wind_speed'),
                    record.get('wind_gust'),
                    record.get('wind_direction'),
                    record.get('temperature'),
                    record.get('humidity'),
                    record.get('pressure'),
                    1 if is_morning else 0,
                    1 if is_strong_wind else 0,
                    datetime.now().isoformat()
                ))
                
                if exists:
                    updated_count += 1
                else:
                    inserted_count += 1
            
            conn.commit()
            total_processed = inserted_count + updated_count
            logger.info(f"Processed {total_processed} wind data records ({inserted_count} new, {updated_count} updated)")
            return total_processed
    
    def get_wind_data(self, start_date: str = None, end_date: str = None, 
                     morning_only: bool = False, katabatic_only: bool = False) -> pd.DataFrame:
        """
        Retrieve wind data from database
        
        Args:
            start_date (str): Start date (YYYY-MM-DD format)
            end_date (str): End date (YYYY-MM-DD format)
            morning_only (bool): Only return morning hours data
            katabatic_only (bool): Only return strong wind events
            
        Returns:
            pd.DataFrame: Wind data
        """
        query = "SELECT * FROM wind_data WHERE 1=1"
        params = []
        
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
            
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
            
        if morning_only:
            query += " AND is_morning_hours = 1"
            
        if katabatic_only:
            query += " AND is_strong_wind_event = 1"
            
        query += " ORDER BY datetime_local"
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=params)
            
        logger.info(f"Retrieved {len(df)} wind data records")
        return df
    
    def get_measurements_for_date(self, date: str) -> pd.DataFrame:
        """
        Get all measurements for a specific date
        
        Args:
            date (str): Date in YYYY-MM-DD format
            
        Returns:
            pd.DataFrame: Wind measurements for the specified date
        """
        return self.get_wind_data(start_date=date, end_date=date)
    
    def get_missing_dates(self, start_date: str, end_date: str) -> List[str]:
        """
        Find dates with no data between start and end dates
        
        Args:
            start_date (str): Start date (YYYY-MM-DD)
            end_date (str): End date (YYYY-MM-DD)
            
        Returns:
            List[str]: List of missing dates
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT DISTINCT date FROM wind_data 
                WHERE date BETWEEN ? AND ?
                ORDER BY date
            ''', (start_date, end_date))
            
            existing_dates = {row[0] for row in cursor.fetchall()}
        
        # Generate all dates in range
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        all_dates = []
        current_date = start_dt
        while current_date <= end_dt:
            all_dates.append(current_date.strftime('%Y-%m-%d'))
            current_date += timedelta(days=1)
        
        missing_dates = [date for date in all_dates if date not in existing_dates]
        logger.info(f"Found {len(missing_dates)} missing dates between {start_date} and {end_date}")
        
        return missing_dates
    
    def get_data_summary(self, days: int = 7) -> Dict:
        """
        Get summary statistics for recent data
        
        Args:
            days (int): Number of recent days to analyze
            
        Returns:
            Dict: Summary statistics
        """
        end_date = get_date_string(get_morrison_now())
        start_date = get_date_string(get_morrison_now() - timedelta(days=days))
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Total records
            cursor.execute('''
                SELECT COUNT(*) FROM wind_data 
                WHERE date BETWEEN ? AND ?
            ''', (start_date, end_date))
            total_records = cursor.fetchone()[0]
            
            # Strong wind events  
            cursor.execute('''
                SELECT COUNT(*) FROM wind_data 
                WHERE date BETWEEN ? AND ? AND is_strong_wind_event = 1
            ''', (start_date, end_date))
            strong_wind_events = cursor.fetchone()[0]
            
            # Strongest wind speed
            cursor.execute('''
                SELECT MAX(wind_speed) FROM wind_data 
                WHERE date BETWEEN ? AND ? AND is_morning_hours = 1
            ''', (start_date, end_date))
            max_morning_wind = cursor.fetchone()[0] or 0
            
            # Available dates
            cursor.execute('''
                SELECT DISTINCT date FROM wind_data 
                WHERE date BETWEEN ? AND ?
                ORDER BY date
            ''', (start_date, end_date))
            available_dates = [row[0] for row in cursor.fetchall()]
        
        missing_dates = self.get_missing_dates(start_date, end_date)
        
        return {
            'total_records': total_records,
            'strong_wind_events': strong_wind_events,
            'max_morning_wind_speed': max_morning_wind,
            'available_dates': available_dates,
            'missing_dates': missing_dates,
            'data_coverage': len(available_dates) / days * 100
        }
    
    def get_strong_wind_events(self, limit: int = 10) -> pd.DataFrame:
        """
        Get recent strong wind events (>15mph during morning hours)
        
        Args:
            limit (int): Maximum number of events to return
            
        Returns:
            pd.DataFrame: Strong wind events data
        """
        query = '''
            SELECT datetime_local, date, wind_speed, wind_gust, wind_direction
            FROM wind_data 
            WHERE is_strong_wind_event = 1
            ORDER BY datetime_local DESC
            LIMIT ?
        '''
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=[limit])
        
        logger.info(f"Retrieved {len(df)} recent strong wind events")
        return df
    
    def insert_wind_sessions(self, sessions: List[Dict]) -> int:
        """
        Insert wind session records into database
        
        Args:
            sessions (List[Dict]): List of wind session dictionaries
            
        Returns:
            int: Number of sessions inserted
        """
        if not sessions:
            return 0
            
        with self._get_connection() as conn:
            cursor = conn.cursor()
            inserted_count = 0
            updated_count = 0
            
            for session in sessions:
                # Check if session already exists
                cursor.execute('''
                    SELECT COUNT(*) FROM wind_sessions 
                    WHERE date = ? AND start_time = ? AND end_time = ?
                ''', (session['date'], session['start_time'], session['end_time']))
                exists = cursor.fetchone()[0] > 0
                
                cursor.execute('''
                    INSERT OR REPLACE INTO wind_sessions 
                    (date, start_time, end_time, duration_minutes, avg_speed, max_speed, min_speed,
                     consistency_score, quality_rating, session_type, gear_recommendation, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    session['date'],
                    session['start_time'],
                    session['end_time'],
                    session['duration_minutes'],
                    session['avg_speed'],
                    session['max_speed'],
                    session['min_speed'],
                    session['consistency_score'],
                    session['quality_rating'],
                    session['session_type'],
                    session['gear_recommendation'],
                    datetime.now().isoformat()
                ))
                
                if exists:
                    updated_count += 1
                else:
                    inserted_count += 1
            
            conn.commit()
            total_processed = inserted_count + updated_count
            logger.info(f"Processed {total_processed} wind sessions ({inserted_count} new, {updated_count} updated)")
            return total_processed
    
    def get_wind_sessions(self, start_date: str = None, end_date: str = None, 
                         quality_filter: str = None, limit: int = None) -> pd.DataFrame:
        """
        Retrieve wind sessions from database
        
        Args:
            start_date (str): Start date (YYYY-MM-DD format)
            end_date (str): End date (YYYY-MM-DD format)
            quality_filter (str): Filter by quality rating (epic, excellent, good, marginal)
            limit (int): Maximum number of sessions to return
            
        Returns:
            pd.DataFrame: Wind sessions data
        """
        query = "SELECT * FROM wind_sessions WHERE 1=1"
        params = []
        
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
            
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
            
        if quality_filter:
            query += " AND quality_rating = ?"
            params.append(quality_filter)
            
        query += " ORDER BY date DESC, start_time DESC"
        
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=params)
            
        logger.info(f"Retrieved {len(df)} wind sessions")
        return df
    
    def get_session_summary(self, days: int = 7) -> Dict:
        """
        Get summary statistics for recent sessions
        
        Args:
            days (int): Number of recent days to analyze
            
        Returns:
            Dict: Session summary statistics
        """
        end_date = get_date_string(get_morrison_now())
        start_date = get_date_string(get_morrison_now() - timedelta(days=days))
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Total sessions
            cursor.execute('''
                SELECT COUNT(*) FROM wind_sessions 
                WHERE date BETWEEN ? AND ?
            ''', (start_date, end_date))
            total_sessions = cursor.fetchone()[0]
            
            # Total session time
            cursor.execute('''
                SELECT SUM(duration_minutes) FROM wind_sessions 
                WHERE date BETWEEN ? AND ?
            ''', (start_date, end_date))
            total_time = cursor.fetchone()[0] or 0
            
            # Average session metrics
            cursor.execute('''
                SELECT AVG(duration_minutes), AVG(avg_speed) FROM wind_sessions 
                WHERE date BETWEEN ? AND ?
            ''', (start_date, end_date))
            avg_results = cursor.fetchone()
            avg_duration = avg_results[0] or 0
            avg_speed = avg_results[1] or 0
            
            # Quality breakdown
            cursor.execute('''
                SELECT quality_rating, COUNT(*) FROM wind_sessions 
                WHERE date BETWEEN ? AND ?
                GROUP BY quality_rating
            ''', (start_date, end_date))
            quality_breakdown = dict(cursor.fetchall())
            
            # Best session
            cursor.execute('''
                SELECT * FROM wind_sessions 
                WHERE date BETWEEN ? AND ?
                ORDER BY (duration_minutes * avg_speed) DESC
                LIMIT 1
            ''', (start_date, end_date))
            best_session_row = cursor.fetchone()
            
            best_session = None
            if best_session_row:
                columns = [desc[0] for desc in cursor.description]
                best_session = dict(zip(columns, best_session_row))
        
        return {
            'total_sessions': total_sessions,
            'total_session_time': total_time,
            'avg_session_duration': round(avg_duration, 1) if avg_duration else 0,
            'avg_session_speed': round(avg_speed, 1) if avg_speed else 0,
            'best_session': best_session,
            'quality_breakdown': quality_breakdown
        }
    
    def get_best_sessions(self, limit: int = 10, days: int = 30) -> pd.DataFrame:
        """
        Get best wind sessions based on quality and duration
        
        Args:
            limit (int): Maximum number of sessions to return
            days (int): Number of recent days to consider
            
        Returns:
            pd.DataFrame: Best wind sessions
        """
        end_date = get_date_string(get_morrison_now())
        start_date = get_date_string(get_morrison_now() - timedelta(days=days))
        
        query = '''
            SELECT * FROM wind_sessions 
            WHERE date BETWEEN ? AND ?
            ORDER BY 
                CASE quality_rating 
                    WHEN 'epic' THEN 4
                    WHEN 'excellent' THEN 3
                    WHEN 'good' THEN 2
                    WHEN 'marginal' THEN 1
                    ELSE 0
                END DESC,
                duration_minutes DESC,
                avg_speed DESC
            LIMIT ?
        '''
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=[start_date, end_date, limit])
            
        logger.info(f"Retrieved {len(df)} best wind sessions")
        return df
    
    def close(self):
        """Close database connection"""
        # SQLite connections are closed automatically when using context manager
        pass