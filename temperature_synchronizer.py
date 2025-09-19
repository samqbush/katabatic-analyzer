#!/usr/bin/env python3
"""
Temperature Data Synchronizer

Aligns Morrison and Evergreen temperature readings to enable proper elevation
differential calculations for katabatic wind analysis.
"""

import sqlite3
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TemperatureSynchronizer:
    """Synchronizes temperature data between elevations for differential analysis"""
    
    def __init__(self, db_path: str = './data/wind_data.db'):
        self.db_path = db_path
        
    def analyze_temperature_availability(self) -> Dict:
        """Analyze temperature data availability by location and identify sync issues"""
        
        with sqlite3.connect(self.db_path) as conn:
            # Get temperature data availability by location and date
            query = '''
                SELECT 
                    date(datetime) as date,
                    location_key,
                    COUNT(*) as readings_per_day,
                    COUNT(CASE WHEN temp_c IS NOT NULL THEN 1 END) as temp_readings,
                    MIN(temp_c) as min_temp,
                    MAX(temp_c) as max_temp,
                    AVG(temp_c) as avg_temp,
                    MIN(datetime) as first_reading,
                    MAX(datetime) as last_reading
                FROM weather_data 
                WHERE temp_c IS NOT NULL
                AND date(datetime) >= '2025-08-01'
                GROUP BY date(datetime), location_key
                ORDER BY date DESC, location_key
            '''
            
            df = pd.read_sql_query(query, conn)
        
        if df.empty:
            return {'error': 'No temperature data found'}
        
        # Analyze synchronization by checking which dates have both locations
        sync_analysis = df.pivot_table(
            index='date', 
            columns='location_key', 
            values='temp_readings',
            fill_value=0
        )
        
        # Count synchronized days
        locations = sync_analysis.columns.tolist()
        total_days = len(sync_analysis)
        
        if len(locations) >= 2:
            synchronized_days = (sync_analysis[locations[0]] > 0) & (sync_analysis[locations[1]] > 0)
            sync_count = synchronized_days.sum()
        else:
            sync_count = 0
            synchronized_days = pd.Series([False] * total_days)
        
        results = {
            'total_days_analyzed': total_days,
            'locations_found': locations,
            'synchronized_days': int(sync_count),
            'synchronization_rate': (sync_count / total_days * 100) if total_days > 0 else 0,
            'location_stats': {},
            'sync_gaps': [],
            'recent_sync_status': {}
        }
        
        # Per-location statistics
        for location in locations:
            location_data = df[df['location_key'] == location]
            results['location_stats'][location] = {
                'total_days': len(location_data),
                'total_readings': location_data['temp_readings'].sum(),
                'avg_readings_per_day': location_data['temp_readings'].mean(),
                'temperature_range': f"{location_data['min_temp'].min():.1f} to {location_data['max_temp'].max():.1f}°C",
                'avg_daily_range': (location_data['max_temp'] - location_data['min_temp']).mean()
            }
        
        # Identify synchronization gaps
        if len(locations) >= 2:
            unsync_days = sync_analysis[~synchronized_days]
            for date in unsync_days.index:
                gap_info = {
                    'date': date,
                    'missing_locations': [loc for loc in locations if sync_analysis.loc[date, loc] == 0]
                }
                results['sync_gaps'].append(gap_info)
        
        # Recent synchronization status (last 7 days)
        recent_data = df[df['date'] >= (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')]
        if not recent_data.empty:
            recent_sync = recent_data.pivot_table(
                index='date',
                columns='location_key', 
                values='temp_readings',
                fill_value=0
            )
            
            for date in recent_sync.index:
                results['recent_sync_status'][date] = {
                    loc: int(recent_sync.loc[date, loc]) > 0 
                    for loc in recent_sync.columns
                }
        
        return results
    
    def create_synchronized_temperature_pairs(self, target_date: str = None) -> pd.DataFrame:
        """Create synchronized temperature reading pairs between elevations"""
        
        with sqlite3.connect(self.db_path) as conn:
            date_filter = f"AND date(datetime) = '{target_date}'" if target_date else ""
            
            query = f'''
                SELECT 
                    datetime,
                    location_key,
                    temp_c,
                    humidity,
                    pressure_mb
                FROM weather_data 
                WHERE temp_c IS NOT NULL
                {date_filter}
                ORDER BY datetime, location_key
            '''
            
            df = pd.read_sql_query(query, conn)
        
        if df.empty:
            return pd.DataFrame()
        
        # Convert datetime to pandas datetime for easier manipulation
        df['datetime'] = pd.to_datetime(df['datetime'])
        df['hour'] = df['datetime'].dt.hour
        df['date'] = df['datetime'].dt.date
        
        # Pivot to get locations as columns
        temp_pivot = df.pivot_table(
            index=['date', 'hour'],
            columns='location_key',
            values='temp_c',
            aggfunc='mean'  # Average if multiple readings per hour
        ).reset_index()
        
        # Only keep rows where we have data for both locations
        location_cols = [col for col in temp_pivot.columns if col not in ['date', 'hour']]
        if len(location_cols) >= 2:
            # Remove rows with missing data
            temp_pivot = temp_pivot.dropna(subset=location_cols)
            
            # Calculate elevation differential (Morrison - Evergreen typically)
            if 'morrison_area' in location_cols and 'evergreen_area' in location_cols:
                temp_pivot['elevation_temp_diff'] = temp_pivot['morrison_area'] - temp_pivot['evergreen_area']
                temp_pivot['abs_elevation_diff'] = temp_pivot['elevation_temp_diff'].abs()
        
        return temp_pivot
    
    def calculate_overnight_cooling_metrics(self, date: str) -> Dict:
        """Calculate enhanced overnight cooling metrics for a specific date"""
        
        sync_data = self.create_synchronized_temperature_pairs(date)
        
        if sync_data.empty:
            return {'error': f'No synchronized temperature data for {date}'}
        
        # Focus on overnight period (sunset to sunrise - roughly 18:00 to 06:00)
        overnight_hours = [18, 19, 20, 21, 22, 23, 0, 1, 2, 3, 4, 5, 6]
        overnight_data = sync_data[sync_data['hour'].isin(overnight_hours)]
        
        if overnight_data.empty:
            return {'error': f'No overnight temperature data for {date}'}
        
        results = {
            'date': date,
            'total_synchronized_hours': len(sync_data),
            'overnight_synchronized_hours': len(overnight_data),
            'elevation_metrics': {}
        }
        
        # Calculate metrics for each location
        location_cols = [col for col in overnight_data.columns if col not in ['date', 'hour', 'elevation_temp_diff', 'abs_elevation_diff']]
        
        for location in location_cols:
            temps = overnight_data[location].dropna()
            if len(temps) >= 2:
                max_temp = temps.max()
                min_temp = temps.min()
                
                # Calculate cooling efficiency (total overnight drop)
                cooling_efficiency = max_temp - min_temp
                
                # Calculate cooling rate (degrees per hour)
                if len(temps) > 1:
                    time_span = len(temps) - 1  # Hours between first and last reading
                    cooling_rate = cooling_efficiency / time_span if time_span > 0 else 0
                else:
                    cooling_rate = 0
                
                # Temperature stability (inverse of standard deviation)
                temp_stability = 1 / (temps.std() + 0.1)  # Add small value to avoid division by zero
                
                results['elevation_metrics'][location] = {
                    'max_temp': round(max_temp, 2),
                    'min_temp': round(min_temp, 2),
                    'cooling_efficiency': round(cooling_efficiency, 2),
                    'cooling_rate_per_hour': round(cooling_rate, 3),
                    'temperature_stability': round(temp_stability, 3),
                    'readings_count': len(temps)
                }
        
        # Calculate elevation differential metrics
        if 'elevation_temp_diff' in overnight_data.columns:
            elevation_diffs = overnight_data['elevation_temp_diff'].dropna()
            if len(elevation_diffs) > 0:
                results['elevation_differential'] = {
                    'mean_diff': round(elevation_diffs.mean(), 2),
                    'max_diff': round(elevation_diffs.max(), 2),
                    'min_diff': round(elevation_diffs.min(), 2),
                    'diff_variability': round(elevation_diffs.std(), 3),
                    'inversion_hours': int((elevation_diffs < 0).sum()),  # Hours when elevation is colder than valley
                    'normal_gradient_hours': int((elevation_diffs > 0).sum())
                }
        
        return results
    
    def identify_temperature_data_gaps(self, days: int = 30) -> List[Dict]:
        """Identify gaps in temperature data that need filling"""
        
        with sqlite3.connect(self.db_path) as conn:
            query = '''
                SELECT 
                    date(datetime) as date,
                    location_key,
                    COUNT(*) as readings,
                    COUNT(CASE WHEN temp_c IS NOT NULL THEN 1 END) as temp_readings
                FROM weather_data 
                WHERE datetime >= date('now', '-{} days')
                GROUP BY date(datetime), location_key
                ORDER BY date DESC, location_key
            '''.format(days)
            
            df = pd.read_sql_query(query, conn)
        
        gaps = []
        
        if not df.empty:
            # Check for missing dates or locations
            date_range = pd.date_range(
                start=df['date'].min(),
                end=df['date'].max(),
                freq='D'
            )
            
            locations = df['location_key'].unique()
            
            for date in date_range:
                date_str = date.strftime('%Y-%m-%d')
                day_data = df[df['date'] == date_str]
                
                for location in locations:
                    location_data = day_data[day_data['location_key'] == location]
                    
                    if location_data.empty:
                        gaps.append({
                            'date': date_str,
                            'location': location,
                            'issue': 'completely_missing',
                            'severity': 'high'
                        })
                    elif location_data['temp_readings'].iloc[0] == 0:
                        gaps.append({
                            'date': date_str,
                            'location': location,
                            'issue': 'no_temperature_data',
                            'readings': location_data['readings'].iloc[0],
                            'severity': 'medium'
                        })
                    elif location_data['temp_readings'].iloc[0] < 4:  # Less than 4 temp readings per day
                        gaps.append({
                            'date': date_str,
                            'location': location,
                            'issue': 'sparse_temperature_data',
                            'temp_readings': location_data['temp_readings'].iloc[0],
                            'severity': 'low'
                        })
        
        return gaps
    
    def generate_synchronization_report(self) -> Dict:
        """Generate comprehensive temperature synchronization report"""
        
        print("📊 Temperature Data Synchronization Analysis")
        print("=" * 50)
        
        # 1. Availability analysis
        availability = self.analyze_temperature_availability()
        
        if 'error' in availability:
            return availability
        
        print(f"📈 Data Availability:")
        print(f"  Total days analyzed: {availability['total_days_analyzed']}")
        print(f"  Locations found: {', '.join(availability['locations_found'])}")
        print(f"  Synchronized days: {availability['synchronized_days']}")
        print(f"  Synchronization rate: {availability['synchronization_rate']:.1f}%")
        
        print(f"\n📍 Location Statistics:")
        for location, stats in availability['location_stats'].items():
            print(f"  {location.upper()}:")
            print(f"    Days with data: {stats['total_days']}")
            print(f"    Total readings: {stats['total_readings']}")
            print(f"    Avg readings/day: {stats['avg_readings_per_day']:.1f}")
            print(f"    Temperature range: {stats['temperature_range']}")
            print(f"    Avg daily range: {stats['avg_daily_range']:.1f}°C")
        
        # 2. Recent sync status
        if availability['recent_sync_status']:
            print(f"\n📅 Recent Synchronization Status (last 7 days):")
            for date, status in availability['recent_sync_status'].items():
                status_str = ", ".join([f"{loc}: {'✅' if synced else '❌'}" for loc, synced in status.items()])
                print(f"  {date}: {status_str}")
        
        # 3. Data gaps
        gaps = self.identify_temperature_data_gaps(30)
        
        if gaps:
            print(f"\n⚠️ Temperature Data Gaps (last 30 days): {len(gaps)} issues found")
            
            gap_summary = {}
            for gap in gaps:
                severity = gap['severity']
                if severity not in gap_summary:
                    gap_summary[severity] = 0
                gap_summary[severity] += 1
            
            for severity, count in gap_summary.items():
                print(f"  {severity.upper()}: {count} gaps")
        
        # 4. Test overnight cooling calculation
        print(f"\n🌡️ Testing Overnight Cooling Analysis:")
        recent_date = availability['recent_sync_status']
        if recent_date:
            test_date = list(recent_date.keys())[-1]  # Most recent date
            cooling_results = self.calculate_overnight_cooling_metrics(test_date)
            
            if 'error' not in cooling_results:
                print(f"  Test date: {test_date}")
                print(f"  Synchronized hours: {cooling_results['overnight_synchronized_hours']}")
                
                if 'elevation_metrics' in cooling_results:
                    for location, metrics in cooling_results['elevation_metrics'].items():
                        print(f"  {location.upper()}:")
                        print(f"    Cooling efficiency: {metrics['cooling_efficiency']}°C")
                        print(f"    Cooling rate: {metrics['cooling_rate_per_hour']}°C/hr")
                
                if 'elevation_differential' in cooling_results:
                    diff = cooling_results['elevation_differential']
                    print(f"  ELEVATION DIFFERENTIAL:")
                    print(f"    Mean difference: {diff['mean_diff']}°C")
                    print(f"    Inversion hours: {diff['inversion_hours']}")
            else:
                print(f"  ❌ {cooling_results['error']}")
        
        return {
            'availability': availability,
            'gaps': gaps,
            'status': 'complete'
        }

def main():
    """Run temperature synchronization analysis"""
    
    synchronizer = TemperatureSynchronizer()
    report = synchronizer.generate_synchronization_report()
    
    print(f"\n✅ Temperature synchronization analysis complete!")
    
    # Recommendations based on findings
    if 'availability' in report:
        sync_rate = report['availability']['synchronization_rate']
        
        print(f"\n💡 Recommendations:")
        
        if sync_rate < 50:
            print("  🚨 CRITICAL: Low synchronization rate - implement data gap filling")
            print("  1. Add temporal interpolation for missing readings")
            print("  2. Consider using single-station analysis as fallback")
            print("  3. Investigate data collection schedule differences")
        elif sync_rate < 80:
            print("  ⚠️ MODERATE: Improve data synchronization")
            print("  1. Implement light interpolation for minor gaps")
            print("  2. Add data quality validation")
        else:
            print("  ✅ GOOD: Synchronization rate acceptable for analysis")
            print("  1. Proceed with enhanced temperature differential calculations")
            print("  2. Focus on calculation methodology improvements")

if __name__ == "__main__":
    main()