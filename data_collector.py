"""
Data collection from Ecowitt API
Handles fetching historical wind data and processing it for storage
"""
import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import time

from config import ECOWITT_CONFIG, ANALYSIS_CONFIG, validate_config
from timezone_utils import (
    parse_iso8601_to_morrison, 
    morrison_to_utc, 
    format_morrison_datetime,
    get_date_string,
    is_morning_hours,
    get_morrison_now
)

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EcowittCollector:
    """Handles data collection from Ecowitt API"""
    
    def __init__(self):
        """Initialize the collector with API configuration"""
        validate_config()
        self.config = ECOWITT_CONFIG.copy()
        self.session = requests.Session()
        self.session.timeout = self.config['timeout']
        
        logger.info("Ecowitt collector initialized")
    
    def _build_api_url(self, start_date: str, end_date: str) -> str:
        """
        Build the complete API URL with parameters
        
        Args:
            start_date (str): Start date in ISO8601 format
            end_date (str): End date in ISO8601 format
            
        Returns:
            str: Complete API URL
        """
        base_url = f"{self.config['base_url']}/device/history"
        
        params = {
            'application_key': self.config['application_key'],
            'api_key': self.config['api_key'],
            'mac': self.config['device_mac'],
            'start_date': start_date,
            'end_date': end_date,
            'cycle_type': self.config['cycle_type'],
            'call_back': self.config['call_back'],
            'wind_speed_unitid': self.config['wind_speed_unitid']
        }
        
        # Build query string
        query_parts = []
        for key, value in params.items():
            if value is not None:
                query_parts.append(f"{key}={value}")
        
        return f"{base_url}?{'&'.join(query_parts)}"
    
    def _make_api_request(self, start_date: str, end_date: str) -> Dict:
        """
        Make API request to Ecowitt
        
        Args:
            start_date (str): Start date in ISO8601 format  
            end_date (str): End date in ISO8601 format
            
        Returns:
            Dict: API response data
            
        Raises:
            Exception: If API request fails
        """
        url = self._build_api_url(start_date, end_date)
        
        try:
            logger.info(f"Making API request for {start_date} to {end_date}")
            response = self.session.get(url)
            response.raise_for_status()
            
            data = response.json()
            
            # Check API response code
            if data.get('code') != 0:
                raise Exception(f"API returned error code {data.get('code')}: {data.get('msg', 'Unknown error')}")
            
            logger.info(f"Successfully retrieved data from API")
            return data
            
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed: {e}")
            raise
        except Exception as e:
            logger.error(f"API response error: {e}")
            raise
    
    def _process_wind_data(self, api_data: Dict, target_date: str) -> List[Dict]:
        """
        Process API response and extract wind data
        
        Args:
            api_data (Dict): Raw API response data
            target_date (str): Target date for filtering (YYYY-MM-DD)
            
        Returns:
            List[Dict]: Processed wind data records
        """
        records = []
        
        if 'data' not in api_data:
            logger.warning("No data field in API response")
            return records
        
        data = api_data['data']
        
        # Extract wind data - API structure may vary
        wind_data = data.get('wind', {})
        
        if not wind_data:
            logger.warning("No wind data found in API response")
            return records
        
        # Process each timestamp
        wind_speed_data = wind_data.get('wind_speed', {})
        wind_gust_data = wind_data.get('wind_gust', {})
        wind_direction_data = wind_data.get('wind_direction', {})
        
        # Get all timestamps from wind speed data
        timestamps = list(wind_speed_data.keys()) if wind_speed_data else []
        
        for timestamp in timestamps:
            try:
                # Parse timestamp and convert to Morrison time
                morrison_dt = parse_iso8601_to_morrison(timestamp)
                utc_dt = morrison_to_utc(morrison_dt)
                
                # Filter to target date
                record_date = get_date_string(morrison_dt)
                if record_date != target_date:
                    continue
                
                # Extract wind measurements
                wind_speed = wind_speed_data.get(timestamp)
                wind_gust = wind_gust_data.get(timestamp)
                wind_direction = wind_direction_data.get(timestamp)
                
                # Validate wind speed
                if wind_speed is not None:
                    wind_speed = float(wind_speed)
                    if not (ANALYSIS_CONFIG['min_wind_speed_mph'] <= wind_speed <= ANALYSIS_CONFIG['max_wind_speed_mph']):
                        logger.warning(f"Invalid wind speed {wind_speed} at {timestamp}")
                        continue
                
                # Validate wind gust
                if wind_gust is not None:
                    wind_gust = float(wind_gust)
                    if not (ANALYSIS_CONFIG['min_wind_speed_mph'] <= wind_gust <= ANALYSIS_CONFIG['max_wind_speed_mph']):
                        wind_gust = None
                
                # Validate wind direction
                if wind_direction is not None:
                    wind_direction = float(wind_direction)
                    if not (0 <= wind_direction <= 360):
                        wind_direction = None
                
                # Check if this is during morning hours
                morning_hours = is_morning_hours(
                    morrison_dt,
                    ANALYSIS_CONFIG['morning_start_hour'],
                    ANALYSIS_CONFIG['morning_end_hour']
                )
                
                record = {
                    'datetime_utc': utc_dt.isoformat(),
                    'datetime_local': morrison_dt.isoformat(),
                    'date': record_date,
                    'wind_speed': wind_speed,
                    'wind_gust': wind_gust,
                    'wind_direction': wind_direction,
                    'is_morning_hours': morning_hours
                }
                
                records.append(record)
                
            except Exception as e:
                logger.error(f"Error processing timestamp {timestamp}: {e}")
                continue
        
        logger.info(f"Processed {len(records)} wind data records for {target_date}")
        return records
    
    def collect_date_range(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Collect wind data for a date range
        
        Args:
            start_date (str): Start date (YYYY-MM-DD)
            end_date (str): End date (YYYY-MM-DD)
            
        Returns:
            List[Dict]: All wind data records for the date range
        """
        all_records = []
        
        # Process one day at a time (API requirement for 5-minute data)
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        while current_date <= end_dt:
            date_str = current_date.strftime('%Y-%m-%d')
            
            try:
                records = self.collect_single_date(date_str)
                all_records.extend(records)
                
                # Add delay between requests to be respectful
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"Failed to collect data for {date_str}: {e}")
                continue
            
            current_date += timedelta(days=1)
        
        logger.info(f"Collected {len(all_records)} total records for date range {start_date} to {end_date}")
        return all_records
    
    def collect_single_date(self, date: str) -> List[Dict]:
        """
        Collect wind data for a single date
        
        Args:
            date (str): Date in YYYY-MM-DD format
            
        Returns:
            List[Dict]: Wind data records for the date
        """
        # API expects ISO8601 format with time
        start_time = f"{date} 00:00:00"
        end_time = f"{date} 23:59:59"
        
        try:
            api_data = self._make_api_request(start_time, end_time)
            records = self._process_wind_data(api_data, date)
            
            logger.info(f"Collected {len(records)} records for {date}")
            return records
            
        except Exception as e:
            logger.error(f"Failed to collect data for {date}: {e}")
            raise
    
    def collect_yesterday(self) -> List[Dict]:
        """
        Collect wind data for yesterday
        
        Returns:
            List[Dict]: Wind data records for yesterday
        """
        yesterday = get_morrison_now() - timedelta(days=1)
        yesterday_str = get_date_string(yesterday)
        
        logger.info(f"Collecting data for yesterday: {yesterday_str}")
        return self.collect_single_date(yesterday_str)
    
    def collect_last_n_days(self, days: int) -> List[Dict]:
        """
        Collect wind data for the last N days
        
        Args:
            days (int): Number of days to collect
            
        Returns:
            List[Dict]: Wind data records
        """
        end_date = get_morrison_now() - timedelta(days=1)  # Don't include today
        start_date = end_date - timedelta(days=days-1)
        
        start_str = get_date_string(start_date)
        end_str = get_date_string(end_date)
        
        logger.info(f"Collecting data for last {days} days: {start_str} to {end_str}")
        return self.collect_date_range(start_str, end_str)