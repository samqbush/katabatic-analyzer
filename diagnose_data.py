#!/usr/bin/env python3
"""
Diagnostic script to investigate timezone and katabatic detection issues
"""
import sys
import os
from datetime import datetime
import pandas as pd

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def diagnose_data():
    """Diagnose potential issues with timezone and katabatic detection"""
    print("🔍 Katabatic Detection Diagnostic")
    print("=" * 50)
    
    try:
        from database import WindDatabase
        from timezone_utils import get_morrison_now
        from config import ANALYSIS_CONFIG
        
        db = WindDatabase()
        
        # Get data summary
        summary = db.get_data_summary()
        print(f"📊 Total Records: {summary['total_records']}")
        print(f"📅 Date Range: {summary['date_range']}")
        print(f"🌪️  Katabatic Events: {summary['katabatic_events']}")
        print()
        
        if summary['total_records'] == 0:
            print("❌ No data found. Please collect some data first.")
            return
        
        # Get sample data to examine
        print("🔍 Examining recent data...")
        with db._get_connection() as conn:
            # Get all records from last few days
            sample_df = pd.read_sql_query('''
                SELECT datetime_local, datetime_utc, date, time, wind_speed, wind_gust,
                       is_morning_hours, is_katabatic_event, temperature
                FROM wind_data 
                ORDER BY datetime_local DESC 
                LIMIT 50
            ''', conn)
        
        if sample_df.empty:
            print("❌ No data records found")
            return
        
        print(f"📋 Sample of {len(sample_df)} most recent records:")
        print(sample_df[['datetime_local', 'wind_speed', 'is_morning_hours', 'is_katabatic_event']].head(10))
        print()
        
        # Check timezone conversion
        print("🕐 Timezone Analysis:")
        sample_dt = sample_df.iloc[0]['datetime_local']
        print(f"Sample datetime_local: {sample_dt}")
        
        # Parse and check if it's in Morrison timezone
        try:
            dt = datetime.fromisoformat(sample_dt.replace('Z', '+00:00'))
            print(f"Parsed datetime: {dt}")
            print(f"Hour: {dt.hour}, Minute: {dt.minute}")
            
            # Check if this would be morning hours
            is_morning = 6 <= dt.hour < 8
            print(f"Would be morning hours (6-8am): {is_morning}")
        except Exception as e:
            print(f"❌ Error parsing datetime: {e}")
        print()
        
        # Check morning hours data
        print("🌅 Morning Hours Analysis:")
        with db._get_connection() as conn:
            morning_df = pd.read_sql_query('''
                SELECT date, COUNT(*) as total_records,
                       COUNT(CASE WHEN is_morning_hours = 1 THEN 1 END) as morning_records,
                       MAX(CASE WHEN is_morning_hours = 1 THEN wind_speed END) as max_morning_wind,
                       AVG(CASE WHEN is_morning_hours = 1 THEN wind_speed END) as avg_morning_wind
                FROM wind_data 
                GROUP BY date 
                ORDER BY date DESC
            ''', conn)
        
        print("Daily morning hours breakdown:")
        print(morning_df)
        print()
        
        # Check wind speed distribution
        print("💨 Wind Speed Analysis:")
        with db._get_connection() as conn:
            wind_df = pd.read_sql_query('''
                SELECT 
                    MIN(wind_speed) as min_wind,
                    MAX(wind_speed) as max_wind,
                    AVG(wind_speed) as avg_wind,
                    COUNT(CASE WHEN wind_speed > 15 THEN 1 END) as over_15mph,
                    COUNT(CASE WHEN wind_speed > 15 AND is_morning_hours = 1 THEN 1 END) as morning_over_15mph
                FROM wind_data 
                WHERE wind_speed IS NOT NULL
            ''', conn)
        
        print(wind_df)
        print()
        
        # Check for potential issues
        print("🚨 Potential Issues:")
        
        # Issue 1: No morning hours flagged
        total_morning = morning_df['morning_records'].sum() if not morning_df.empty else 0
        if total_morning == 0:
            print("❌ No records flagged as morning hours - possible timezone issue")
        else:
            print(f"✅ {total_morning} records flagged as morning hours")
        
        # Issue 2: Wind speed units
        max_wind = wind_df.iloc[0]['max_wind'] if not wind_df.empty else 0
        if max_wind > 200:
            print("❌ Wind speeds seem too high - possible unit conversion issue")
        elif max_wind < 5:
            print("❌ Wind speeds seem too low - possible unit conversion issue")
        else:
            print(f"✅ Wind speeds in reasonable range (max: {max_wind:.1f} mph)")
        
        # Issue 3: Katabatic threshold
        morning_over_15 = wind_df.iloc[0]['morning_over_15mph'] if not wind_df.empty else 0
        if morning_over_15 > 0:
            print(f"❌ Found {morning_over_15} morning records > 15mph but no katabatic events - detection logic issue")
        else:
            print("ℹ️  No morning wind speeds over 15mph found")
        
        # Show current configuration
        print(f"\n⚙️  Current Configuration:")
        print(f"Katabatic threshold: {ANALYSIS_CONFIG['katabatic_threshold_mph']} mph")
        print(f"Morning hours: {ANALYSIS_CONFIG['morning_start_hour']}:00 - {ANALYSIS_CONFIG['morning_end_hour']}:00")
        
        # Show Morrison time for reference
        now = get_morrison_now()
        print(f"Current Morrison time: {now}")
        
    except Exception as e:
        print(f"❌ Diagnostic failed: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Main function"""
    diagnose_data()

if __name__ == "__main__":
    main()
