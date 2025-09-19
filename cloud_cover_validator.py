#!/usr/bin/env python3
"""
Cloud Cover Data Validator

Detects and analyzes cloud cover data quality issues, specifically identifying
placeholder/static data that has no predictive value for katabatic wind analysis.
"""

import sqlite3
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CloudCoverValidator:
    """Validates cloud cover data quality and identifies issues"""
    
    def __init__(self, db_path: str = './data/wind_data.db'):
        self.db_path = db_path
        
    def analyze_cloud_cover_quality(self) -> Dict:
        """Comprehensive analysis of cloud cover data quality"""
        
        with sqlite3.connect(self.db_path) as conn:
            # Get all cloud cover data
            query = '''
                SELECT datetime, location_key, cloudcover, temp_c, humidity
                FROM weather_data 
                WHERE cloudcover IS NOT NULL
                ORDER BY datetime, location_key
            '''
            
            df = pd.read_sql_query(query, conn)
            
        if df.empty:
            return {'error': 'No cloud cover data found'}
        
        results = {
            'total_records': len(df),
            'locations': {},
            'quality_issues': [],
            'recommendations': []
        }
        
        # Analyze by location
        for location in df['location_key'].unique():
            location_data = df[df['location_key'] == location]
            
            location_analysis = {
                'records': len(location_data),
                'unique_values': location_data['cloudcover'].nunique(),
                'min_cloud': location_data['cloudcover'].min(),
                'max_cloud': location_data['cloudcover'].max(),
                'mean_cloud': location_data['cloudcover'].mean(),
                'std_cloud': location_data['cloudcover'].std(),
                'most_common_value': location_data['cloudcover'].mode().iloc[0],
                'most_common_frequency': (location_data['cloudcover'] == location_data['cloudcover'].mode().iloc[0]).sum()
            }
            
            # Calculate percentage of most common value
            location_analysis['most_common_pct'] = (location_analysis['most_common_frequency'] / location_analysis['records']) * 100
            
            results['locations'][location] = location_analysis
        
        # Detect quality issues
        results['quality_issues'] = self._detect_quality_issues(results['locations'])
        results['recommendations'] = self._generate_recommendations(results['quality_issues'])
        
        return results
    
    def _detect_quality_issues(self, location_data: Dict) -> List[str]:
        """Detect specific cloud cover data quality issues"""
        
        issues = []
        
        for location, data in location_data.items():
            # Issue 1: Static/placeholder values
            if data['unique_values'] == 1:
                issues.append(f"CRITICAL: {location} has only 1 unique cloud cover value ({data['most_common_value']}%) across {data['records']} records")
            
            # Issue 2: Extremely low variance (suggests placeholder data)
            elif data['std_cloud'] < 1.0:
                issues.append(f"WARNING: {location} has very low cloud cover variance (std={data['std_cloud']:.2f})")
            
            # Issue 3: Suspicious concentration on single value
            elif data['most_common_pct'] > 90:
                issues.append(f"WARNING: {location} has {data['most_common_pct']:.1f}% of readings at {data['most_common_value']}% cloud cover")
            
            # Issue 4: Unrealistic cloud cover patterns
            if data['most_common_value'] in [0, 20, 50, 100]:  # Common placeholder values
                issues.append(f"SUSPICIOUS: {location} most common value ({data['most_common_value']}%) appears to be a placeholder")
        
        return issues
    
    def _generate_recommendations(self, issues: List[str]) -> List[str]:
        """Generate actionable recommendations based on detected issues"""
        
        recommendations = []
        
        if any("CRITICAL" in issue for issue in issues):
            recommendations.extend([
                "IMMEDIATE ACTION REQUIRED: Cloud cover data is completely static/placeholder",
                "1. Investigate NOAA data source configuration - may be missing cloud cover field",
                "2. Check if weather collector is properly parsing cloud cover from API responses", 
                "3. Consider alternative cloud cover data sources (Visual Crossing, satellite data)",
                "4. Implement cloud cover data validation in collection pipeline"
            ])
        
        if any("WARNING" in issue for issue in issues):
            recommendations.extend([
                "Investigate data collection methodology for cloud cover",
                "Consider temporal smoothing or interpolation if data is sparse but real"
            ])
        
        if any("SUSPICIOUS" in issue for issue in issues):
            recommendations.extend([
                "Verify cloud cover API field mapping in weather collectors",
                "Check for default/fallback values being used when real data is unavailable"
            ])
        
        return recommendations
    
    def check_data_source_configuration(self) -> Dict:
        """Check how cloud cover data is being collected"""
        
        # Check NOAA weather collector configuration
        try:
            from noaa_weather_collector import NOAAWeatherCollector
            
            collector = NOAAWeatherCollector()
            
            return {
                'noaa_collector_available': True,
                'needs_investigation': 'Check NOAA collector cloud cover field mapping'
            }
        except ImportError:
            return {
                'noaa_collector_available': False,
                'error': 'Cannot import NOAA collector for inspection'
            }
    
    def validate_recent_data(self, days: int = 7) -> Dict:
        """Validate cloud cover data from recent days"""
        
        with sqlite3.connect(self.db_path) as conn:
            query = '''
                SELECT date(datetime) as date, location_key, 
                       cloudcover, temp_c, humidity,
                       COUNT(*) as readings_per_day
                FROM weather_data 
                WHERE cloudcover IS NOT NULL
                AND datetime >= date('now', '-{} days')
                GROUP BY date(datetime), location_key, cloudcover
                ORDER BY date DESC, location_key
            '''.format(days)
            
            df = pd.read_sql_query(query, conn)
        
        if df.empty:
            return {'error': 'No recent cloud cover data found'}
        
        # Check if there's any variation in recent data
        variation_by_day = df.groupby(['date', 'location_key'])['cloudcover'].nunique().reset_index()
        
        return {
            'recent_days_analyzed': days,
            'total_date_location_combinations': len(variation_by_day),
            'combinations_with_variation': (variation_by_day['cloudcover'] > 1).sum(),
            'static_data_percentage': ((variation_by_day['cloudcover'] == 1).sum() / len(variation_by_day)) * 100,
            'sample_data': df.head(10).to_dict('records')
        }

