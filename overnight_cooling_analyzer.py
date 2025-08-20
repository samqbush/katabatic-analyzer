#!/usr/bin/env python3
"""
Overnight Cooling Analyzer
Tracks temperature evolution from 11pm to 6am for katabatic wind prediction enhancement
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from config import DATABASE_PATH
import pandas as pd

# Set up logging
logger = logging.getLogger(__name__)

class OvernightCoolingAnalyzer:
    """Analyzes overnight temperature evolution for enhanced katabatic predictions"""
    
    def __init__(self):
        self.db_path = DATABASE_PATH
    
    def calculate_cooling_evolution(self, start_date: str, location_pair: Tuple[str, str] = ('morrison', 'evergreen')) -> List[Dict]:
        """
        Track temperature differential evolution from 11pm to 6am next day
        
        Args:
            start_date (str): Date in YYYY-MM-DD format (the day evening starts at 11pm)
            location_pair (tuple): Tuple of location keys (valley, mountain)
            
        Returns:
            List[Dict]: Hourly evolution data from 11pm to 6am
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Define overnight hours: 23 (11pm) through 6 (6am next day)
        overnight_hours = [23, 0, 1, 2, 3, 4, 5, 6]
        
        evolution_data = []
        valley_location, mountain_location = location_pair
        
        for hour in overnight_hours:
            # Determine which date to use (same day for 23, next day for 0-6)
            if hour == 23:
                query_date = start_date
            else:
                next_day = datetime.strptime(start_date, '%Y-%m-%d') + timedelta(days=1)
                query_date = next_day.strftime('%Y-%m-%d')
            
            # Get temperature data for both locations at this hour
            cursor.execute("""
                SELECT 
                    location_key,
                    temp_c,
                    pressure_mb,
                    datetime
                FROM weather_data 
                WHERE DATE(datetime) = ? AND strftime('%H', datetime) = ?
                AND location_key IN (?, ?)
                ORDER BY datetime DESC
                LIMIT 2
            """, (query_date, f"{hour:02d}", valley_location, mountain_location))
            
            data = cursor.fetchall()
            
            if len(data) == 2:
                # Organize data by location
                locations = {}
                for location_key, temp, pressure, dt in data:
                    locations[location_key] = {'temp': temp, 'pressure': pressure, 'datetime': dt}
                
                if valley_location in locations and mountain_location in locations:
                    valley_temp = locations[valley_location]['temp']
                    mountain_temp = locations[mountain_location]['temp']
                    temp_differential = mountain_temp - valley_temp  # Negative means inversion
                    
                    evolution_data.append({
                        'date': start_date,
                        'hour': hour,
                        'query_date': query_date,
                        'morrison_temp': valley_temp,
                        'evergreen_temp': mountain_temp,
                        'temp_differential': temp_differential,
                        'cooling_rate_per_hour': None,  # Will be calculated later
                        'cumulative_cooling': None,     # Will be calculated later
                        'is_peak_differential': False,  # Will be set later
                        'datetime': locations[valley_location]['datetime']
                    })
        
        # Calculate cooling rates and cumulative cooling
        if len(evolution_data) > 1:
            evolution_data = self._calculate_cooling_metrics(evolution_data)
        
        # Identify peak differential
        if evolution_data:
            evolution_data = self._identify_peak_differential(evolution_data)
        
        conn.close()
        return evolution_data
    
    def _calculate_cooling_metrics(self, evolution_data: List[Dict]) -> List[Dict]:
        """Calculate cooling rates and cumulative cooling"""
        
        for i in range(len(evolution_data)):
            current = evolution_data[i]
            
            # Calculate cooling rate (change per hour)
            if i > 0:
                previous = evolution_data[i-1]
                
                # Valley cooling rate (more negative = more cooling)
                valley_cooling = current['morrison_temp'] - previous['morrison_temp']
                # Mountain cooling rate
                mountain_cooling = current['evergreen_temp'] - previous['evergreen_temp']
                # Differential change rate
                diff_change = current['temp_differential'] - previous['temp_differential']
                
                current['cooling_rate_per_hour'] = diff_change
                current['valley_cooling_rate'] = valley_cooling
                current['mountain_cooling_rate'] = mountain_cooling
            
            # Calculate cumulative cooling from 11pm baseline
            if i == 0:  # 11pm baseline
                current['cumulative_cooling'] = 0.0
                baseline_differential = current['temp_differential']
            else:
                # Cumulative change from 11pm baseline
                current['cumulative_cooling'] = current['temp_differential'] - baseline_differential
        
        return evolution_data
    
    def _identify_peak_differential(self, evolution_data: List[Dict]) -> List[Dict]:
        """Identify the hour with maximum temperature inversion (most negative differential)"""
        
        if not evolution_data:
            return evolution_data
        
        # Find minimum differential (most negative = strongest inversion)
        min_diff = min(data['temp_differential'] for data in evolution_data)
        
        # Mark the peak(s) - could be multiple hours with same minimum
        for data in evolution_data:
            if data['temp_differential'] == min_diff:
                data['is_peak_differential'] = True
        
        return evolution_data
    
    def get_peak_timing_prediction(self, start_date: str) -> Dict:
        """
        Predict when peak katabatic conditions will occur based on cooling evolution
        
        Args:
            start_date (str): Date in YYYY-MM-DD format
            
        Returns:
            Dict: Peak timing prediction information
        """
        evolution_data = self.calculate_cooling_evolution(start_date)
        
        if not evolution_data:
            return {
                'predicted_peak_hour': None,
                'predicted_max_differential': None,
                'confidence': 'low',
                'reasoning': 'No overnight data available'
            }
        
        # Find peak differential
        peak_entries = [data for data in evolution_data if data.get('is_peak_differential', False)]
        
        if not peak_entries:
            return {
                'predicted_peak_hour': None,
                'predicted_max_differential': None,
                'confidence': 'low',
                'reasoning': 'No clear peak identified'
            }
        
        # Use the first peak if multiple (typically around 2-4am)
        peak_entry = peak_entries[0]
        
        # Determine confidence based on differential strength and data completeness
        max_differential = abs(peak_entry['temp_differential'])
        data_completeness = len(evolution_data) / 8  # 8 expected hours
        
        if max_differential >= 2.0 and data_completeness >= 0.75:
            confidence = 'high'
        elif max_differential >= 1.0 and data_completeness >= 0.5:
            confidence = 'medium'
        else:
            confidence = 'low'
        
        # Format peak hour for display
        peak_hour = peak_entry['hour']
        if peak_hour == 0:
            peak_time_str = "12:00 AM"
        elif peak_hour < 12:
            peak_time_str = f"{peak_hour}:00 AM"
        else:
            peak_time_str = f"{peak_hour-12 if peak_hour > 12 else 12}:00 PM"
        
        return {
            'predicted_peak_hour': peak_hour,
            'predicted_peak_time': peak_time_str,
            'predicted_max_differential': peak_entry['temp_differential'],
            'confidence': confidence,
            'reasoning': f"Peak inversion of {abs(peak_entry['temp_differential']):.1f}°C at {peak_time_str}",
            'evolution_data': evolution_data
        }
    
    def analyze_overnight_forecast(self, start_date: str, forecast_hours: int = 12) -> Dict:
        """
        Analyze forecast data for overnight temperature evolution
        
        Args:
            start_date (str): Date in YYYY-MM-DD format
            forecast_hours (int): Number of forecast hours to analyze
            
        Returns:
            Dict: Forecast analysis results
        """
        # This would integrate with weather forecast API
        # For now, return historical analysis
        return self.get_peak_timing_prediction(start_date)
    
    def store_evolution_data(self, evolution_data: List[Dict]) -> int:
        """
        Store overnight temperature evolution data in database
        
        Args:
            evolution_data (List[Dict]): Evolution data from calculate_cooling_evolution
            
        Returns:
            int: Number of records stored
        """
        from database import WindDatabase
        
        db = WindDatabase()
        return db.insert_overnight_temperature_evolution(evolution_data)
    
    def get_historical_patterns(self, days_back: int = 30) -> pd.DataFrame:
        """
        Get historical overnight cooling patterns
        
        Args:
            days_back (int): Number of days to analyze
            
        Returns:
            pd.DataFrame: Historical overnight patterns
        """
        conn = sqlite3.connect(self.db_path)
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days_back)
        
        query = '''
            SELECT 
                date,
                hour,
                temp_differential,
                cooling_rate_per_hour,
                cumulative_cooling,
                is_peak_differential
            FROM overnight_temperature_evolution 
            WHERE date >= ? AND date <= ?
            ORDER BY date, hour
        '''
        
        df = pd.read_sql_query(query, conn, params=(
            start_date.strftime('%Y-%m-%d'),
            end_date.strftime('%Y-%m-%d')
        ))
        
        conn.close()
        return df


