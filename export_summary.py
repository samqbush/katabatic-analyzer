#!/usr/bin/env python3
"""
Quick data export for sharing morning wind patterns
"""
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def export_morning_summary():
    """Export morning wind summary in text format for easy sharing"""
    
    from database import WindDatabase
    import pandas as pd
    
    db = WindDatabase()
    
    print("🌪️ MORNING WIND SUMMARY (6-8am) - Morrison, CO")
    print("=" * 55)
    
    with db._get_connection() as conn:
        # Daily maximums for morning hours
        daily_max = pd.read_sql_query('''
            SELECT 
                date,
                ROUND(MAX(CASE WHEN is_morning_hours = 1 THEN wind_speed END), 1) as max_morning_wind,
                ROUND(AVG(CASE WHEN is_morning_hours = 1 THEN wind_speed END), 1) as avg_morning_wind,
                COUNT(CASE WHEN is_strong_wind_event = 1 THEN 1 END) as strong_wind_events
            FROM wind_data 
            WHERE wind_speed IS NOT NULL
            GROUP BY date 
            ORDER BY date
        ''', conn)
    
    print("Date       | Max Wind | Avg Wind | Katabatic Events")
    print("           |  (mph)   |  (mph)   |     Count")
    print("-" * 45)
    
    for _, row in daily_max.iterrows():
        max_wind = row['max_morning_wind'] if pd.notna(row['max_morning_wind']) else 0
        avg_wind = row['avg_morning_wind'] if pd.notna(row['avg_morning_wind']) else 0
        events = int(row['strong_wind_events']) if pd.notna(row['strong_wind_events']) else 0
        
        # Highlight the best days
        marker = "🌪️" if max_wind >= 20 else "💨" if max_wind >= 15 else "  "
        
        print(f"{marker} {row['date']} |   {max_wind:5.1f}  |   {avg_wind:5.1f}  |      {events:2d}")
    
    print()
    print("Legend: 🌪️ = 20+ mph peak, 💨 = 15+ mph peak")
    print()
    
    # Export raw data for detailed analysis
    print("📊 DETAILED JUNE 29TH DATA (Best Wind Day):")
    print("-" * 40)
    
    with db._get_connection() as conn:
        june_29_detail = pd.read_sql_query('''
            SELECT 
                time,
                ROUND(wind_speed, 1) as wind_speed,
                ROUND(wind_gust, 1) as wind_gust,
                ROUND(wind_direction, 0) as wind_direction
            FROM wind_data 
            WHERE date = "2025-06-29" 
            AND is_morning_hours = 1
            AND wind_speed IS NOT NULL
            ORDER BY time
        ''', conn)
    
    print("Time     | Wind  | Gust  | Direction")
    print("         | (mph) | (mph) |    (°)")
    print("-" * 32)
    
    for _, row in june_29_detail.iterrows():
        wind = row['wind_speed']
        gust = row['wind_gust']
        direction = int(row['wind_direction']) if pd.notna(row['wind_direction']) else 0
        
        # Highlight strong winds
        marker = "🌪️" if wind >= 20 else "💨" if wind >= 15 else "  "
        
        print(f"{marker} {row['time']} | {wind:5.1f} | {gust:5.1f} |   {direction:3d}°")
    
    print()
    print("**You can copy/paste this text to share the data!**")

if __name__ == "__main__":
    export_morning_summary()
