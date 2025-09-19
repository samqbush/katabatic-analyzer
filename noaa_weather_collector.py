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
        # NOAA CDO Web Services v2 API (correct endpoints)
        self.api_base_url = "https://www.ncei.noaa.gov/cdo-web/api/v2"
        self.timeout = 60
        self.rate_limit_delay = 2  # API allows 5 requests per second
        
        # NOAA CDO API requires token for all requests
        self.api_token = os.getenv('NOAA_CDO_TOKEN')
        
        if not self.api_token:
            logger.error("NOAA_CDO_TOKEN environment variable is required for CDO API v2")
            raise ValueError("NOAA CDO token is required. Get one from: https://www.ncdc.noaa.gov/cdo-web/token")
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Katabatic-Wind-Analyzer/1.0 (Educational Research)',
            'token': self.api_token  # CDO v2 API requires token in header
        })
        
        logger.info("NOAA CDO API v2 configured with authentication token")
        
        # Weather stations for Front Range elevation analysis
        # Found via geographic search - both have verified TMAX/TMIN data and recent coverage
        self.stations = {
            'morrison_area': [
                # Lower elevation reference station (Wheat Ridge area - close to Lakewood)
                {'id': 'GHCND:USC00058995', 'name': 'WHEAT RIDGE 2 CO US', 'distance': 10, 'elevation': 5395}
            ],
            'evergreen_area': [
                # Higher elevation reference station (Evergreen area)
                {'id': 'GHCND:USC00052790', 'name': 'EVERGREEN CO US', 'distance': 9, 'elevation': 7002}
            ]
        }
        
        logger.info("NOAA CDO API v2 weather data collector initialized")

    def _test_api_health(self) -> bool:
        """Test if NOAA CDO v2 API is responding"""
        url = f"{self.api_base_url}/datasets"
        
        try:
            logger.info("Testing NOAA CDO v2 API health...")
            response = self.session.get(url, timeout=30)
            
            if response.status_code == 200:
                logger.info("NOAA CDO v2 API is healthy")
                return True
            elif response.status_code == 429:
                logger.warning("NOAA CDO v2 API rate limited")
                return False
            else:
                logger.warning(f"NOAA CDO v2 API returned status {response.status_code}: {response.text[:200]}")
                return False
                
        except requests.exceptions.Timeout:
            logger.error("NOAA CDO v2 API timeout - service may be experiencing issues")
            return False
        except Exception as e:
            logger.error(f"NOAA CDO v2 API health check failed: {e}")
            return False
    
    def _find_nearest_stations(self, lat: float, lon: float, radius_km: int = 50) -> List[Dict]:
        """Find weather stations near the given coordinates using v1 API"""
        # For v1 API, we'll use our pre-configured fallback stations since 
        # the station search endpoint structure has changed significantly
        logger.info(f"Using pre-configured Colorado Front Range stations for {lat},{lon}")
        
        # Return empty list to trigger use of fallback stations in caller
        return []
    
    def _get_station_data(self, station_id: str, start_date: str, end_date: str) -> List[Dict]:
        """Get weather data from a specific NOAA CDO station using v2 API"""
        url = f"{self.api_base_url}/data"
        
        params = {
            'datasetid': 'GHCND',  # Global Historical Climatology Network Daily
            'stationid': station_id,  # Should be in format GHCND:US1COJF0340
            'startdate': start_date,  # YYYY-MM-DD format
            'enddate': end_date,    # YYYY-MM-DD format
            'datatypeid': 'TMAX,TMIN,PRCP',  # Temperature max, min, precipitation
            'units': 'metric',
            'limit': 1000  # Max allowed by API
        }
        
        try:
            logger.debug(f"Fetching NOAA CDO data for station {station_id} from {start_date} to {end_date}")
            response = self.session.get(url, params=params, timeout=self.timeout)
            
            if response.status_code == 200:
                data = response.json()
                if 'results' in data:
                    logger.info(f"Successfully retrieved {len(data['results'])} records from station {station_id}")
                    return data['results']
                else:
                    logger.warning(f"No results in response from station {station_id}")
                    return []
            else:
                logger.error(f"Failed to get data from station {station_id}: {response.status_code} {response.text[:200]}")
                return []
                
        except Exception as e:
            logger.error(f"Error fetching data from station {station_id}: {e}")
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
        """Process NOAA CDO v2 API response into our standard format"""
        
        records = []
        
        # CDO v2 API returns separate records for each data type (TMAX, TMIN, PRCP)
        # Group by date first
        records_by_date = {}
        for record in data:
            date = record['date'][:10]  # Extract YYYY-MM-DD from datetime
            if date not in records_by_date:
                records_by_date[date] = {}
            
            # Map data type to our field names
            if record['datatype'] == 'TMAX':
                records_by_date[date]['tmax'] = record['value']
            elif record['datatype'] == 'TMIN':
                records_by_date[date]['tmin'] = record['value']
            elif record['datatype'] == 'PRCP':
                records_by_date[date]['prcp'] = record['value']
        
        # Process each date that has both TMAX and TMIN
        for date, day_data in records_by_date.items():
            if 'tmax' not in day_data or 'tmin' not in day_data:
                continue  # Skip dates without complete temperature data
                
            tmax = day_data['tmax']
            tmin = day_data['tmin']
            
            # Generate hourly records for overnight window (prev 23:00 to current 06:00)
            prev_date = (datetime.fromisoformat(date) - timedelta(days=1)).strftime('%Y-%m-%d')
            
            # Previous day 23:00
            dt_str = f"{prev_date} 23:00:00"
            record = self._create_hourly_record_v2(dt_str, tmax, tmin, location_key, station)
            if record:
                records.append(record)
            
            # Current day 00:00 to 06:00
            for hour in range(0, 7):
                dt_str = f"{date} {hour:02d}:00:00"
                record = self._create_hourly_record_v2(dt_str, tmax, tmin, location_key, station)
                if record:
                    records.append(record)
        
        return records
    
    def _create_hourly_record_v2(self, datetime_str: str, tmax: float, tmin: float, location_key: str, station: Dict) -> Optional[Dict]:
        """Create a standardized hourly weather record from NOAA CDO v2 daily data"""
        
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