def test_overnight_analyzer():
    """Test the overnight cooling analyzer"""
    analyzer = OvernightCoolingAnalyzer()
    
    # Test with a recent date
    test_date = (datetime.now() - timedelta(days=2)).strftime('%Y-%m-%d')
    
    print(f"Testing overnight analysis for {test_date}")
    
    # Calculate evolution
    evolution = analyzer.calculate_cooling_evolution(test_date)
    
    if evolution:
        print(f"Found {len(evolution)} hourly data points")
        
        for data in evolution:
            peak_marker = " 🌡️ PEAK" if data.get('is_peak_differential', False) else ""
            print(f"  {data['hour']:02d}:00 - Morrison: {data['morrison_temp']:.1f}°C, "
                  f"Evergreen: {data['evergreen_temp']:.1f}°C, "
                  f"Diff: {data['temp_differential']:+.1f}°C{peak_marker}")
        
        # Get peak prediction
        peak_info = analyzer.get_peak_timing_prediction(test_date)
        print(f"\nPeak Analysis:")
        print(f"  Peak Time: {peak_info.get('predicted_peak_time', 'Unknown')}")
        print(f"  Max Differential: {peak_info.get('predicted_max_differential', 0):.1f}°C")
        print(f"  Confidence: {peak_info.get('confidence', 'unknown').upper()}")
        print(f"  Reasoning: {peak_info.get('reasoning', 'No reasoning available')}")
        
        # Store the data
        stored_count = analyzer.store_evolution_data(evolution)
        print(f"\nStored {stored_count} evolution records in database")
    else:
        print("No overnight data found for analysis")


if __name__ == "__main__":
    test_overnight_analyzer()
