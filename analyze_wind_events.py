#!/usr/bin/env python3
"""
Katabatic Event Analysis Script
Shows exactly what the system considers strong wind events and why
"""
import sys
import os
import pandas as pd
from datetime import datetime

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def analyze_strong_wind_events():
    """Analyze strong wind event detection in detail"""
    print("🌪️ Strong Wind Event Analysis")
    print("=" * 60)
    
    try:
        from database import WindDatabase
        from config import ANALYSIS_CONFIG
        
        db = WindDatabase()
        
        print("⚙️ Current Detection Criteria:")
        print(f"   • Time window: {ANALYSIS_CONFIG['morning_start_hour']}:00 - {ANALYSIS_CONFIG['morning_end_hour']}:00 AM (Morrison local time)")
        print(f"   • Wind speed threshold: >{ANALYSIS_CONFIG['wind_threshold_mph']} mph")
        print(f"   • Must be SUSTAINED wind (not just gusts)")
        print()
        
        # Get detailed morning hours analysis
        with db._get_connection() as conn:
            # Daily breakdown of morning wind data
            daily_analysis = pd.read_sql_query('''
                SELECT 
                    date,
                    COUNT(CASE WHEN is_morning_hours = 1 THEN 1 END) as morning_records,
                    ROUND(AVG(CASE WHEN is_morning_hours = 1 THEN wind_speed END), 1) as avg_morning_wind,
                    ROUND(MAX(CASE WHEN is_morning_hours = 1 THEN wind_speed END), 1) as max_morning_wind,
                    ROUND(MAX(CASE WHEN is_morning_hours = 1 THEN wind_gust END), 1) as max_morning_gust,
                    COUNT(CASE WHEN is_strong_wind_event = 1 THEN 1 END) as strong_wind_events,
                    ROUND(MAX(CASE WHEN is_strong_wind_event = 1 THEN wind_speed END), 1) as strongest_wind_event
                FROM wind_data 
                WHERE wind_speed IS NOT NULL
                GROUP BY date 
                ORDER BY date DESC
            ''', conn)
        
        print("📊 Daily Morning Wind Analysis (6-8am):")
        print("=" * 80)
        print("Date       | Morning | Avg Wind | Max Wind | Max Gust | Strong   | Strongest")
        print("           | Records |   (mph)  |   (mph)  |   (mph)  | Events   | Event (mph)")
        print("-" * 80)
        
        for _, row in daily_analysis.iterrows():
            date = row['date']
            morning_recs = int(row['morning_records']) if pd.notna(row['morning_records']) else 0
            avg_wind = row['avg_morning_wind'] if pd.notna(row['avg_morning_wind']) else 0
            max_wind = row['max_morning_wind'] if pd.notna(row['max_morning_wind']) else 0
            max_gust = row['max_morning_gust'] if pd.notna(row['max_morning_gust']) else 0
            katabatic = int(row['strong_wind_events']) if pd.notna(row['strong_wind_events']) else 0
            strongest = row['strongest_wind_event'] if pd.notna(row['strongest_wind_event']) else 0
            
            print(f"{date} |   {morning_recs:3d}   |   {avg_wind:4.1f}   |   {max_wind:4.1f}   |   {max_gust:4.1f}   |    {katabatic:2d}     |    {strongest:4.1f}")
        
        print()
        
        # Show June 29th details specifically
        print("🔍 Detailed Analysis for June 29th (your best wind day):")
        print("=" * 60)
        
        with db._get_connection() as conn:
            june_29_data = pd.read_sql_query('''
                SELECT 
                    time,
                    datetime_local,
                    ROUND(wind_speed, 1) as wind_speed,
                    ROUND(wind_gust, 1) as wind_gust,
                    ROUND(wind_direction, 0) as wind_direction,
                    is_morning_hours,
                    is_strong_wind_event
                FROM wind_data 
                WHERE date = '2025-06-29' 
                AND is_morning_hours = 1
                AND wind_speed IS NOT NULL
                ORDER BY datetime_local
            ''', conn)
        
        if june_29_data.empty:
            print("❌ No June 29th morning data found")
        else:
            print("Time    | Wind Speed | Wind Gust | Direction | Morning | Strong Wind")
            print("        |   (mph)    |   (mph)   |    (°)    |  Hours  |    Event")
            print("-" * 60)
            
            for _, row in june_29_data.iterrows():
                time = row['time']
                wind_speed = row['wind_speed']
                wind_gust = row['wind_gust']
                direction = int(row['wind_direction']) if pd.notna(row['wind_direction']) else 0
                morning = "YES" if row['is_morning_hours'] else "NO"
                strong_wind = "YES" if row['is_strong_wind_event'] else "NO"
                
                # Highlight strong wind events
                marker = "🌪️ " if row['is_strong_wind_event'] else "   "
                print(f"{marker}{time} |   {wind_speed:6.1f}   |   {wind_gust:6.1f}  |   {direction:3d}°   |   {morning}   |   {strong_wind}")
        
        print()
        
        # Show all strong wind events detected
        print("🌪️ All Detected Strong Wind Events:")
        print("=" * 60)
        
        with db._get_connection() as conn:
            strong_wind_events = pd.read_sql_query('''
                SELECT 
                    date,
                    time,
                    datetime_local,
                    ROUND(wind_speed, 1) as wind_speed,
                    ROUND(wind_gust, 1) as wind_gust,
                    ROUND(wind_direction, 0) as wind_direction
                FROM wind_data 
                WHERE is_strong_wind_event = 1
                ORDER BY datetime_local
            ''', conn)
        
        if strong_wind_events.empty:
            print("❌ No strong wind events detected")
        else:
            print(f"Found {len(strong_wind_events)} strong wind events:")
            print()
            print("Date       | Time  | Wind Speed | Wind Gust | Direction")
            print("           |       |   (mph)    |   (mph)   |    (°)")
            print("-" * 50)
            
            for _, event in strong_wind_events.iterrows():
                date = event['date']
                time = event['time']
                wind_speed = event['wind_speed']
                wind_gust = event['wind_gust']
                direction = int(event['wind_direction']) if pd.notna(event['wind_direction']) else 0
                
                print(f"{date} | {time} |   {wind_speed:6.1f}   |   {wind_gust:6.1f}  |   {direction:3d}°")
        
        print()
        print("💡 Key Points:")
        print("   • Strong wind events require SUSTAINED wind speed >15mph (not just gusts)")
        print("   • Only measurements between 6:00-7:59am Morrison time count")
        print("   • Each 5-minute measurement is evaluated independently")
        print("   • Wind gusts don't count - only sustained wind speed matters")
        
    except Exception as e:
        print(f"❌ Analysis failed: {e}")
        import traceback
        traceback.print_exc()

