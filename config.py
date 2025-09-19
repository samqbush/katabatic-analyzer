"""
Configuration settings for the Katabatic Wind Analyzer
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Configuration
ECOWITT_CONFIG = {
    'application_key': os.getenv('ECOWITT_APPLICATION_KEY'),
    'api_key': os.getenv('ECOWITT_API_KEY'),
    'device_mac': os.getenv('ECOWITT_DEVICE_MAC'),
    'base_url': os.getenv('API_BASE_URL', 'https://api.ecowitt.net/api/v3'),
    'timeout': int(os.getenv('API_TIMEOUT_SECONDS', '30')),
    'cycle_type': '5min',  # 5-minute resolution for recent data
    'call_back': 'outdoor,wind',  # Get both outdoor and wind data groups
    'wind_speed_unitid': 9,  # mph
    'temp_unitid': 2,        # Fahrenheit
    'pressure_unitid': 4,    # inHg
}

# Database Configuration
DATABASE_CONFIG = {
    'path': os.getenv('DATABASE_PATH', './data/wind_data.db'),
    'timeout': 30.0,
}

# Weather API Configuration
WEATHER_API_CONFIG = {
    'visual_crossing_api_key': os.getenv('VISUAL_CROSSING_API_KEY'),
    'base_url': 'https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline',
    'timeout': int(os.getenv('WEATHER_API_TIMEOUT_SECONDS', '30')),
    'rate_limit_delay': float(os.getenv('WEATHER_API_DELAY_SECONDS', '1.0')),
    'unit_group': 'metric',  # Use metric units (Celsius, km/h, etc.)
    'max_retries': 3,
}

# Location Configuration for Weather Analysis
LOCATION_CONFIG = {
    'morrison': {
        'name': 'Morrison, CO',
        'lat': 39.6544,
        'lon': -105.1989,
        'elevation_ft': 5675,
        'description': 'Lower elevation reference point'
    },
    'evergreen': {
        'name': 'Evergreen, CO',
        'lat': 39.6381,
        'lon': -105.3281,
        'elevation_ft': 7220,
        'description': 'Higher elevation reference point'
    },
    'morrison_area': {
        'name': 'Morrison Area (Wheat Ridge 2)',
        'lat': 39.6544,
        'lon': -105.1989,
        'elevation_ft': 5395,
        'description': 'Lower elevation weather station area'
    },
    'evergreen_area': {
        'name': 'Evergreen Area (Evergreen)',
        'lat': 39.6381,
        'lon': -105.3281,
        'elevation_ft': 7002,
        'description': 'Higher elevation weather station area'
    }
}

# Timezone Configuration
TIMEZONE_CONFIG = {
    'morrison_tz': os.getenv('MORRISON_TIMEZONE', 'America/Denver'),
}

# Analysis Configuration
ANALYSIS_CONFIG = {
    'wind_threshold_mph': 15,    # Wind speed threshold for strong wind events
    'morning_start_hour': 6,     # 6:00 AM
    'morning_end_hour': 8,       # 8:00 AM (exclusive)
    'extended_morning_end_hour': 9,  # 9:00 AM (for extended analysis)
    'max_wind_speed_mph': 200,   # Validation threshold
    'min_wind_speed_mph': 0,     # Validation threshold
    
    # Wind day quality thresholds (minutes of strong wind)
    'excellent_day_threshold_minutes': 60,   # 60+ minutes = excellent
    'good_day_threshold_minutes': 30,        # 30+ minutes = good
    'marginal_day_threshold_minutes': 10,    # 10+ minutes = marginal
    # <10 minutes = poor (implicit)
    
    # UI configuration ranges
    'wind_threshold_min': 10,    # Minimum configurable wind threshold
    'wind_threshold_max': 25,    # Maximum configurable wind threshold
}

# Display Configuration
DISPLAY_CONFIG = {
    'chart_height': 400,
    'chart_width': 800,
    'time_format': '%H:%M:%S',
    'date_format': '%Y-%m-%d',
    'datetime_format': '%Y-%m-%d %H:%M:%S',
}

# Logging Configuration
LOGGING_CONFIG = {
    'level': os.getenv('LOG_LEVEL', 'INFO'),
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'file_path': './data/logs/wind_analyzer.log',
}

# Validation function
def validate_config(include_weather_api=False):
    """
    Validate that required configuration is present
    
    Args:
        include_weather_api: Whether to require weather API configuration
    """
    required_keys = [
        'ECOWITT_APPLICATION_KEY',
        'ECOWITT_API_KEY', 
        'ECOWITT_DEVICE_MAC'
    ]
    
    if include_weather_api:
        required_keys.append('VISUAL_CROSSING_API_KEY')
    
    missing_keys = []
    for key in required_keys:
        if not os.getenv(key):
            missing_keys.append(key)
    
    if missing_keys:
        if 'VISUAL_CROSSING_API_KEY' in missing_keys:
            raise ValueError(f"Missing weather API key. Sign up at: https://www.visualcrossing.com/sign-up\nMissing: {', '.join(missing_keys)}")
        else:
            raise ValueError(f"Missing required environment variables: {', '.join(missing_keys)}")
    
    return True

# Convenience exports for common paths
DATABASE_PATH = DATABASE_CONFIG['path']
WEATHER_API_KEY = WEATHER_API_CONFIG['visual_crossing_api_key']