#!/usr/bin/env python3
"""
Collect historical weather data around good wind days for katabatic analysis
"""

from weather_collector import WeatherDataCollector
from datetime import datetime, timedelta
import os

def main():
    # Initialize collector
    collector = WeatherDataCollector(os.getenv('VISUAL_CROSSING_API_KEY'))

    # Define date range around your good wind events
    # June 29th and July 2nd - let's get a wider window
    start_date = '2025-06-25'  # A few days before June 29th
    end_date = '2025-07-05'    # A few days after July 2nd

    print(f'🌪️ Collecting katabatic wind analysis data: {start_date} to {end_date}')
    print('This covers your good wind days (June 29 & July 2) plus surrounding conditions...')

    # Collect for both Morrison and Evergreen
    results = collector.collect_date_range(start_date, end_date, delay_between_calls=1.5)

    total_records = sum(results.values())
    print(f'✅ Total weather records collected: {total_records}')

    # Show summaries for each location
    for location_key in results.keys():
        summary = collector.get_weather_summary(location_key, start_date, end_date)
        print(f'\n📊 {summary.get("location", location_key)} Summary:')
        print(f'  Records: {summary.get("record_count", 0)}')
        print(f'  Avg Temperature: {summary.get("avg_temp_c")}°C')
        print(f'  Min/Max Temp: {summary.get("min_temp_c")}°C / {summary.get("max_temp_c")}°C')
        print(f'  Avg Wind Speed: {summary.get("avg_windspeed_kph")} km/h')
        print(f'  Max Wind Speed: {summary.get("max_windspeed_kph")} km/h')
        print(f'  Avg Wind Direction: {summary.get("avg_winddir")}°')
        print(f'  Avg Pressure: {summary.get("avg_pressure_mb")} mb')
        print(f'  Avg Humidity: {summary.get("avg_humidity")}%')

    print(f'\n🎯 Next: Look for patterns on June 29th and July 2nd that indicate:')
    print('  - Clear sky cooling conditions')
    print('  - Pressure gradients between Morrison/Evergreen')
    print('  - Wind direction shifts (westerly→northerly)')
    print('  - Temperature inversions')
    print('  - Low humidity (clear skies)')
    
    # Now let's look specifically at the good wind days
    print(f'\n🔍 Analyzing specific good wind days...')
    
    good_wind_days = ['2025-06-29', '2025-07-02']
    
    for day in good_wind_days:
        print(f'\n=== {day} Analysis ===')
        for location_key in results.keys():
            summary = collector.get_weather_summary(location_key, day, day)
            if summary.get('record_count', 0) > 0:
                print(f'{summary.get("location", location_key)}:')
                print(f'  Temp: {summary.get("min_temp_c")}°C - {summary.get("max_temp_c")}°C')
                print(f'  Wind: {summary.get("avg_windspeed_kph")} km/h (max {summary.get("max_windspeed_kph")} km/h)')
                print(f'  Direction: {summary.get("avg_winddir")}°')
                print(f'  Pressure: {summary.get("avg_pressure_mb")} mb')
                print(f'  Humidity: {summary.get("avg_humidity")}%')

if __name__ == "__main__":
    main()
