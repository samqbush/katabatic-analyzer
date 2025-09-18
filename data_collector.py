"""
Data collection from Ecowitt API
Handles fetching historical wind data and processing it for storage
"""
import requests
import logging
import pytz
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import time

from config import ECOWITT_CONFIG, ANALYSIS_CONFIG, validate_config
from timezone_utils import (
    parse_iso8601_to_morrison, 
    morrison_to_utc, 
    utc_to_morrison,
    format_morrison_datetime,
    get_date_string,
    is_morning_hours,
    get_morrison_now
)

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Raised when the Ecowitt API daily/hourly interface access limit is reached."""
    pass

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
                # Ecowitt specific rate limit pattern (code -1 with message about upper limit)
                msg = data.get('msg', 'Unknown error')
                if data.get('code') == -1 and 'upper limit' in msg.lower():
                    raise RateLimitExceeded(f"Rate limit reached: {msg}")
                raise Exception(f"API returned error code {data.get('code')}: {msg}")
            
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
        
        # Extract outdoor data group which contains wind information
        outdoor_data = data.get('outdoor', {})
        wind_data = data.get('wind', {})  # Some devices may have separate wind group
        
        if not outdoor_data and not wind_data:
            logger.warning("No outdoor or wind data found in API response")
            return records
        
        # Get timestamp lists from available data
        timestamps = set()
        
        # Extract timestamps from outdoor data
        for field_name, field_data in outdoor_data.items():
            if isinstance(field_data, dict) and 'list' in field_data:
                timestamps.update(field_data['list'].keys())
        
        # Extract timestamps from wind data if available
        for field_name, field_data in wind_data.items():
            if isinstance(field_data, dict) and 'list' in field_data:
                timestamps.update(field_data['list'].keys())
        
        if not timestamps:
            logger.warning("No timestamp data found in API response")
            return records
        
        # Process each timestamp
        for timestamp_str in timestamps:
            try:
                # Convert Unix timestamp to datetime
                timestamp_int = int(timestamp_str)
                utc_dt = datetime.fromtimestamp(timestamp_int, tz=pytz.UTC)
                morrison_dt = utc_to_morrison(utc_dt)
                
                # Filter to target date
                record_date = get_date_string(morrison_dt)
                if record_date != target_date:
                    continue
                
                # Extract measurements for this timestamp
                record = {
                    'datetime_utc': utc_dt.isoformat(),
                    'datetime_local': morrison_dt.isoformat(),
                    'date': record_date,
                }
                
                # Extract outdoor data
                if outdoor_data:
                    # Temperature
                    temp_data = outdoor_data.get('temperature', {}).get('list', {})
                    if timestamp_str in temp_data:
                        temp_value = temp_data[timestamp_str]
                        if temp_value != '-' and temp_value is not None:
                            try:
                                record['temperature'] = float(temp_value)
                            except (ValueError, TypeError):
                                pass  # Skip invalid temperature values
                    
                    # Humidity
                    humidity_data = outdoor_data.get('humidity', {}).get('list', {})
                    if timestamp_str in humidity_data:
                        humidity_value = humidity_data[timestamp_str]
                        if humidity_value != '-' and humidity_value is not None:
                            try:
                                record['humidity'] = float(humidity_value)
                            except (ValueError, TypeError):
                                pass  # Skip invalid humidity values
                
                # Extract wind data (could be in outdoor or wind group)
                wind_speed = None
                wind_gust = None
                wind_direction = None
                
                # Try outdoor group first
                if 'wind_speed' in outdoor_data:
                    wind_speed_data = outdoor_data['wind_speed'].get('list', {})
                    if timestamp_str in wind_speed_data:
                        speed_value = wind_speed_data[timestamp_str]
                        if speed_value != '-' and speed_value is not None:
                            try:
                                wind_speed = float(speed_value)
                            except (ValueError, TypeError):
                                pass  # Skip invalid wind speed values
                
                if 'wind_gust' in outdoor_data:
                    wind_gust_data = outdoor_data['wind_gust'].get('list', {})
                    if timestamp_str in wind_gust_data:
                        gust_value = wind_gust_data[timestamp_str]
                        if gust_value != '-' and gust_value is not None:
                            try:
                                wind_gust = float(gust_value)
                            except (ValueError, TypeError):
                                pass  # Skip invalid wind gust values
                
                if 'wind_direction' in outdoor_data:
                    wind_dir_data = outdoor_data['wind_direction'].get('list', {})
                    if timestamp_str in wind_dir_data:
                        dir_value = wind_dir_data[timestamp_str]
                        if dir_value != '-' and dir_value is not None:
                            try:
                                wind_direction = float(dir_value)
                            except (ValueError, TypeError):
                                pass  # Skip invalid wind direction values
                
                # Try wind group if not found in outdoor
                if wind_data:
                    if wind_speed is None and 'wind_speed' in wind_data:
                        wind_speed_data = wind_data['wind_speed'].get('list', {})
                        if timestamp_str in wind_speed_data:
                            speed_value = wind_speed_data[timestamp_str]
                            if speed_value != '-' and speed_value is not None:
                                try:
                                    wind_speed = float(speed_value)
                                except (ValueError, TypeError):
                                    pass  # Skip invalid wind speed values
                    
                    if wind_gust is None and 'wind_gust' in wind_data:
                        wind_gust_data = wind_data['wind_gust'].get('list', {})
                        if timestamp_str in wind_gust_data:
                            gust_value = wind_gust_data[timestamp_str]
                            if gust_value != '-' and gust_value is not None:
                                try:
                                    wind_gust = float(gust_value)
                                except (ValueError, TypeError):
                                    pass  # Skip invalid wind gust values
                    
                    if wind_direction is None and 'wind_direction' in wind_data:
                        wind_dir_data = wind_data['wind_direction'].get('list', {})
                        if timestamp_str in wind_dir_data:
                            dir_value = wind_dir_data[timestamp_str]
                            if dir_value != '-' and dir_value is not None:
                                try:
                                    wind_direction = float(dir_value)
                                except (ValueError, TypeError):
                                    pass  # Skip invalid wind direction values
                
                # Validate wind speed
                if wind_speed is not None:
                    if not (ANALYSIS_CONFIG['min_wind_speed_mph'] <= wind_speed <= ANALYSIS_CONFIG['max_wind_speed_mph']):
                        logger.warning(f"Invalid wind speed {wind_speed} at {timestamp_str}")
                        continue
                    record['wind_speed'] = wind_speed
                
                # Validate and add wind gust
                if wind_gust is not None:
                    if (ANALYSIS_CONFIG['min_wind_speed_mph'] <= wind_gust <= ANALYSIS_CONFIG['max_wind_speed_mph']):
                        record['wind_gust'] = wind_gust
                
                # Validate and add wind direction
                if wind_direction is not None:
                    if 0 <= wind_direction <= 360:
                        record['wind_direction'] = wind_direction
                
                # Check if this is during morning hours
                morning_hours = is_morning_hours(
                    morrison_dt,
                    ANALYSIS_CONFIG['morning_start_hour'],
                    ANALYSIS_CONFIG['morning_end_hour']
                )
                record['is_morning_hours'] = morning_hours
                
                records.append(record)
                
            except Exception as e:
                logger.error(f"Error processing timestamp {timestamp_str}: {e}")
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
    
    def collect_today(self) -> List[Dict]:
        """
        Collect wind data for today
        
        Returns:
            List[Dict]: Wind data records for today
        """
        today = get_morrison_now()
        today_str = get_date_string(today)
        
        logger.info(f"Collecting data for today: {today_str}")
        return self.collect_single_date(today_str)
    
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
    
    def update_current_weather(self) -> List[Dict]:
        """
        Collect the most recent weather data (last 2 hours) for prediction updates
        
        Returns:
            List[Dict]: Recent weather data records
        """
        now = get_morrison_now()
        
        # Get last 2 hours of data to ensure we have recent measurements
        start_time = now - timedelta(hours=2)
        
        start_str = start_time.strftime('%Y-%m-%d %H:%M:%S')
        end_str = now.strftime('%Y-%m-%d %H:%M:%S')
        
        logger.info(f"Updating current weather data from {start_str} to {end_str}")
        
        try:
            api_data = self._make_api_request(start_str, end_str)
            
            # Process data for both dates that might be covered
            today_str = get_date_string(now)
            yesterday_str = get_date_string(now - timedelta(days=1))
            
            records = []
            
            # Try processing for today first
            today_records = self._process_wind_data(api_data, today_str)
            records.extend(today_records)
            
            # If we're early in the day, might have yesterday's data too
            if now.hour < 4:  # Early morning, check for late night data from yesterday
                yesterday_records = self._process_wind_data(api_data, yesterday_str)
                records.extend(yesterday_records)
            
            logger.info(f"Updated with {len(records)} recent weather records")
            return records
            
        except Exception as e:
            logger.error(f"Failed to update current weather data: {e}")
            raise
    
    def get_latest_weather_data(self, hours_back: int = 6) -> List[Dict]:
        """
        Get recent weather data for the last N hours (optimized for updates)
        
        Args:
            hours_back (int): Number of hours to look back (default 6)
            
        Returns:
            List[Dict]: Recent weather data records
        """
        now = get_morrison_now()
        start_time = now - timedelta(hours=hours_back)
        
        start_str = start_time.strftime('%Y-%m-%d %H:%M:%S')
        end_str = now.strftime('%Y-%m-%d %H:%M:%S')
        
        logger.info(f"Fetching latest weather data from {start_str} to {end_str}")
        
        try:
            api_data = self._make_api_request(start_str, end_str)
            
            # Process data for all dates that might be covered
            records = []
            dates_to_check = set()
            
            # Determine which dates to process based on time range
            current_time = start_time
            while current_time <= now:
                dates_to_check.add(get_date_string(current_time))
                current_time += timedelta(hours=12)  # Check every 12 hours to catch date changes
            
            for date_str in dates_to_check:
                date_records = self._process_wind_data(api_data, date_str)
                records.extend(date_records)
            
            logger.info(f"Retrieved {len(records)} records from last {hours_back} hours")
            return records
            
        except Exception as e:
            logger.error(f"Failed to get latest weather data: {e}")
            raise