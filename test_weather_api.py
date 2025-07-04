#!/usr/bin/env python3
"""
Test Weather API Setup

This script tests the weather data collection functionality and validates
that the API key is working correctly.
"""

import os
import sys
from datetime import datetime, timedelta
from weather_collector import WeatherDataCollector
from config import validate_config, WEATHER_API_KEY

def test_weather_api():
    """Test the weather API setup and basic functionality"""
    
    print("=== Katabatic Wind Analyzer - Weather API Test ===\n")
    
    # Check if API key is configured
    if not WEATHER_API_KEY:
        print("❌ VISUAL_CROSSING_API_KEY environment variable not set")
        print("\nTo get a free API key:")
        print("1. Visit: https://www.visualcrossing.com/sign-up")
        print("2. Sign up for free account (1,000 records/day)")
        print("3. Get your API key from the dashboard")
        print("4. Set environment variable: export VISUAL_CROSSING_API_KEY='your_key_here'")
        print("5. Or add to .env file: VISUAL_CROSSING_API_KEY=your_key_here")
        return False
    
    print(f"✅ API Key configured: {WEATHER_API_KEY[:8]}...")
    
    # Initialize collector
    try:
        collector = WeatherDataCollector(WEATHER_API_KEY)
        print("✅ Weather collector initialized")
    except Exception as e:
        print(f"❌ Error initializing weather collector: {e}")
        return False
    
    # Test API connection with a small request (last 3 days)
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=2)).strftime('%Y-%m-%d')
    
    print(f"\n📡 Testing API connection with sample data ({start_date} to {end_date})...")
    
    try:
        # Test Morrison data
        weather_data = collector.get_historical_data('morrison', start_date, end_date)
        
        if weather_data:
            print("✅ API connection successful!")
            print(f"   Location: {weather_data.get('resolvedAddress', 'Unknown')}")
            print(f"   Query cost: {weather_data.get('queryCost', 0)} API calls")
            print(f"   Days returned: {len(weather_data.get('days', []))}")
            
            # Check if we have hourly data
            first_day = weather_data.get('days', [{}])[0]
            if 'hours' in first_day and first_day['hours']:
                print(f"   Hourly records: {len(first_day['hours'])} for first day")
            else:
                print("   No hourly data (daily summary only)")
                
        else:
            print("❌ API call failed - no data returned")
            return False
            
    except Exception as e:
        print(f"❌ API test failed: {e}")
        return False
    
    # Test database storage
    print(f"\n💾 Testing database storage...")
    
    try:
        records_stored = collector.store_weather_data('morrison', weather_data)
        print(f"✅ Database storage successful! Stored {records_stored} records")
    except Exception as e:
        print(f"❌ Database storage failed: {e}")
        return False
    
    # Test data retrieval
    print(f"\n📊 Testing data retrieval...")
    
    try:
        summary = collector.get_weather_summary('morrison', start_date, end_date)
        
        if summary.get('record_count', 0) > 0:
            print("✅ Data retrieval successful!")
            print(f"   Records: {summary.get('record_count')}")
            print(f"   Avg Temperature: {summary.get('avg_temp_c')}°C")
            print(f"   Avg Wind Speed: {summary.get('avg_windspeed_kph')} km/h")
            print(f"   Avg Wind Direction: {summary.get('avg_winddir')}°")
        else:
            print("⚠️  No data found in database")
            
    except Exception as e:
        print(f"❌ Data retrieval failed: {e}")
        return False
    
    print("\n🎉 Weather API setup test completed successfully!")
    print("\nNext steps:")
    print("1. Run weather data collection for longer periods")
    print("2. Analyze correlation with your wind data")
    print("3. Look for weather patterns that trigger katabatic events")
    
    return True

def show_locations():
    """Show the configured analysis locations"""
    print("\n📍 Analysis Locations:")
    
    from config import LOCATION_CONFIG
    
    for key, location in LOCATION_CONFIG.items():
        print(f"\n{key.title()}:")
        print(f"  Name: {location['name']}")
        print(f"  Coordinates: {location['lat']}, {location['lon']}")
        print(f"  Elevation: {location['elevation_ft']:,} ft")
        print(f"  Description: {location['description']}")
    
    elevation_diff = LOCATION_CONFIG['evergreen']['elevation_ft'] - LOCATION_CONFIG['morrison']['elevation_ft']
    print(f"\nElevation difference: {elevation_diff:,} ft")
    print("This significant elevation gradient is ideal for katabatic wind analysis!")

if __name__ == "__main__":
    print(f"Python executable: {sys.executable}")
    print(f"Working directory: {os.getcwd()}")
    
    show_locations()
    
    print("\n" + "="*60)
    
    success = test_weather_api()
    
    if not success:
        print("\n💡 Troubleshooting tips:")
        print("- Ensure you have a stable internet connection")
        print("- Verify your API key is correct and active")
        print("- Check that you haven't exceeded your daily API limit")
        print("- Make sure the database directory exists and is writable")
        sys.exit(1)
    else:
        sys.exit(0)
