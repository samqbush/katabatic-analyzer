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

# Timezone Configuration
TIMEZONE_CONFIG = {
    'morrison_tz': os.getenv('MORRISON_TIMEZONE', 'America/Denver'),
}

# Analysis Configuration
ANALYSIS_CONFIG = {
    'wind_threshold_mph': 15,    # Wind speed threshold for strong wind events
    'morning_start_hour': 6,     # 6:00 AM
    'morning_end_hour': 8,       # 8:00 AM (exclusive)
    'max_wind_speed_mph': 200,   # Validation threshold
    'min_wind_speed_mph': 0,     # Validation threshold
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
def validate_config():
    """Validate that required configuration is present"""
    required_keys = [
        'ECOWITT_APPLICATION_KEY',
        'ECOWITT_API_KEY', 
        'ECOWITT_DEVICE_MAC'
    ]
    
    missing_keys = []
    for key in required_keys:
        if not os.getenv(key):
            missing_keys.append(key)
    
    if missing_keys:
        raise ValueError(f"Missing required environment variables: {', '.join(missing_keys)}")
    
    return True