def main():
    """Run cloud cover validation analysis"""
    
    print("🔍 Cloud Cover Data Validation Analysis")
    print("=" * 50)
    
    validator = CloudCoverValidator()
    
    # 1. Comprehensive quality analysis
    print("\n📊 Cloud Cover Quality Analysis:")
    quality_results = validator.analyze_cloud_cover_quality()
    
    if 'error' in quality_results:
        print(f"❌ Error: {quality_results['error']}")
        return
    
    print(f"Total records: {quality_results['total_records']}")
    
    for location, data in quality_results['locations'].items():
        print(f"\n{location.upper()}:")
        print(f"  Records: {data['records']}")
        print(f"  Unique values: {data['unique_values']}")
        print(f"  Range: {data['min_cloud']}-{data['max_cloud']}% (avg: {data['mean_cloud']:.1f}%)")
        print(f"  Standard deviation: {data['std_cloud']:.2f}")
        print(f"  Most common: {data['most_common_value']}% ({data['most_common_pct']:.1f}% of readings)")
    
    # 2. Quality issues
    print(f"\n🚨 Quality Issues Detected ({len(quality_results['quality_issues'])}):")
    for issue in quality_results['quality_issues']:
        print(f"  • {issue}")
    
    # 3. Recommendations  
    print(f"\n💡 Recommendations ({len(quality_results['recommendations'])}):")
    for i, rec in enumerate(quality_results['recommendations'], 1):
        print(f"  {i}. {rec}")
    
    # 4. Recent data validation
    print(f"\n📅 Recent Data Validation:")
    recent_results = validator.validate_recent_data(7)
    
    if 'error' not in recent_results:
        print(f"  Days analyzed: {recent_results['recent_days_analyzed']}")
        print(f"  Date/location combinations: {recent_results['total_date_location_combinations']}")
        print(f"  Combinations with variation: {recent_results['combinations_with_variation']}")
        print(f"  Static data percentage: {recent_results['static_data_percentage']:.1f}%")
    
    # 5. Data source investigation
    print(f"\n🔧 Data Source Investigation:")
    source_results = validator.check_data_source_configuration()
    for key, value in source_results.items():
        print(f"  {key}: {value}")
    
    print(f"\n✅ Cloud cover validation analysis complete!")

if __name__ == "__main__":
    main()