"""
Visual Crossing Forecast Collector
Collects current conditions and forecasts from Visual Crossing Weather API
for Enhanced Katabatic Wind Prediction
"""

import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import time
import json
import os
from config import WEATHER_API_CONFIG, LOCATION_CONFIG
from timezone_utils import get_morrison_now

# Configure logging
logger = logging.getLogger(__name__)

# Geographic configuration for forecast locations
FORECAST_LOCATIONS = {
    'morrison': {
        'lat': 39.6547,
        'lon': -105.1956,
        'elevation': 5500,  # feet
        'name': 'Morrison, CO'
    },
    'evergreen': {
        'lat': 39.6369,
        'lon': -105.3178,
        'elevation': 7200,  # feet  
        'name': 'Evergreen, CO'
    }
}

class VisualCrossingForecastCollector:
    """Collect current conditions and forecasts from Visual Crossing API"""
    
    def __init__(self):
        """Initialize the forecast collector"""
        self.api_key = WEATHER_API_CONFIG.get('visual_crossing_api_key')
        if not self.api_key:
            logger.warning("Visual Crossing API key not found in config")
        
        self.base_url = WEATHER_API_CONFIG['base_url']
        self.cache = {}
        self.cache_duration = 3600 * 3  # 3 hours
        
        logger.info("Visual Crossing forecast collector initialized")
    
    def get_current_conditions(self, location: str = 'morrison') -> Optional[Dict]:
        """
        Get current weather conditions for specified location
        
        Args:
            location: 'morrison' or 'evergreen'
            
        Returns:
            Dict with current conditions or None if error
        """
        if location not in FORECAST_LOCATIONS:
            logger.error(f"Unknown location: {location}")
            return None
            
        if not self.api_key:
            logger.error("No Visual Crossing API key available")
            return None
        
        try:
            # Check cache first
            cache_key = f"current_{location}"
            if self._is_cached(cache_key):
                return self.cache[cache_key]['data']
            
            loc_config = FORECAST_LOCATIONS[location]
            
            # Build API request for current conditions
            url = f"{self.base_url}/{loc_config['lat']},{loc_config['lon']}/today"
            
            params = {
                'key': self.api_key,
                'include': 'current',
                'elements': 'temp,humidity,pressure,windspeed,winddir,cloudcover,conditions,datetime',
                'unitGroup': 'us'
            }
            
            logger.info(f"Fetching current conditions for {loc_config['name']}")
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            current = data.get('currentConditions', {})
            
            # Format current conditions
            conditions = {
                'location': location,
                'timestamp': datetime.now().isoformat(),
                'temperature_f': current.get('temp'),
                'humidity_percent': current.get('humidity'),
                'pressure_in': current.get('pressure'),
                'wind_speed_mph': current.get('windspeed'),
                'wind_direction_deg': current.get('winddir'),
                'cloud_cover_percent': current.get('cloudcover'),
                'conditions': current.get('conditions'),
                'elevation_ft': loc_config['elevation']
            }
            
            # Cache the result
            self._cache_data(cache_key, conditions)
            
            logger.info(f"Successfully retrieved current conditions for {location}")
            return conditions
            
        except Exception as e:
            logger.error(f"Error fetching current conditions for {location}: {e}")
            return None
    
    def get_overnight_forecast(self, target_date: Optional[str] = None) -> Optional[Dict]:
        """
        Get hourly forecast for tonight (6pm today - 8am tomorrow)
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with overnight forecast data or None if error
        """
        if not self.api_key:
            logger.error("No Visual Crossing API key available")
            return None
        
        try:
            # Determine target date
            if target_date is None:
                morrison_now = get_morrison_now()
                target_date = morrison_now.strftime('%Y-%m-%d')
                next_date = (morrison_now + timedelta(days=1)).strftime('%Y-%m-%d')
            else:
                target_dt = datetime.strptime(target_date, '%Y-%m-%d')
                next_date = (target_dt + timedelta(days=1)).strftime('%Y-%m-%d')
            
            # Check cache
            cache_key = f"overnight_{target_date}"
            if self._is_cached(cache_key):
                return self.cache[cache_key]['data']
            
            # Get forecast for both locations
            overnight_data = {}
            
            for location, loc_config in FORECAST_LOCATIONS.items():
                logger.info(f"Fetching overnight forecast for {loc_config['name']}")
                
                # API request for overnight period
                url = f"{self.base_url}/{loc_config['lat']},{loc_config['lon']}/{target_date}/{next_date}"
                
                params = {
                    'key': self.api_key,
                    'include': 'hours',
                    'elements': 'datetime,temp,humidity,pressure,windspeed,winddir,cloudcover,conditions',
                    'unitGroup': 'us'
                }
                
                response = requests.get(url, params=params, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                
                # Extract overnight hours (6pm today - 8am tomorrow)
                overnight_hours = []
                
                for day in data.get('days', []):
                    day_date = day.get('datetime')
                    hours = day.get('hours', [])
                    
                    for hour in hours:
                        hour_time = hour.get('datetime')
                        hour_num = int(hour_time.split(':')[0])
                        
                        # Include 6pm-11pm today and 12am-8am tomorrow
                        if (day_date == target_date and hour_num >= 18) or \
                           (day_date == next_date and hour_num <= 8):
                            overnight_hours.append({
                                'datetime': f"{day_date} {hour_time}",
                                'hour': hour_num,
                                'temperature_f': hour.get('temp'),
                                'humidity_percent': hour.get('humidity'),
                                'pressure_in': hour.get('pressure'),
                                'wind_speed_mph': hour.get('windspeed'),
                                'wind_direction_deg': hour.get('winddir'),
                                'cloud_cover_percent': hour.get('cloudcover'),
                                'conditions': hour.get('conditions')
                            })
                
                overnight_data[location] = {
                    'location': location,
                    'elevation_ft': loc_config['elevation'],
                    'hours': overnight_hours
                }
            
            forecast_result = {
                'target_date': target_date,
                'next_date': next_date,
                'timestamp': datetime.now().isoformat(),
                'locations': overnight_data
            }
            
            # Cache the result
            self._cache_data(cache_key, forecast_result)
            
            logger.info(f"Successfully retrieved overnight forecast for {target_date}")
            return forecast_result
            
        except Exception as e:
            logger.error(f"Error fetching overnight forecast: {e}")
            return None
    
    def get_multi_location_forecast(self, hours: int = 24) -> Optional[Dict]:
        """
        Get multi-location forecast for next N hours
        
        Args:
            hours: Number of hours to forecast (default 24)
            
        Returns:
            Dict with forecast data for all locations or None if error
        """
        if not self.api_key:
            logger.error("No Visual Crossing API key available")
            return None
        
        try:
            cache_key = f"multi_forecast_{hours}h"
            if self._is_cached(cache_key):
                return self.cache[cache_key]['data']
            
            morrison_now = get_morrison_now()
            end_time = morrison_now + timedelta(hours=hours)
            
            forecast_data = {}
            
            for location, loc_config in FORECAST_LOCATIONS.items():
                logger.info(f"Fetching {hours}h forecast for {loc_config['name']}")
                
                url = f"{self.base_url}/{loc_config['lat']},{loc_config['lon']}/{morrison_now.strftime('%Y-%m-%d')}/{end_time.strftime('%Y-%m-%d')}"
                
                params = {
                    'key': self.api_key,
                    'include': 'hours',
                    'elements': 'datetime,temp,humidity,pressure,windspeed,winddir,cloudcover,conditions',
                    'unitGroup': 'us'
                }
                
                response = requests.get(url, params=params, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                
                # Extract hourly data
                hourly_data = []
                for day in data.get('days', []):
                    for hour in day.get('hours', []):
                        hour_datetime = f"{day.get('datetime')} {hour.get('datetime')}"
                        hourly_data.append({
                            'datetime': hour_datetime,
                            'temperature_f': hour.get('temp'),
                            'humidity_percent': hour.get('humidity'),
                            'pressure_in': hour.get('pressure'),
                            'wind_speed_mph': hour.get('windspeed'),
                            'wind_direction_deg': hour.get('winddir'),
                            'cloud_cover_percent': hour.get('cloudcover'),
                            'conditions': hour.get('conditions')
                        })
                
                forecast_data[location] = {
                    'location': location,
                    'elevation_ft': loc_config['elevation'],
                    'hours': hourly_data[:hours]  # Limit to requested hours
                }
            
            result = {
                'forecast_hours': hours,
                'start_time': morrison_now.isoformat(),
                'end_time': end_time.isoformat(),
                'timestamp': datetime.now().isoformat(),
                'locations': forecast_data
            }
            
            # Cache the result
            self._cache_data(cache_key, result)
            
            logger.info(f"Successfully retrieved {hours}h multi-location forecast")
            return result
            
        except Exception as e:
            logger.error(f"Error fetching multi-location forecast: {e}")
            return None
    
    def _is_cached(self, cache_key: str) -> bool:
        """Check if data is cached and still valid"""
        if cache_key not in self.cache:
            return False
        
        cached_time = self.cache[cache_key]['timestamp']
        return (time.time() - cached_time) < self.cache_duration
    
    def _cache_data(self, cache_key: str, data: Dict):
        """Cache data with timestamp"""
        self.cache[cache_key] = {
            'timestamp': time.time(),
            'data': data
        }
    
    def get_api_usage_info(self) -> Dict:
        """Get information about API usage and limits"""
        return {
            'api_configured': bool(self.api_key),
            'cache_duration_hours': self.cache_duration / 3600,
            'cached_items': len(self.cache),
            'locations_configured': list(FORECAST_LOCATIONS.keys()),
            'rate_limit_note': 'Visual Crossing free tier: 1000 calls/day'
        }


def test_visual_crossing_integration():
    """Test Visual Crossing API integration"""
    print("Testing Visual Crossing Forecast Collector...")
    
    collector = VisualCrossingForecastCollector()
    
    # Test API configuration
    usage_info = collector.get_api_usage_info()
    print(f"API Configured: {usage_info['api_configured']}")
    print(f"Locations: {usage_info['locations_configured']}")
    
    if not usage_info['api_configured']:
        print("❌ No API key configured - add 'visual_crossing_api_key' to config")
        return False
    
    try:
        # Test current conditions
        print("\n📊 Testing current conditions...")
        current_morrison = collector.get_current_conditions('morrison')
        if current_morrison:
            print(f"✅ Morrison current: {current_morrison['temperature_f']}°F, {current_morrison['conditions']}")
        
        current_evergreen = collector.get_current_conditions('evergreen')
        if current_evergreen:
            print(f"✅ Evergreen current: {current_evergreen['temperature_f']}°F, {current_evergreen['conditions']}")
        
        # Test overnight forecast
        print("\n🌙 Testing overnight forecast...")
        overnight = collector.get_overnight_forecast()
        if overnight:
            locations = overnight['locations']
            for location, data in locations.items():
                hours_count = len(data['hours'])
                print(f"✅ {location}: {hours_count} overnight hours forecasted")
        
        print("\n🎉 Visual Crossing integration test completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False


if __name__ == "__main__":
    test_visual_crossing_integration()