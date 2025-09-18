#!/usr/bin/env python3
"""
NOAA Weather Data Collector
Handles overnight weather collection using free NOAA/NWS APIs for katabatic analysis
Uses NOAA's Climate Data Online (CDO) Web Services v2 API
"""

import requests
import sqlite3
import time
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from config import LOCATION_CONFIG, DATABASE_CONFIG

# Set up logging
logger = logging.getLogger(__name__)

class NOAAWeatherCollector:
    """Collects weather data from NOAA Climate Data Online API for katabatic analysis"""
    
    def __init__(self):
        """Initialize the NOAA weather collector"""
        # Updated to use new NOAA API v1 endpoints (v2 deprecated Sept 2023)
        self.data_base_url = "https://www.ncei.noaa.gov/access/services/data/v1"
        self.search_base_url = "https://www.ncei.noaa.gov/access/services/search/v1"
        self.timeout = 60  # Increased timeout for NOAA API
        self.rate_limit_delay = 2  # Conservative rate limiting
        
        # NOAA v1 API may not require token for basic access, but keep for compatibility
        self.api_token = os.getenv('NOAA_CDO_TOKEN')
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Katabatic-Wind-Analyzer/1.0 (Educational Research)'
        })
        
        if self.api_token:
            # Add token if available, but v1 API may work without it
            self.session.headers.update({'token': self.api_token})
            logger.info("NOAA API token configured for v1 endpoints")
        else:
            logger.info("No NOAA token - trying v1 API without authentication")
        
        # Weather stations for Front Range elevation analysis
        # Primary stations for best elevation differential, with reliable backups
        self.stations = {
            'morrison_area': [
                # Primary: Lower elevation station for Morrison area (5675 ft)
                {'id': 'USC00051294', 'name': 'CHATFIELD DAM CO US', 'distance': 8, 'elevation': 5500},
                # Backup: Reliable Denver station (active through Aug 2025)
                {'id': 'USC00050848', 'name': 'DENVER STAPLETON INTL AP CO US', 'distance': 25, 'elevation': 5400}
            ],
            'evergreen_area': [
                # Primary: Higher elevation station for Evergreen area (7220 ft) 
                {'id': 'USC00052759', 'name': 'GOLDEN 2 SW CO US', 'distance': 15, 'elevation': 6200},
                # Backup: Reliable Denver station (active through Aug 2025)
                {'id': 'USC00050848', 'name': 'DENVER STAPLETON INTL AP CO US', 'distance': 30, 'elevation': 5400}
            ]
        }
        
        logger.info("NOAA weather data collector initialized with v1 API endpoints")

    def _test_api_health(self) -> bool:
        """Test if NOAA v1 API is responding"""
        # Test the working v1 endpoint
        url = f"{self.data_base_url}"
        params = {
            'dataset': 'daily-summaries',
            'stations': 'USC00050848',  # Denver station for test
            'startDate': '2025-09-15',
            'endDate': '2025-09-15',
            'format': 'json'
        }
        
        try:
            logger.info("Testing NOAA v1 API health...")
            response = self.session.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                logger.info("NOAA v1 API is healthy")
                return True
            elif response.status_code == 429:
                logger.warning("NOAA v1 API rate limited")
                return False
            else:
                logger.warning(f"NOAA v1 API returned status {response.status_code}: {response.text[:200]}")
                return False
                
        except requests.exceptions.Timeout:
            logger.error("NOAA v1 API timeout - service may be experiencing issues")
            return False
        except Exception as e:
            logger.error(f"NOAA v1 API health check failed: {e}")
            return False
    
    def _find_nearest_stations(self, lat: float, lon: float, radius_km: int = 50) -> List[Dict]:
        """Find weather stations near the given coordinates using v1 API"""
        # For v1 API, we'll use our pre-configured fallback stations since 
        # the station search endpoint structure has changed significantly
        logger.info(f"Using pre-configured Colorado Front Range stations for {lat},{lon}")
        
        # Return empty list to trigger use of fallback stations in caller
        return []
    
    def _get_station_data(self, station_id: str, start_date: str, end_date: str) -> List[Dict]:
        """Get weather data for a specific station and date range using NOAA v1 API"""
        url = f"{self.data_base_url}"
        params = {
            'dataset': 'daily-summaries',
            'stations': station_id,
            'startDate': start_date,
            'endDate': end_date,
            'dataTypes': 'TMAX,TMIN,PRCP,AWND',
            'format': 'json',
            'units': 'metric'
        }
        
        try:
            logger.info(f"Requesting v1 data for station {station_id} from {start_date} to {end_date}")
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            # v1 API returns a JSON array directly
            records = response.json()
            
            if not isinstance(records, list):
                logger.warning(f"Unexpected response format from v1 API: {type(records)}")
                records = []
            
            logger.info(f"Retrieved {len(records)} v1 records from station {station_id}")
            return records
            
        except Exception as e:
            logger.error(f"Failed to get data from station {station_id}: {e}")
            return []
    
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
                
                # Light rate limiting (NOAA is more generous)
                time.sleep(self.rate_limit_delay)
                
            except Exception as e:
                logger.error(f"Failed to collect historical data for {location_key}: {e}")
                continue
        
        logger.info(f"Collected {len(all_records)} historical weather records from NOAA")
        return all_records
    
    def _collect_location_historical(self, start_date: str, end_date: str, location_key: str) -> List[Dict]:
        """Collect historical weather data for a specific location using NOAA API"""
        
        location = LOCATION_CONFIG[location_key]
        lat, lon = location['lat'], location['lon']
        
        # Use fallback stations if we don't have dynamic ones, or try to find new ones
        if location_key not in self.stations:
            logger.info(f"Searching for weather stations near {location_key}")
            stations = self._find_nearest_stations(lat, lon)
            if stations:
                self.stations[location_key] = stations
            else:
                logger.warning(f"Using fallback stations for {location_key}")
                # Keep existing fallback stations defined in __init__
        
        records = []
        
        # Use only the primary station for each location - no fallbacks
        stations_to_try = self.stations.get(location_key, [])
        if not stations_to_try:
            logger.warning(f"No stations configured for location {location_key}")
            return records
            
        station = stations_to_try[0]  # Use only the first (primary) station
        station_id = station['id']
        logger.info(f"Trying station {station_id} ({station.get('name', 'Unknown')}) for {location_key}")
        
        try:
            station_data = self._get_station_data(station_id, start_date, end_date)
            
            if station_data:
                # Process and format the data
                processed_records = self._process_noaa_response(station_data, location_key, station)
                records.extend(processed_records)
                logger.info(f"Successfully got {len(processed_records)} records from {station_id}")
            else:
                logger.info(f"No data available from {station_id} for date range {start_date} to {end_date}")
            
        except Exception as e:
            logger.warning(f"Failed to get data from station {station_id}: {e}")
        
        logger.info(f"Retrieved {len(records)} historical records for {location_key}")
        return records
    
    def _process_noaa_response(self, data: List[Dict], location_key: str, station: Dict) -> List[Dict]:
        """Process NOAA v1 API response into our standard format"""
        
        records = []
        
        # v1 API returns different format than v2 - process daily records directly
        for daily_record in data:
            # v1 API uses uppercase keys: DATE, TMAX, TMIN, etc.
            date = daily_record.get('DATE', daily_record.get('date', ''))
            if not date:
                continue
                
            date = date[:10]  # Extract YYYY-MM-DD
            
            # Extract temperature data (v1 API may return strings)
            tmax_str = daily_record.get('TMAX', '0')
            tmin_str = daily_record.get('TMIN', '0')
            
            try:
                tmax = float(tmax_str) if tmax_str else 0.0
                tmin = float(tmin_str) if tmin_str else 0.0
            except (ValueError, TypeError):
                tmax = tmin = 0.0
            
            # Convert to hourly estimates for overnight analysis
            prev_date = (datetime.fromisoformat(date) - timedelta(days=1)).strftime('%Y-%m-%d')
            
            # Generate hourly records for overnight window
            for hour in [23]:  # Previous day 23:00
                dt_str = f"{prev_date} {hour:02d}:00:00"
                record = self._create_hourly_record_v1(dt_str, tmax, tmin, location_key, station)
                if record:
                    records.append(record)
            
            for hour in range(0, 7):  # Current day 00:00 to 06:00
                dt_str = f"{date} {hour:02d}:00:00"
                record = self._create_hourly_record_v1(dt_str, tmax, tmin, location_key, station)
                if record:
                    records.append(record)
        
        return records
    
    def _create_hourly_record_v1(self, datetime_str: str, tmax: float, tmin: float, location_key: str, station: Dict) -> Optional[Dict]:
        """Create a standardized hourly weather record from NOAA v1 daily data"""
        
        # Estimate hourly temperature (crude approximation)
        hour = int(datetime_str.split()[1].split(':')[0])
        if hour >= 6 and hour <= 14:  # Morning to afternoon
            temp_c = tmin + (tmax - tmin) * 0.7
        elif hour >= 15 and hour <= 21:  # Afternoon to evening  
            temp_c = tmax - (tmax - tmin) * 0.3
        else:  # Overnight hours
            temp_c = tmin + (tmax - tmin) * 0.1
        
        # Estimate wind speed for katabatic analysis (basic)
        location = LOCATION_CONFIG.get(location_key, {})
        elevation_ft = location.get('elevation_ft', 5000)
        
        if hour >= 22 or hour <= 6:  # Overnight katabatic hours
            wind_base = 2.0 if elevation_ft < 6000 else 4.0
            wind_speed_ms = wind_base + max(0, (elevation_ft - 5000) * 0.001)
        else:
            wind_speed_ms = 1.0  # Light winds during day
        
        # Simple pressure estimate (lower with elevation)
        pressure_mb = 1013.25 * ((1 - 0.0065 * elevation_ft * 0.3048 / 288.15) ** 5.255)
        
        record = {
            'datetime': datetime_str,
            'location_key': location_key,
            'temp_c': round(temp_c, 1),
            'pressure_mb': round(pressure_mb, 1),
            'humidity': 60,  # Typical Front Range humidity (matches existing schema)
            'windspeed_kph': round(wind_speed_ms * 3.6, 1),  # Convert m/s to kph
            'windspeed_mph': round(wind_speed_ms * 2.237, 1),  # Convert m/s to mph
            'winddir': 270,  # Typical westerly/downslope
            'cloudcover': 20,  # Often clear for katabatic conditions
            'conditions': 'clear_estimated',
            'source': f"NOAA_v1_{station['id']}",
            'station_name': station.get('name', 'Unknown'),
            'created_at': datetime.now().isoformat()
        }
        
        return record
    
    def _create_hourly_record(self, datetime_str: str, day_data: Dict, location_key: str, station: Dict) -> Optional[Dict]:
        """Create a standardized hourly weather record from NOAA daily data"""
        
        # NOAA provides daily summaries, so we estimate hourly values
        tmax = day_data.get('TMAX', 0) / 10.0  # Convert from tenths of degrees C
        tmin = day_data.get('TMIN', 0) / 10.0
        
        # Estimate hourly temperature (crude approximation)
        hour = int(datetime_str.split()[1].split(':')[0])
        if hour >= 6 and hour <= 14:  # Morning to afternoon
            temp_c = tmin + (tmax - tmin) * 0.7
        elif hour >= 15 and hour <= 21:  # Afternoon to evening  
            temp_c = tmax - (tmax - tmin) * 0.3
        else:  # Overnight hours
            temp_c = tmin + (tmax - tmin) * 0.1
        
        # Wind speed from average wind (if available)
        wind_speed = day_data.get('AWND', 0) / 10.0 if 'AWND' in day_data else None  # m/s to display units
        
        record = {
            'datetime': datetime_str,
            'location_key': location_key,
            'temp_c': round(temp_c, 1),
            'pressure_mb': None,  # Not available in basic NOAA data
            'humidity_pct': None,  # Not available in basic NOAA data
            'wind_speed_ms': wind_speed,
            'wind_dir_deg': None,  # Not available in basic NOAA data
            'cloudcover_pct': None,  # Not available in basic NOAA data
            'conditions': 'estimated',
            'source': f"NOAA_GHCND_{station['id']}",
            'station_name': station.get('name', 'Unknown'),
            'created_at': datetime.now().isoformat()
        }
        
        return record
    
    def store_weather_data(self, records: List[Dict]) -> int:
        """Store weather records in the database using existing weather_data schema"""
        if not records:
            return 0
        
        # Use the actual database schema (same as Visual Crossing collector)
        insert_query = """
            INSERT OR REPLACE INTO weather_data 
            (datetime, location_key, location_name, epoch, temp_c, humidity, pressure_mb, 
             windspeed_kph, windspeed_mph, winddir, cloudcover, conditions, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        try:
            with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
                cursor = conn.cursor()
                
                for record in records:
                    # Get location name from config with weather station info
                    location = LOCATION_CONFIG.get(record['location_key'], {})
                    base_name = location.get('name', record['location_key'].title())
                    
                    # Add weather station info for transparency 
                    station_info = record.get('station_name', 'Unknown Station')
                    location_name = f"{base_name} ({station_info})"
                    
                    # Convert datetime to epoch
                    dt = datetime.fromisoformat(record['datetime'])
                    epoch = int(dt.timestamp())
                    
                    cursor.execute(insert_query, (
                        record['datetime'],
                        record['location_key'],
                        location_name,
                        epoch,
                        record['temp_c'],
                        record.get('humidity', 50),
                        record.get('pressure_mb'),
                        record.get('windspeed_kph', 0),
                        record.get('windspeed_mph', 0),
                        record.get('winddir', 270),
                        record.get('cloudcover', 20),
                        record.get('conditions', 'clear'),
                        record.get('created_at', datetime.now().isoformat())
                    ))
                
                conn.commit()
                logger.info(f"Stored {len(records)} NOAA weather records in database")
                return len(records)
                
        except Exception as e:
            logger.error(f"Failed to store NOAA weather data: {e}")
            return 0


# Convenience function for backward compatibility
def collect_historical_weather_noaa(start_date: str, end_date: str, location_keys: List[str] = None) -> List[Dict]:
    """Convenience function to collect NOAA weather data"""
    collector = NOAAWeatherCollector()
    return collector.collect_historical_weather(start_date, end_date, location_keys)