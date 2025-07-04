"""
Timezone utilities for Morrison, Colorado
Handles conversion between UTC and America/Denver timezone
"""
from datetime import datetime, timezone
import pytz
from config import TIMEZONE_CONFIG

# Morrison, CO timezone
MORRISON_TZ = pytz.timezone(TIMEZONE_CONFIG['morrison_tz'])

def utc_to_morrison(utc_datetime):
    """
    Convert UTC datetime to Morrison, CO local time
    
    Args:
        utc_datetime (datetime): UTC datetime object
        
    Returns:
        datetime: Morrison local time datetime object
    """
    if utc_datetime.tzinfo is None:
        # Assume UTC if no timezone info
        utc_datetime = utc_datetime.replace(tzinfo=pytz.UTC)
    elif utc_datetime.tzinfo != pytz.UTC:
        # Convert to UTC first if different timezone
        utc_datetime = utc_datetime.astimezone(pytz.UTC)
    
    return utc_datetime.astimezone(MORRISON_TZ)

def morrison_to_utc(morrison_datetime):
    """
    Convert Morrison, CO local time to UTC
    
    Args:
        morrison_datetime (datetime): Morrison local datetime object
        
    Returns:
        datetime: UTC datetime object
    """
    if morrison_datetime.tzinfo is None:
        # Localize to Morrison timezone if no timezone info
        morrison_datetime = MORRISON_TZ.localize(morrison_datetime)
    
    return morrison_datetime.astimezone(pytz.UTC)

def parse_iso8601_to_morrison(iso_string):
    """
    Parse ISO8601 string and convert to Morrison local time
    
    Args:
        iso_string (str): ISO8601 formatted datetime string
        
    Returns:
        datetime: Morrison local time datetime object
    """
    # Parse the ISO string
    if iso_string.endswith('Z'):
        # UTC timezone indicator
        dt = datetime.fromisoformat(iso_string[:-1]).replace(tzinfo=pytz.UTC)
    elif '+' in iso_string or iso_string.count('-') > 2:
        # Has timezone offset
        dt = datetime.fromisoformat(iso_string)
    else:
        # No timezone info, assume UTC
        dt = datetime.fromisoformat(iso_string).replace(tzinfo=pytz.UTC)
    
    return utc_to_morrison(dt)

def format_morrison_datetime(morrison_datetime, format_string='%Y-%m-%d %H:%M:%S'):
    """
    Format Morrison datetime to string
    
    Args:
        morrison_datetime (datetime): Morrison local datetime
        format_string (str): Format string for datetime
        
    Returns:
        str: Formatted datetime string
    """
    return morrison_datetime.strftime(format_string)

def get_morrison_now():
    """
    Get current time in Morrison, CO timezone
    
    Returns:
        datetime: Current Morrison local time
    """
    return datetime.now(MORRISON_TZ)

def is_morning_hours(morrison_datetime, start_hour=6, end_hour=8):
    """
    Check if datetime falls within morning hours (6-8am by default)
    
    Args:
        morrison_datetime (datetime): Morrison local datetime
        start_hour (int): Morning start hour (inclusive)
        end_hour (int): Morning end hour (exclusive)
        
    Returns:
        bool: True if within morning hours
    """
    hour = morrison_datetime.hour
    return start_hour <= hour < end_hour

def get_date_string(morrison_datetime):
    """
    Get date string (YYYY-MM-DD) from Morrison datetime
    
    Args:
        morrison_datetime (datetime): Morrison local datetime
        
    Returns:
        str: Date string in YYYY-MM-DD format
    """
    return morrison_datetime.strftime('%Y-%m-%d')

def create_morrison_datetime(year, month, day, hour=0, minute=0, second=0):
    """
    Create a Morrison timezone datetime
    
    Args:
        year (int): Year
        month (int): Month
        day (int): Day
        hour (int): Hour (default 0)
        minute (int): Minute (default 0)  
        second (int): Second (default 0)
        
    Returns:
        datetime: Morrison local datetime
    """
    naive_dt = datetime(year, month, day, hour, minute, second)
    return MORRISON_TZ.localize(naive_dt)