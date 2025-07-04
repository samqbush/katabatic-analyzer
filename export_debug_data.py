#!/usr/bin/env python3
"""
Debug Data Export Tool
Exports comprehensive data for analysis and debugging support
"""
import json
import csv
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from config import DATABASE_CONFIG, ANALYSIS_CONFIG, TIMEZONE_CONFIG
from timezone_utils import get_morrison_now, get_date_string
from database import WindDatabase
from analyzer import WindAnalyzer

def export_debug_data(output_dir=None, days_back=14):
    """
    Export comprehensive debug data including:
    - All raw wind measurements
    - Daily summaries
    - Strong wind events
    - System configuration
    - Data quality metrics
    
    Args:
        output_dir (str): Output directory path (default: ./debug_exports)
        days_back (int): Number of days of data to export (default: 14)
    """
    if output_dir is None:
        output_dir = "./debug_exports"
    
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    # Create timestamp for this export
    export_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    export_prefix = f"debug_export_{export_timestamp}"
    
    print(f"🔧 Exporting debug data to {output_path}")
    print(f"📅 Including last {days_back} days of data")
    
    # Initialize database and analyzer
    db = WindDatabase()
    analyzer = WindAnalyzer()
    
    # Calculate date range
    end_date = get_morrison_now().date()
    start_date = end_date - timedelta(days=days_back)
    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')
    
    # 1. Export system configuration
    config_data = {
        'export_info': {
            'timestamp': export_timestamp,
            'days_back': days_back,
            'start_date': start_date_str,
            'end_date': end_date_str,
            'morrison_time_now': get_morrison_now().isoformat()
        },
        'analysis_config': ANALYSIS_CONFIG,
        'timezone_config': TIMEZONE_CONFIG,
        'database_config': {k: v for k, v in DATABASE_CONFIG.items() if k != 'path'}
    }
    
    config_file = output_path / f"{export_prefix}_config.json"
    with open(config_file, 'w') as f:
        json.dump(config_data, f, indent=2, default=str)
    print(f"✅ Config exported: {config_file}")
    
    # 2. Export all raw wind measurements
    all_data = db.get_wind_data(start_date_str, end_date_str)
    
    raw_data_file = output_path / f"{export_prefix}_raw_measurements.csv"
    if all_data:
        with open(raw_data_file, 'w', newline='') as f:
            if all_data:
                writer = csv.DictWriter(f, fieldnames=all_data[0].keys())
                writer.writeheader()
                writer.writerows(all_data)
        print(f"✅ Raw data exported: {raw_data_file} ({len(all_data)} records)")
    else:
        print("⚠️  No raw data found for date range")
    
    # 3. Export morning hours data only
    morning_data = [record for record in all_data if record.get('is_morning_hours')]
    morning_data_file = output_path / f"{export_prefix}_morning_hours.csv"
    if morning_data:
        with open(morning_data_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=morning_data[0].keys())
            writer.writeheader()
            writer.writerows(morning_data)
        print(f"✅ Morning data exported: {morning_data_file} ({len(morning_data)} records)")
    else:
        print("⚠️  No morning hours data found")
    
    # 4. Export strong wind events only
    strong_wind_data = [record for record in all_data if record.get('is_strong_wind_event')]
    strong_wind_file = output_path / f"{export_prefix}_strong_wind_events.csv"
    if strong_wind_data:
        with open(strong_wind_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=strong_wind_data[0].keys())
            writer.writeheader()
            writer.writerows(strong_wind_data)
        print(f"✅ Strong wind events exported: {strong_wind_file} ({len(strong_wind_data)} records)")
    else:
        print("⚠️  No strong wind events found")
    
    # 5. Export daily summaries
    daily_summaries = analyzer.get_daily_morning_summary(start_date_str, end_date_str)
    daily_summary_file = output_path / f"{export_prefix}_daily_summaries.csv"
    if daily_summaries:
        with open(daily_summary_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=daily_summaries[0].keys())
            writer.writeheader()
            writer.writerows(daily_summaries)
        print(f"✅ Daily summaries exported: {daily_summary_file} ({len(daily_summaries)} days)")
    else:
        print("⚠️  No daily summaries available")
    
    # 6. Export data quality metrics
    quality_metrics = []
    
    # Check for data gaps
    current_date = start_date
    while current_date <= end_date:
        date_str = current_date.strftime('%Y-%m-%d')
        day_data = [r for r in all_data if r.get('date') == date_str]
        morning_day_data = [r for r in day_data if r.get('is_morning_hours')]
        
        quality_metrics.append({
            'date': date_str,
            'total_measurements': len(day_data),
            'morning_measurements': len(morning_day_data),
            'has_data': len(day_data) > 0,
            'has_morning_data': len(morning_day_data) > 0,
            'strong_wind_events': len([r for r in day_data if r.get('is_strong_wind_event')])
        })
        current_date += timedelta(days=1)
    
    quality_file = output_path / f"{export_prefix}_data_quality.csv"
    with open(quality_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=quality_metrics[0].keys())
        writer.writeheader()
        writer.writerows(quality_metrics)
    print(f"✅ Data quality metrics exported: {quality_file}")
    
    # 7. Export database schema and statistics
    db_stats = {}
    with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
        cursor = conn.cursor()
        
        # Get table schema
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='wind_data'")
        schema = cursor.fetchone()
        db_stats['table_schema'] = schema[0] if schema else "No table found"
        
        # Get total record count
        cursor.execute("SELECT COUNT(*) FROM wind_data")
        db_stats['total_records'] = cursor.fetchone()[0]
        
        # Get date range in database
        cursor.execute("SELECT MIN(date), MAX(date) FROM wind_data")
        date_range = cursor.fetchone()
        db_stats['date_range'] = {
            'earliest': date_range[0],
            'latest': date_range[1]
        }
        
        # Get morning hours statistics
        cursor.execute("SELECT COUNT(*) FROM wind_data WHERE is_morning_hours = 1")
        db_stats['morning_records'] = cursor.fetchone()[0]
        
        # Get strong wind event statistics
        cursor.execute("SELECT COUNT(*) FROM wind_data WHERE is_strong_wind_event = 1")
        db_stats['strong_wind_records'] = cursor.fetchone()[0]
    
    db_stats_file = output_path / f"{export_prefix}_database_stats.json"
    with open(db_stats_file, 'w') as f:
        json.dump(db_stats, f, indent=2)
    print(f"✅ Database stats exported: {db_stats_file}")
    
    # 8. Create summary report
    summary_report = {
        'export_summary': {
            'timestamp': export_timestamp,
            'date_range': f"{start_date_str} to {end_date_str}",
            'days_analyzed': days_back,
            'files_created': [
                f"{export_prefix}_config.json",
                f"{export_prefix}_raw_measurements.csv",
                f"{export_prefix}_morning_hours.csv", 
                f"{export_prefix}_strong_wind_events.csv",
                f"{export_prefix}_daily_summaries.csv",
                f"{export_prefix}_data_quality.csv",
                f"{export_prefix}_database_stats.json",
                f"{export_prefix}_summary.json"
            ]
        },
        'data_counts': {
            'total_measurements': len(all_data),
            'morning_measurements': len(morning_data),
            'strong_wind_events': len(strong_wind_data),
            'daily_summaries': len(daily_summaries) if daily_summaries else 0,
            'days_with_data': len([m for m in quality_metrics if m['has_data']]),
            'days_with_morning_data': len([m for m in quality_metrics if m['has_morning_data']])
        },
        'analysis_settings': {
            'wind_threshold': ANALYSIS_CONFIG['wind_threshold_mph'],
            'morning_hours': f"{ANALYSIS_CONFIG['morning_start_hour']}:00-{ANALYSIS_CONFIG['morning_end_hour']}:00",
            'timezone': TIMEZONE_CONFIG['morrison_tz']
        }
    }
    
    summary_file = output_path / f"{export_prefix}_summary.json"
    with open(summary_file, 'w') as f:
        json.dump(summary_report, f, indent=2)
    print(f"✅ Summary report exported: {summary_file}")
    
    print(f"\n🎉 Debug export complete!")
    print(f"📁 All files saved to: {output_path}")
    print(f"📊 Data summary:")
    print(f"   • Total measurements: {len(all_data)}")
    print(f"   • Morning measurements: {len(morning_data)}")
    print(f"   • Strong wind events: {len(strong_wind_data)}")
    print(f"   • Days with data: {len([m for m in quality_metrics if m['has_data']])}/{days_back}")
    
    return output_path, export_prefix

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Export comprehensive debug data")
    parser.add_argument("--output-dir", "-o", help="Output directory (default: ./debug_exports)")
    parser.add_argument("--days", "-d", type=int, default=14, help="Number of days to export (default: 14)")
    
    args = parser.parse_args()
    
    try:
        export_debug_data(args.output_dir, args.days)
    except Exception as e:
        print(f"❌ Export failed: {e}")
        raise