def export_data_for_sharing():
    """Export data in a format easy to share via text"""
    print("\n📤 Exporting data for sharing...")
    
    try:
        from database import WindDatabase
        
        db = WindDatabase()
        
        # Export morning hours data to CSV text format
        with db._get_connection() as conn:
            morning_data = pd.read_sql_query('''
                SELECT 
                    date,
                    time,
                    ROUND(wind_speed, 1) as wind_speed,
                    ROUND(wind_gust, 1) as wind_gust,
                    ROUND(wind_direction, 0) as wind_direction,
                    is_strong_wind_event
                FROM wind_data 
                WHERE is_morning_hours = 1
                AND wind_speed IS NOT NULL
                ORDER BY date DESC, time
            ''', conn)
        
        if not morning_data.empty:
            # Save to file
            filename = "morning_wind_data.csv"
            morning_data.to_csv(filename, index=False)
            print(f"✅ Exported {len(morning_data)} morning records to {filename}")
            
            # Also create a summary for easy sharing
            summary_text = []
            summary_text.append("Katabatic Wind Analysis Summary")
            summary_text.append("=" * 40)
            summary_text.append("")
            
            for date in morning_data['date'].unique():
                day_data = morning_data[morning_data['date'] == date]
                max_wind = day_data['wind_speed'].max()
                avg_wind = day_data['wind_speed'].mean()
                katabatic_count = day_data['is_strong_wind_event'].sum()
                
                summary_text.append(f"{date}: Max={max_wind:.1f}mph, Avg={avg_wind:.1f}mph, Events={katabatic_count}")
            
            with open("wind_summary.txt", "w") as f:
                f.write("\n".join(summary_text))
            
            print(f"✅ Created wind_summary.txt for easy sharing")
            print(f"✅ You can now share these files or copy/paste the data above")
        
    except Exception as e:
        print(f"❌ Export failed: {e}")

def main():
    """Main function"""
    analyze_strong_wind_events()
    export_data_for_sharing()

if __name__ == "__main__":
    main()
