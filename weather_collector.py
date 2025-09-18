#!/usr/bin/env python3
"""
Weather Data Collector using Visual Crossing API
Handles overnight forecast collection for enhanced katabatic predictions
"""

import requests
import sqlite3
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from config import WEATHER_API_CONFIG, LOCATION_CONFIG, DATABASE_PATH

# Set up logging
logger = logging.getLogger(__name__)

class WeatherDataCollector:
    """Collects weather data from Visual Crossing API for katabatic analysis"""
    
    def __init__(self):
        """Initialize the weather collector"""
        self.api_key = WEATHER_API_CONFIG['visual_crossing_api_key']
        self.base_url = WEATHER_API_CONFIG['base_url']
        self.timeout = WEATHER_API_CONFIG['timeout']
        self.rate_limit_delay = WEATHER_API_CONFIG['rate_limit_delay']
        self.db_path = DATABASE_PATH
        
        if not self.api_key:
            raise ValueError("Visual Crossing API key not found in environment variables")
        
        self.session = requests.Session()
        logger.info("Weather data collector initialized")
    
    def collect_overnight_forecast(self, date: str, location_keys: List[str] = None) -> List[Dict]:
        """
        Collect overnight forecast from 11pm to 6am next day for katabatic prediction
        
        Args:
            date (str): Date in YYYY-MM-DD format (the evening of this date at 11pm)
            location_keys (List[str]): Location keys to collect for (default: morrison, evergreen)
            
        Returns:
            List[Dict]: Hourly forecast data for overnight period
        """
        if location_keys is None:
            location_keys = ['morrison', 'evergreen']
        
        all_records = []
        
        for location_key in location_keys:
            if location_key not in LOCATION_CONFIG:
                logger.warning(f"Location {location_key} not found in config")
                continue
            
            try:
                location_records = self._collect_location_overnight_forecast(date, location_key)
                all_records.extend(location_records)
                
                # Rate limiting
                time.sleep(self.rate_limit_delay)
                
            except Exception as e:
                logger.error(f"Failed to collect overnight forecast for {location_key}: {e}")
                continue
        
        logger.info(f"Collected {len(all_records)} overnight forecast records for {date}")
        return all_records
    
    def _collect_location_overnight_forecast(self, date: str, location_key: str) -> List[Dict]:
        """Collect overnight forecast for a specific location"""
        
        location = LOCATION_CONFIG[location_key]
        
        # API call to get forecast starting from this date
        # We need forecast for: date at 23:00 through next day at 06:00
        end_date = (datetime.strptime(date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
        
        url = f"{self.base_url}/{location['lat']},{location['lon']}/{date}/{end_date}"
        
        params = {
            'key': self.api_key,
            'unitGroup': WEATHER_API_CONFIG['unit_group'],
            'elements': 'datetime,temp,pressure,humidity,windspeed,winddir,cloudcover,conditions',
            'include': 'hours',
            'contentType': 'json'
        }
        
        try:
            logger.info(f"Requesting overnight forecast for {location_key} from {date} to {end_date}")
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            
            # Process the response
            records = self._process_overnight_forecast_response(data, date, location_key)
            
            logger.info(f"Retrieved {len(records)} overnight forecast records for {location_key}")
            return records
            
        except requests.RequestException as e:
            logger.error(f"API request failed for {location_key}: {e}")
            raise
        except Exception as e:
            logger.error(f"Error processing forecast data for {location_key}: {e}")
            raise
    
    def _process_overnight_forecast_response(self, data: Dict, date: str, location_key: str) -> List[Dict]:
        """Process Visual Crossing API response for overnight hours"""
        
        records = []
        
        if 'days' not in data:
            logger.warning("No days data in API response")
            return records
        
        # We need hours from 23:00 on date to 06:00 on next day
        target_hours = [23, 0, 1, 2, 3, 4, 5, 6]
        
        for day in data['days']:
            day_date = day['datetime']
            
            if 'hours' not in day:
                continue
            
            for hour_data in day['hours']:
                hour_time = hour_data['datetime']
                hour = int(hour_time.split(':')[0])
                
                # Check if this is an overnight hour we need
                is_evening = (day_date == date and hour == 23)
                is_morning = (day_date != date and hour in [0, 1, 2, 3, 4, 5, 6])
                
                if is_evening or is_morning:
                    record = {
                        'location_key': location_key,
                        'location_name': LOCATION_CONFIG[location_key]['name'],
                        'date': date,  # Always the date we're predicting for
                        'forecast_date': day_date,  # Actual date of the forecast hour
                        'hour': hour,
                        'datetime': f"{day_date} {hour_time}:00",
                        'temp_c': hour_data.get('temp'),
                        'pressure_mb': hour_data.get('pressure') * 33.8639 if hour_data.get('pressure') else None,  # Convert inHg to mb
                        'humidity': hour_data.get('humidity'),
                        'windspeed_kph': hour_data.get('windspeed'),
                        'winddir': hour_data.get('winddir'),
                        'cloudcover': hour_data.get('cloudcover'),
                        'conditions': hour_data.get('conditions'),
                        'is_forecast': True,
                        'forecast_type': 'overnight'
                    }
                    
                    records.append(record)
        
        return records
    
    def collect_historical_weather(self, start_date: str, end_date: str, location_keys: List[str] = None) -> List[Dict]:
        """
        Collect historical weather data for analysis
        
        Args:
            start_date (str): Start date in YYYY-MM-DD format
            end_date (str): End date in YYYY-MM-DD format
            location_keys (List[str]): Location keys to collect for
            
        Returns:
            List[Dict]: Historical weather data records
        """
        if location_keys is None:
            location_keys = ['morrison', 'evergreen']
        
        all_records = []
        
        for location_key in location_keys:
            if location_key not in LOCATION_CONFIG:
                logger.warning(f"Location {location_key} not found in config")
                continue
            
            try:
                location_records = self._collect_location_historical(start_date, end_date, location_key)
                all_records.extend(location_records)
                
                # Much more aggressive rate limiting for Visual Crossing
                time.sleep(max(10, self.rate_limit_delay * 3))  # At least 10 seconds between requests
                
            except Exception as e:
                error_msg = str(e).lower()
                if "429" in error_msg or "rate limit" in error_msg:
                    logger.warning(f"Rate limit hit for {location_key}, waiting 300 seconds (5 min)...")
                    time.sleep(300)  # Much longer wait for Visual Crossing
                    # Retry once with exponential backoff
                    try:
                        location_records = self._collect_location_historical(start_date, end_date, location_key)
                        all_records.extend(location_records)
                        # Add extra delay after successful retry
                        time.sleep(30)
                    except Exception as retry_e:
                        retry_msg = str(retry_e).lower()
                        if "429" in retry_msg:
                            logger.error(f"Still rate limited after 5min wait for {location_key}. Skipping this location for now.")
                        else:
                            logger.error(f"Retry failed for {location_key}: {retry_e}")
                        continue
                else:
                    logger.error(f"Failed to collect historical data for {location_key}: {e}")
                    continue
        
        logger.info(f"Collected {len(all_records)} historical weather records")
        return all_records
    
    def _collect_location_historical(self, start_date: str, end_date: str, location_key: str) -> List[Dict]:
        """Collect historical weather data for a specific location"""
        
        location = LOCATION_CONFIG[location_key]
        
        url = f"{self.base_url}/{location['lat']},{location['lon']}/{start_date}/{end_date}"
        
        params = {
            'key': self.api_key,
            'unitGroup': WEATHER_API_CONFIG['unit_group'],
            'elements': 'datetime,temp,pressure,humidity,windspeed,winddir,cloudcover,conditions,solarradiation',
            'include': 'hours',
            'contentType': 'json'
        }
        
        try:
            logger.info(f"Requesting historical data for {location_key} from {start_date} to {end_date}")
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            
            # Process the response
            records = self._process_historical_response(data, location_key)
            
            logger.info(f"Retrieved {len(records)} historical records for {location_key}")
            return records
            
        except requests.RequestException as e:
            logger.error(f"API request failed for {location_key}: {e}")
            raise
        except Exception as e:
            logger.error(f"Error processing historical data for {location_key}: {e}")
            raise
    
    def _process_historical_response(self, data: Dict, location_key: str) -> List[Dict]:
        """Process Visual Crossing API response for historical data"""
        
        records = []
        
        if 'days' not in data:
            logger.warning("No days data in API response")
            return records
        
        for day in data['days']:
            day_date = day['datetime']
            
            if 'hours' not in day:
                continue
            
            for hour_data in day['hours']:
                hour_time = hour_data['datetime']
                
                record = {
                    'location_key': location_key,
                    'location_name': LOCATION_CONFIG[location_key]['name'],
                    'datetime': f"{day_date} {hour_time}:00",
                    'temp_c': hour_data.get('temp'),
                    'pressure_mb': hour_data.get('pressure') * 33.8639 if hour_data.get('pressure') else None,  # Convert inHg to mb
                    'humidity': hour_data.get('humidity'),
                    'windspeed_kph': hour_data.get('windspeed'),
                    'winddir': hour_data.get('winddir'),
                    'cloudcover': hour_data.get('cloudcover'),
                    'solarradiation': hour_data.get('solarradiation'),
                    'conditions': hour_data.get('conditions'),
                    'is_forecast': False,
                    'forecast_type': None
                }
                
                records.append(record)
        
        return records
    
    def store_weather_data(self, records: List[Dict]) -> int:
        """
        Store weather data records in database
        
        Args:
            records (List[Dict]): Weather data records to store
            
        Returns:
            int: Number of records stored
        """
        if not records:
            return 0
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Ensure weather_data table exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS weather_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location_key TEXT NOT NULL,
                location_name TEXT,
                datetime TEXT NOT NULL,
                temp_c REAL,
                pressure_mb REAL,
                humidity REAL,
                windspeed_kph REAL,
                winddir REAL,
                cloudcover REAL,
                solarradiation REAL,
                conditions TEXT,
                is_forecast BOOLEAN DEFAULT FALSE,
                forecast_type TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(location_key, datetime, is_forecast) ON CONFLICT REPLACE
            )
        ''')
        
        inserted_count = 0
        
        for record in records:
            cursor.execute('''
                INSERT OR REPLACE INTO weather_data 
                (location_key, location_name, datetime, temp_c, pressure_mb, humidity,
                 windspeed_kph, winddir, cloudcover, solarradiation, conditions,
                 is_forecast, forecast_type, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                record['location_key'],
                record.get('location_name'),
                record['datetime'],
                record.get('temp_c'),
                record.get('pressure_mb'),
                record.get('humidity'),
                record.get('windspeed_kph'),
                record.get('winddir'),
                record.get('cloudcover'),
                record.get('solarradiation'),
                record.get('conditions'),
                record.get('is_forecast', False),
                record.get('forecast_type'),
                datetime.now().isoformat()
            ))
            inserted_count += 1
        
        conn.commit()
        conn.close()
        
        logger.info(f"Stored {inserted_count} weather data records")
        return inserted_count
    
    def update_current_conditions(self) -> int:
        """
        Update current weather conditions for recent hours
        
        Returns:
            int: Number of records updated
        """
        # Get data for last 6 hours
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(hours=6)).strftime('%Y-%m-%d')
        
        records = self.collect_historical_weather(start_date, end_date)
        return self.store_weather_data(records)


