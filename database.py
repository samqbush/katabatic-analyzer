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
            
            # Create katabatic predictions table for tracking forecasts
            conn.execute('''
                CREATE TABLE IF NOT EXISTS katabatic_predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prediction_timestamp TEXT NOT NULL,
                    target_date TEXT NOT NULL,
                    confidence_level TEXT NOT NULL,
                    katabatic_score INTEGER NOT NULL,
                    prediction_text TEXT NOT NULL,
                    expected_peak_start TEXT,
                    expected_peak_end TEXT,
                    expected_direction_min INTEGER,
                    expected_direction_max INTEGER,
                    expected_strength TEXT,
                    weather_conditions TEXT,
                    version INTEGER DEFAULT 1,
                    update_reason TEXT,
                    previous_prediction_id INTEGER,
                    is_latest_version INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (previous_prediction_id) REFERENCES katabatic_predictions (id)
                )
            ''')
            
            # Create prediction verifications table for accuracy tracking
            conn.execute('''
                CREATE TABLE IF NOT EXISTS prediction_verifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prediction_id INTEGER NOT NULL,
                    verification_timestamp TEXT NOT NULL,
                    actual_peak_detected INTEGER DEFAULT 0,
                    actual_peak_start TEXT,
                    actual_peak_end TEXT,
                    actual_max_wind_speed REAL,
                    actual_avg_direction REAL,
                    actual_direction_within_range INTEGER DEFAULT 0,
                    accuracy_score REAL,
                    verification_notes TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (prediction_id) REFERENCES katabatic_predictions (id)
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
            
            # Check for prediction versioning columns and add them if missing
            cursor.execute("PRAGMA table_info(katabatic_predictions)")
            prediction_columns = [row[1] for row in cursor.fetchall()]
            
            prediction_missing = []
            expected_prediction_columns = [
                ('version', 'INTEGER DEFAULT 1'),
                ('update_reason', 'TEXT'),
                ('previous_prediction_id', 'INTEGER'),
                ('is_latest_version', 'INTEGER DEFAULT 1')
            ]
            
            for col_name, col_def in expected_prediction_columns:
                if col_name not in prediction_columns:
                    prediction_missing.append((col_name, col_def))
            
            for col_name, col_def in prediction_missing:
                logger.info(f"Migrating database: adding {col_name} column to katabatic_predictions")
                cursor.execute(f'ALTER TABLE katabatic_predictions ADD COLUMN {col_name} {col_def}')
                
            # Update existing predictions to be version 1 and latest
            if prediction_missing:
                cursor.execute('''
                    UPDATE katabatic_predictions 
                    SET version = 1, is_latest_version = 1 
                    WHERE version IS NULL OR is_latest_version IS NULL
                ''')
            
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
            
            # Create overnight temperature evolution table for tracking hourly changes from 11pm to 6am
            conn.execute('''
                CREATE TABLE IF NOT EXISTS overnight_temperature_evolution (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    hour INTEGER NOT NULL,
                    morrison_temp REAL NOT NULL,
                    evergreen_temp REAL NOT NULL,
                    temp_differential REAL NOT NULL,
                    cooling_rate_per_hour REAL,
                    cumulative_cooling REAL,
                    is_peak_differential BOOLEAN DEFAULT FALSE,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Check for overnight evolution columns in predictions and add them if missing
            cursor.execute("PRAGMA table_info(katabatic_predictions)")
            prediction_columns = [row[1] for row in cursor.fetchall()]
            
            overnight_missing = []
            expected_overnight_columns = [
                ('predicted_peak_time', 'TEXT'),
                ('predicted_max_differential', 'REAL'),
                ('overnight_confidence', 'REAL')
            ]
            
            for col_name, col_def in expected_overnight_columns:
                if col_name not in prediction_columns:
                    overnight_missing.append((col_name, col_def))
            
            for col_name, col_def in overnight_missing:
                logger.info(f"Migrating database: adding {col_name} column to katabatic_predictions for overnight tracking")
                cursor.execute(f'ALTER TABLE katabatic_predictions ADD COLUMN {col_name} {col_def}')
            
            # Create indexes for prediction tables
            conn.execute('CREATE INDEX IF NOT EXISTS idx_predictions_target_date ON katabatic_predictions(target_date)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_predictions_confidence ON katabatic_predictions(confidence_level)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_predictions_timestamp ON katabatic_predictions(prediction_timestamp)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_predictions_version ON katabatic_predictions(version)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_predictions_latest ON katabatic_predictions(is_latest_version)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_predictions_target_latest ON katabatic_predictions(target_date, is_latest_version)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_verifications_prediction_id ON prediction_verifications(prediction_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_verifications_timestamp ON prediction_verifications(verification_timestamp)')
            
            # Create indexes for overnight temperature evolution table
            conn.execute('CREATE INDEX IF NOT EXISTS idx_overnight_date ON overnight_temperature_evolution(date)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_overnight_hour ON overnight_temperature_evolution(hour)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_overnight_peak ON overnight_temperature_evolution(is_peak_differential)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_overnight_date_hour ON overnight_temperature_evolution(date, hour)')
            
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
    
    def insert_katabatic_prediction(self, prediction_data: Dict) -> int:
        """
        Insert a katabatic prediction into the database
        
        Args:
            prediction_data (Dict): Prediction data dictionary
            
        Returns:
            int: ID of inserted prediction
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO katabatic_predictions 
                (prediction_timestamp, target_date, confidence_level, katabatic_score, 
                 prediction_text, expected_peak_start, expected_peak_end, 
                 expected_direction_min, expected_direction_max, expected_strength, 
                 weather_conditions, version, update_reason, previous_prediction_id, 
                 is_latest_version, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                prediction_data['prediction_timestamp'],
                prediction_data['target_date'],
                prediction_data['confidence_level'],
                prediction_data['katabatic_score'],
                prediction_data['prediction_text'],
                prediction_data.get('expected_peak_start'),
                prediction_data.get('expected_peak_end'),
                prediction_data.get('expected_direction_min'),
                prediction_data.get('expected_direction_max'),
                prediction_data.get('expected_strength'),
                prediction_data.get('weather_conditions'),
                prediction_data.get('version', 1),
                prediction_data.get('update_reason'),
                prediction_data.get('previous_prediction_id'),
                prediction_data.get('is_latest_version', 1),
                datetime.now().isoformat()
            ))
            prediction_id = cursor.lastrowid
            conn.commit()
            
        logger.info(f"Inserted katabatic prediction with ID {prediction_id}")
        return prediction_id
    
    def insert_overnight_temperature_evolution(self, evolution_data: List[Dict]) -> int:
        """
        Insert overnight temperature evolution records into database
        
        Args:
            evolution_data (List[Dict]): List of hourly temperature evolution records
            
        Returns:
            int: Number of records inserted
        """
        if not evolution_data:
            return 0
            
        with self._get_connection() as conn:
            cursor = conn.cursor()
            inserted_count = 0
            
            for record in evolution_data:
                # Check if record already exists
                cursor.execute('''
                    SELECT COUNT(*) FROM overnight_temperature_evolution 
                    WHERE date = ? AND hour = ?
                ''', (record['date'], record['hour']))
                exists = cursor.fetchone()[0] > 0
                
                if not exists:
                    cursor.execute('''
                        INSERT INTO overnight_temperature_evolution 
                        (date, hour, morrison_temp, evergreen_temp, temp_differential, 
                         cooling_rate_per_hour, cumulative_cooling, is_peak_differential, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        record['date'],
                        record['hour'],
                        record['morrison_temp'],
                        record['evergreen_temp'],
                        record['temp_differential'],
                        record.get('cooling_rate_per_hour'),
                        record.get('cumulative_cooling'),
                        record.get('is_peak_differential', False),
                        datetime.now().isoformat()
                    ))
                    inserted_count += 1
            
            conn.commit()
            logger.info(f"Inserted {inserted_count} overnight temperature evolution records")
            return inserted_count
    
    def get_overnight_temperature_evolution(self, date: str) -> pd.DataFrame:
        """
        Get overnight temperature evolution for a specific date
        
        Args:
            date (str): Date in YYYY-MM-DD format
            
        Returns:
            pd.DataFrame: Overnight temperature evolution data
        """
        with self._get_connection() as conn:
            query = '''
                SELECT * FROM overnight_temperature_evolution 
                WHERE date = ? 
                ORDER BY hour
            '''
            return pd.read_sql_query(query, conn, params=(date,))
    
    def get_predictions_needing_verification(self, days_old: int = 1) -> pd.DataFrame:
        """
        Get predictions that need verification (predictions for past dates without verification)
        
        Args:
            days_old (int): How many days old predictions should be considered for verification
            
        Returns:
            pd.DataFrame: Predictions needing verification
        """
        cutoff_date = (datetime.now() - timedelta(days=days_old)).strftime('%Y-%m-%d')
        
        query = '''
            SELECT p.* FROM katabatic_predictions p
            LEFT JOIN prediction_verifications v ON p.id = v.prediction_id
            WHERE p.target_date <= ? AND v.id IS NULL
            ORDER BY p.target_date DESC
        '''
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=[cutoff_date])
            
        logger.info(f"Found {len(df)} predictions needing verification")
        return df
    
    def get_prediction_versions(self, target_date: str) -> pd.DataFrame:
        """
        Get all prediction versions for a specific target date
        
        Args:
            target_date (str): Target date in YYYY-MM-DD format
            
        Returns:
            pd.DataFrame: All prediction versions for the target date
        """
        query = '''
            SELECT 
                p.id,
                p.prediction_timestamp,
                p.target_date,
                p.confidence_level,
                p.katabatic_score,
                p.prediction_text,
                p.version,
                p.update_reason,
                p.is_latest_version,
                p.weather_conditions,
                v.accuracy_score,
                CASE WHEN v.id IS NOT NULL THEN 'Verified' ELSE 'Pending' END as verification_status
            FROM katabatic_predictions p
            LEFT JOIN prediction_verifications v ON p.id = v.prediction_id
            WHERE p.target_date = ?
            ORDER BY p.version ASC
        '''
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=[target_date])
            
        return df
    
    def mark_prediction_as_outdated(self, prediction_id: int):
        """
        Mark a prediction as no longer the latest version
        
        Args:
            prediction_id (int): ID of prediction to mark as outdated
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE katabatic_predictions 
                SET is_latest_version = 0
                WHERE id = ?
            ''', (prediction_id,))
            conn.commit()
            
        logger.info(f"Marked prediction {prediction_id} as outdated")
    
    def get_latest_prediction_for_date(self, target_date: str) -> Optional[pd.Series]:
        """
        Get the latest prediction version for a specific target date
        
        Args:
            target_date (str): Target date in YYYY-MM-DD format
            
        Returns:
            Optional[pd.Series]: Latest prediction or None if not found
        """
        query = '''
            SELECT 
                p.id,
                p.prediction_timestamp,
                p.target_date,
                p.confidence_level,
                p.katabatic_score,
                p.prediction_text,
                p.version,
                p.update_reason,
                p.weather_conditions
            FROM katabatic_predictions p
            WHERE p.target_date = ? AND p.is_latest_version = 1
            ORDER BY p.version DESC
            LIMIT 1
        '''
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=[target_date])
            
        if df.empty:
            return None
        return df.iloc[0]
    
    def insert_prediction_verification(self, verification_data: Dict) -> int:
        """
        Insert a prediction verification result
        
        Args:
            verification_data (Dict): Verification data dictionary
            
        Returns:
            int: ID of inserted verification
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO prediction_verifications
                (prediction_id, verification_timestamp, actual_peak_detected,
                 actual_peak_start, actual_peak_end, actual_max_wind_speed,
                 actual_avg_direction, actual_direction_within_range,
                 accuracy_score, verification_notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                verification_data['prediction_id'],
                verification_data['verification_timestamp'],
                1 if verification_data.get('actual_peak_detected', False) else 0,
                verification_data.get('actual_peak_start'),
                verification_data.get('actual_peak_end'),
                verification_data.get('actual_max_wind_speed'),
                verification_data.get('actual_avg_direction'),
                1 if verification_data.get('actual_direction_within_range', False) else 0,
                verification_data.get('accuracy_score'),
                verification_data.get('verification_notes'),
                datetime.now().isoformat()
            ))
            verification_id = cursor.lastrowid
            conn.commit()
            
        logger.info(f"Inserted prediction verification with ID {verification_id}")
        return verification_id
    
    def get_prediction_accuracy_stats(self, days: int = 30) -> Dict:
        """
        Get prediction accuracy statistics for the last N days
        
        Args:
            days (int): Number of days to analyze
            
        Returns:
            Dict: Accuracy statistics
        """
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        
        query = '''
            SELECT 
                p.confidence_level,
                COUNT(*) as total_predictions,
                AVG(v.accuracy_score) as avg_accuracy,
                SUM(CASE WHEN v.actual_peak_detected = 1 THEN 1 ELSE 0 END) as correct_predictions,
                SUM(CASE WHEN v.actual_direction_within_range = 1 THEN 1 ELSE 0 END) as correct_directions
            FROM katabatic_predictions p
            JOIN prediction_verifications v ON p.id = v.prediction_id
            WHERE p.target_date >= ?
            GROUP BY p.confidence_level
        '''
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, [cutoff_date])
            results = cursor.fetchall()
            
            # Overall stats
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_predictions,
                    AVG(v.accuracy_score) as overall_accuracy,
                    SUM(CASE WHEN v.actual_peak_detected = 1 THEN 1 ELSE 0 END) as total_correct
                FROM katabatic_predictions p
                JOIN prediction_verifications v ON p.id = v.prediction_id
                WHERE p.target_date >= ?
            ''', [cutoff_date])
            overall = cursor.fetchone()
        
        stats = {
            'overall_accuracy': round(overall[1] or 0, 3),
            'total_predictions': overall[0],
            'total_correct': overall[2],
            'by_confidence': {}
        }
        
        for row in results:
            confidence, total, avg_acc, correct, correct_dir = row
            stats['by_confidence'][confidence] = {
                'total_predictions': total,
                'accuracy_score': round(avg_acc or 0, 3),
                'peak_detection_rate': round((correct / total) if total > 0 else 0, 3),
                'direction_accuracy_rate': round((correct_dir / total) if total > 0 else 0, 3)
            }
        
        return stats
    
    def get_recent_predictions_with_verification(self, limit: int = 10) -> pd.DataFrame:
        """
        Get recent predictions with their verification status
        
        Args:
            limit (int): Maximum number of predictions to return
            
        Returns:
            pd.DataFrame: Recent predictions with verification data
        """
        query = '''
            SELECT 
                p.id,
                p.prediction_timestamp,
                p.target_date,
                p.confidence_level,
                p.katabatic_score,
                p.prediction_text,
                p.expected_peak_start,
                p.expected_peak_end,
                p.version,
                p.update_reason,
                v.actual_peak_detected,
                v.accuracy_score,
                v.verification_notes,
                CASE WHEN v.id IS NOT NULL THEN 'Verified' ELSE 'Pending' END as verification_status
            FROM katabatic_predictions p
            LEFT JOIN prediction_verifications v ON p.id = v.prediction_id
            WHERE p.is_latest_version = 1
            ORDER BY p.prediction_timestamp DESC
            LIMIT ?
        '''
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=[limit])
            
        return df
    
    def close(self):
        """Close database connection"""
        # SQLite connections are closed automatically when using context manager
        pass