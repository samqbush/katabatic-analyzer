#!/usr/bin/env python3
"""
Chart Testing Script - Debug dashboard visualization issues
"""
import sys
import os
import pandas as pd

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_chart_data():
    """Test what data the charts are actually receiving"""
    
    from database import WindDatabase
    from timezone_utils import get_morrison_now, get_date_string
    from datetime import timedelta
    
    print("🔍 Chart Data Testing")
    print("=" * 50)
    
    db = WindDatabase()
    
    # Test the exact same date range logic as the dashboard
    end_date = get_date_string(get_morrison_now())  # Fixed: include today
    start_date = get_date_string(get_morrison_now() - timedelta(days=14))
    
    print(f"Dashboard date range: {start_date} to {end_date}")
    
    # Get the same data the dashboard charts use
    df = db.get_wind_data(start_date, end_date, morning_only=True)
    
    print(f"Total morning records found: {len(df)}")
    
    if not df.empty:
        print("\n📊 Data by date:")
        daily_summary = df.groupby('date').agg({
            'wind_speed': ['count', 'max', 'mean'],
            'is_strong_wind_event': 'sum'
        }).round(1)
        
        daily_summary.columns = ['count', 'max_wind', 'avg_wind', 'strong_wind_events']
        
        print("Date       | Count | Max   | Avg   | Events")
        print("-" * 40)
        for date, row in daily_summary.iterrows():
            count = int(row['count'])
            max_wind = row['max_wind']
            avg_wind = row['avg_wind']
            events = int(row['strong_wind_events'])
            
            # Highlight issue days
            marker = "🌪️" if max_wind >= 20 else "💨" if max_wind >= 15 else "  "
            print(f"{marker} {date} |  {count:2d}   | {max_wind:4.1f} | {avg_wind:4.1f} |   {events:2d}")
        
        print(f"\n🔍 June 29th specific data:")
        june_29_data = df[df['date'] == '2025-06-29']
        if not june_29_data.empty:
            print(f"June 29th records: {len(june_29_data)}")
            print(f"Max wind: {june_29_data['wind_speed'].max():.1f} mph")
            print(f"Strong wind events: {june_29_data['is_strong_wind_event'].sum()}")
            
            print("\nJune 29th timeline:")
            for _, row in june_29_data.iterrows():
                marker = "🌪️" if row['is_strong_wind_event'] else "  "
                print(f"{marker} {row['time']} - {row['wind_speed']:.1f} mph")
        else:
            print("❌ No June 29th data found in chart date range!")
    
    else:
        print("❌ No morning data found for chart date range")
        
        # Check if data exists outside the date range
        all_data_summary = db.get_data_summary()
        print(f"\nTotal records in database: {all_data_summary['total_records']}")
        print(f"Date range in database: {all_data_summary['date_range']}")

def main():
    """Main function"""
    test_chart_data()

if __name__ == "__main__":
    main()