def test_weather_collector():
    """Test the weather data collector"""
    
    try:
        collector = WeatherDataCollector()
        
        # Test overnight forecast
        tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        print(f"Testing overnight forecast collection for {tomorrow}")
        
        overnight_records = collector.collect_overnight_forecast(tomorrow)
        
        if overnight_records:
            print(f"Collected {len(overnight_records)} overnight forecast records")
            
            # Show sample records
            for record in overnight_records[:4]:  # Show first 4 records
                print(f"  {record['location_key']} at {record['hour']:02d}:00 - "
                      f"Temp: {record['temp_c']:.1f}°C, "
                      f"Pressure: {record['pressure_mb']:.1f} mb")
            
            # Store in database
            stored = collector.store_weather_data(overnight_records)
            print(f"Stored {stored} records in database")
            
        else:
            print("No overnight forecast data collected")
        
        # Test historical collection
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        today = datetime.now().strftime('%Y-%m-%d')
        
        print(f"\nTesting historical data collection for {yesterday} to {today}")
        
        historical_records = collector.collect_historical_weather(yesterday, today)
        
        if historical_records:
            print(f"Collected {len(historical_records)} historical records")
            stored = collector.store_weather_data(historical_records)
            print(f"Stored {stored} historical records in database")
        
    except Exception as e:
        print(f"Error testing weather collector: {e}")
        logger.error(f"Weather collector test failed: {e}")


if __name__ == "__main__":
    test_weather_collector()
