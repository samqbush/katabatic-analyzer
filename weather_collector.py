"""
Weather Data Collector for Katabatic Wind Analysis

This module collects historical weather data from Visual Crossing API
for Morrison, CO and Evergreen, CO to analyze patterns that may cause
katabatic wind events.
"""

import requests
import json
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import time
from config import DATABASE_PATH

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WeatherDataCollector:
    """Collects historical weather data from Visual Crossing API"""
    
    def __init__(self, api_key: str):
        """
        Initialize the weather data collector
        
        Args:
            api_key: Visual Crossing API key
        """
        self.api_key = api_key
        self.base_url = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
        
        # Location coordinates for analysis
        self.locations = {
            'morrison': {
                'name': 'Morrison, CO',
                'lat': 39.6544,
                'lon': -105.1989,
                'elevation': 5675  # feet
            },
            'evergreen': {
                'name': 'Evergreen, CO', 
                'lat': 39.6381,
                'lon': -105.3281,
                'elevation': 7220  # feet
            }
        }
        
        self._init_database()
    
    def _init_database(self) -> None:
        """Initialize the weather data database table"""
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS weather_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location_key TEXT NOT NULL,
                    location_name TEXT NOT NULL,
                    datetime TEXT NOT NULL,
                    epoch INTEGER NOT NULL,
                    temp_c REAL,
                    temp_f REAL,
                    humidity REAL,
                    pressure_mb REAL,
                    windspeed_kph REAL,
                    windspeed_mph REAL,
                    winddir REAL,
                    windgust_kph REAL,
                    windgust_mph REAL,
                    visibility_km REAL,
                    cloudcover REAL,
                    solarradiation REAL,
                    uvindex REAL,
                    conditions TEXT,
                    description TEXT,
                    precip_mm REAL,
                    snow_cm REAL,
                    feelslike_c REAL,
                    dewpoint_c REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(location_key, datetime)
                )
            ''')
            
            # Create index for efficient queries
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_weather_location_datetime 
                ON weather_data(location_key, datetime)
            ''')
            
            conn.commit()
            logger.info("Weather data database table initialized")
            
        except Exception as e:
            logger.error(f"Error initializing weather database: {e}")
            raise
        finally:
            conn.close()
    
    def get_historical_data(self, location_key: str, start_date: str, end_date: str, 
                          include_hourly: bool = True) -> Optional[Dict]:
        """
        Fetch historical weather data from Visual Crossing API
        
        Args:
            location_key: Key for location ('morrison' or 'evergreen')
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format  
            include_hourly: Whether to include hourly data
            
        Returns:
            Weather data dict or None if error
        """
        if location_key not in self.locations:
            logger.error(f"Unknown location key: {location_key}")
            return None
        
        location = self.locations[location_key]
        
        # Build API URL
        location_str = f"{location['lat']},{location['lon']}"
        url = f"{self.base_url}/{location_str}/{start_date}/{end_date}"
        
        params = {
            'unitGroup': 'metric',
            'key': self.api_key,
            'include': 'hours' if include_hourly else 'days',
            'elements': ','.join([
                'datetime', 'temp', 'humidity', 'pressure', 'windspeed', 
                'winddir', 'windgust', 'visibility', 'cloudcover', 
                'solarradiation', 'uvindex', 'conditions', 'description',
                'precip', 'snow', 'feelslike', 'dew'
            ])
        }
        
        try:
            logger.info(f"Fetching weather data for {location['name']} from {start_date} to {end_date}")
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            logger.info(f"Successfully fetched weather data: {data.get('queryCost', 0)} API calls used")
            return data
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching weather data: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing weather data JSON: {e}")
            return None
    
    def store_weather_data(self, location_key: str, weather_data: Dict) -> int:
        """
        Store weather data in the database
        
        Args:
            location_key: Key for location
            weather_data: Weather data from API
            
        Returns:
            Number of records stored
        """
        if location_key not in self.locations:
            logger.error(f"Unknown location key: {location_key}")
            return 0
        
        location = self.locations[location_key]
        records_stored = 0
        
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.cursor()
            
            # Process daily data with hourly breakdown
            for day in weather_data.get('days', []):
                day_datetime = day.get('datetime')
                
                # Store daily summary if no hourly data
                if 'hours' not in day or not day['hours']:
                    self._insert_weather_record(cursor, location_key, location['name'], 
                                              day_datetime, day)
                    records_stored += 1
                else:
                    # Store hourly data
                    for hour in day.get('hours', []):
                        hour_datetime = f"{day_datetime}T{hour.get('datetime')}"
                        self._insert_weather_record(cursor, location_key, location['name'],
                                                  hour_datetime, hour)
                        records_stored += 1
            
            conn.commit()
            logger.info(f"Stored {records_stored} weather records for {location['name']}")
            
        except Exception as e:
            logger.error(f"Error storing weather data: {e}")
            conn.rollback()
        finally:
            conn.close()
            
        return records_stored
    
    def _insert_weather_record(self, cursor, location_key: str, location_name: str, 
                             datetime_str: str, data: Dict) -> None:
        """Insert a single weather record into database"""
        try:
            # Parse datetime to epoch
            dt = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
            epoch = int(dt.timestamp())
            
            cursor.execute('''
                INSERT OR REPLACE INTO weather_data (
                    location_key, location_name, datetime, epoch,
                    temp_c, temp_f, humidity, pressure_mb,
                    windspeed_kph, windspeed_mph, winddir, windgust_kph, windgust_mph,
                    visibility_km, cloudcover, solarradiation, uvindex,
                    conditions, description, precip_mm, snow_cm,
                    feelslike_c, dewpoint_c
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                location_key, location_name, datetime_str, epoch,
                data.get('temp'), data.get('tempmax'), data.get('humidity'), data.get('pressure'),
                data.get('windspeed'), data.get('windspeed'), data.get('winddir'), 
                data.get('windgust'), data.get('windgust'), data.get('visibility'),
                data.get('cloudcover'), data.get('solarradiation'), data.get('uvindex'),
                data.get('conditions'), data.get('description'), data.get('precip'),
                data.get('snow'), data.get('feelslike'), data.get('dew')
            ))
            
        except Exception as e:
            logger.error(f"Error inserting weather record: {e}")
            raise
    
    def collect_date_range(self, start_date: str, end_date: str, 
                          locations: Optional[List[str]] = None, 
                          delay_between_calls: float = 1.0) -> Dict[str, int]:
        """
        Collect weather data for a date range across multiple locations
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            locations: List of location keys (default: all locations)
            delay_between_calls: Delay between API calls in seconds
            
        Returns:
            Dict with location keys and record counts stored
        """
        if locations is None:
            locations = list(self.locations.keys())
        
        results = {}
        
        for location_key in locations:
            try:
                # Add delay to respect API rate limits
                if len(results) > 0:
                    time.sleep(delay_between_calls)
                
                # Fetch data
                weather_data = self.get_historical_data(location_key, start_date, end_date)
                
                if weather_data:
                    # Store data
                    count = self.store_weather_data(location_key, weather_data)
                    results[location_key] = count
                    logger.info(f"Collected {count} records for {location_key}")
                else:
                    results[location_key] = 0
                    logger.warning(f"No data collected for {location_key}")
                    
            except Exception as e:
                logger.error(f"Error collecting data for {location_key}: {e}")
                results[location_key] = 0
        
        total_records = sum(results.values())
        logger.info(f"Collection complete. Total records: {total_records}")
        return results
    
    def get_weather_summary(self, location_key: str, start_date: str, end_date: str) -> Dict:
        """
        Get weather data summary from database
        
        Args:
            location_key: Location key
            start_date: Start date
            end_date: End date
            
        Returns:
            Summary statistics
        """
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    COUNT(*) as record_count,
                    AVG(temp_c) as avg_temp,
                    MIN(temp_c) as min_temp,
                    MAX(temp_c) as max_temp,
                    AVG(windspeed_kph) as avg_windspeed,
                    MAX(windspeed_kph) as max_windspeed,
                    AVG(winddir) as avg_winddir,
                    AVG(pressure_mb) as avg_pressure,
                    AVG(humidity) as avg_humidity
                FROM weather_data 
                WHERE location_key = ? 
                AND datetime BETWEEN ? AND ?
            ''', (location_key, start_date, end_date + 'T23:59:59'))
            
            result = cursor.fetchone()
            
            if result and result[0] > 0:
                return {
                    'location': self.locations[location_key]['name'],
                    'record_count': result[0],
                    'avg_temp_c': round(result[1], 1) if result[1] else None,
                    'min_temp_c': result[2],
                    'max_temp_c': result[3],
                    'avg_windspeed_kph': round(result[4], 1) if result[4] else None,
                    'max_windspeed_kph': result[5],
                    'avg_winddir': round(result[6], 1) if result[6] else None,
                    'avg_pressure_mb': round(result[7], 1) if result[7] else None,
                    'avg_humidity': round(result[8], 1) if result[8] else None,
                }
            else:
                return {'location': self.locations[location_key]['name'], 'record_count': 0}
                
        except Exception as e:
            logger.error(f"Error getting weather summary: {e}")
            return {}
        finally:
            conn.close()


def main():
    """Example usage of WeatherDataCollector"""
    import os
    
    # Get API key from environment variable
    api_key = os.getenv('VISUAL_CROSSING_API_KEY')
    if not api_key:
        print("Please set VISUAL_CROSSING_API_KEY environment variable")
        print("Sign up at: https://www.visualcrossing.com/sign-up")
        return
    
    collector = WeatherDataCollector(api_key)
    
    # Collect last 30 days of data as a test
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    print(f"Collecting weather data from {start_date} to {end_date}")
    
    # Collect data
    results = collector.collect_date_range(start_date, end_date)
    
    # Show summaries
    for location_key in results.keys():
        summary = collector.get_weather_summary(location_key, start_date, end_date)
        print(f"\n{summary.get('location', location_key)} Summary:")
        print(f"  Records: {summary.get('record_count', 0)}")
        print(f"  Avg Temp: {summary.get('avg_temp_c')}°C")
        print(f"  Avg Wind Speed: {summary.get('avg_windspeed_kph')} km/h")
        print(f"  Avg Wind Direction: {summary.get('avg_winddir')}°")


if __name__ == "__main__":
    main()
