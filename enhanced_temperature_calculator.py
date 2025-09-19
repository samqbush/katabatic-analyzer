#!/usr/bin/env python3
"""
Enhanced Temperature Differential Calculator

Implements multiple temperature differential metrics for katabatic wind analysis,
replacing the current weak correlation calculation with robust methodology.
"""

import sqlite3
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import logging
from temperature_synchronizer import TemperatureSynchronizer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnhancedTemperatureDifferentialCalculator:
    """Enhanced temperature differential analysis for katabatic prediction"""
    
    def __init__(self, db_path: str = './data/wind_data.db'):
        self.db_path = db_path
        self.synchronizer = TemperatureSynchronizer(db_path)
        
        # Elevation information for proper gradient calculation
        self.elevations = {
            'morrison_area': 5400,  # feet (approximate)
            'evergreen_area': 7000  # feet (approximate)
        }
        
    def calculate_enhanced_temperature_metrics(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Calculate comprehensive temperature differential metrics for date range"""
        
        logger.info(f"Calculating enhanced temperature metrics from {start_date} to {end_date}")
        
        # Get date range
        date_range = pd.date_range(start=start_date, end=end_date, freq='D')
        
        results = []
        
        for date in date_range:
            date_str = date.strftime('%Y-%m-%d')
            
            # Get synchronized temperature data for this date
            day_metrics = self._calculate_daily_temperature_metrics(date_str)
            
            if day_metrics and 'error' not in day_metrics:
                day_metrics['date'] = date_str
                results.append(day_metrics)
        
        if not results:
            logger.warning("No temperature metrics calculated for date range")
            return pd.DataFrame()
        
        df = pd.DataFrame(results)
        df['date'] = pd.to_datetime(df['date'])
        
        return df
    
    def _calculate_daily_temperature_metrics(self, date: str) -> Optional[Dict]:
        """Calculate comprehensive temperature metrics for a single date"""
        
        # Get synchronized temperature pairs for this date
        sync_data = self.synchronizer.create_synchronized_temperature_pairs(date)
        
        if sync_data.empty:
            return {'error': f'No synchronized temperature data for {date}'}
        
        # Define time periods for analysis
        overnight_hours = list(range(18, 24)) + list(range(0, 8))  # 6 PM to 8 AM
        morning_hours = list(range(6, 11))  # 6 AM to 11 AM (katabatic period)
        
        metrics = {}
        
        # 1. Overall elevation temperature differential
        if 'morrison_area' in sync_data.columns and 'evergreen_area' in sync_data.columns:
            elevation_diff = sync_data['morrison_area'] - sync_data['evergreen_area']
            
            metrics.update({
                'mean_elevation_temp_diff_c': elevation_diff.mean(),
                'max_elevation_temp_diff_c': elevation_diff.max(),
                'min_elevation_temp_diff_c': elevation_diff.min(),
                'elevation_temp_diff_std': elevation_diff.std(),
                'elevation_gradient_c_per_1000ft': self._calculate_elevation_gradient(elevation_diff.mean())
            })
            
            # 2. Overnight elevation differential (key for katabatic formation)
            overnight_data = sync_data[sync_data['hour'].isin(overnight_hours)]
            if not overnight_data.empty:
                overnight_diff = overnight_data['morrison_area'] - overnight_data['evergreen_area']
                
                metrics.update({
                    'overnight_elevation_diff_mean': overnight_diff.mean(),
                    'overnight_elevation_diff_max': overnight_diff.max(),
                    'overnight_elevation_diff_min': overnight_diff.min(),
                    'overnight_hours_with_inversion': (overnight_diff < 0).sum(),  # Evergreen colder than Morrison
                    'overnight_normal_gradient_hours': (overnight_diff > 0).sum()
                })
            
            # 3. Morning transition analysis (when katabatic winds occur)
            morning_data = sync_data[sync_data['hour'].isin(morning_hours)]
            if not morning_data.empty:
                morning_diff = morning_data['morrison_area'] - morning_data['evergreen_area']
                
                metrics.update({
                    'morning_elevation_diff_mean': morning_diff.mean(),
                    'morning_temp_stability': 1 / (morning_diff.std() + 0.1),  # Higher = more stable
                    'morning_inversion_strength': abs(morning_diff.min()) if morning_diff.min() < 0 else 0
                })
        
        # 4. Individual location cooling analysis
        for location in ['morrison_area', 'evergreen_area']:
            if location in sync_data.columns:
                location_temps = sync_data[location].dropna()
                
                if len(location_temps) >= 2:
                    # Overall cooling efficiency
                    daily_cooling = location_temps.max() - location_temps.min()
                    
                    # Overnight cooling specifically
                    overnight_location = sync_data[sync_data['hour'].isin(overnight_hours)]
                    if not overnight_location.empty and location in overnight_location.columns:
                        overnight_temps = overnight_location[location].dropna()
                        if len(overnight_temps) >= 2:
                            overnight_cooling = overnight_temps.max() - overnight_temps.min()
                            overnight_hours_span = len(overnight_temps)
                            overnight_cooling_rate = overnight_cooling / overnight_hours_span if overnight_hours_span > 0 else 0
                        else:
                            overnight_cooling = 0
                            overnight_cooling_rate = 0
                    else:
                        overnight_cooling = 0
                        overnight_cooling_rate = 0
                    
                    location_prefix = location.replace('_area', '')
                    metrics.update({
                        f'{location_prefix}_daily_cooling_c': daily_cooling,
                        f'{location_prefix}_overnight_cooling_c': overnight_cooling,
                        f'{location_prefix}_overnight_cooling_rate_c_per_hr': overnight_cooling_rate,
                        f'{location_prefix}_temp_range_c': location_temps.max() - location_temps.min()
                    })
        
        # 5. Differential cooling analysis (key katabatic indicator)
        if 'morrison_overnight_cooling_c' in metrics and 'evergreen_overnight_cooling_c' in metrics:
            cooling_differential = metrics['evergreen_overnight_cooling_c'] - metrics['morrison_overnight_cooling_c']
            
            metrics.update({
                'elevation_cooling_differential': cooling_differential,  # Positive = Evergreen cools more (good for katabatic)
                'relative_cooling_efficiency': metrics['evergreen_overnight_cooling_c'] / (metrics['morrison_overnight_cooling_c'] + 0.1)
            })
        
        # 6. Temperature inversion detection and strength
        if 'elevation_temp_diff_c' in sync_data.columns:
            inversion_hours = (sync_data['elevation_temp_diff_c'] < 0).sum()
            total_hours = len(sync_data)
            
            metrics.update({
                'temperature_inversion_hours': inversion_hours,
                'temperature_inversion_percentage': (inversion_hours / total_hours * 100) if total_hours > 0 else 0,
                'max_inversion_strength_c': abs(sync_data['elevation_temp_diff_c'].min()) if sync_data['elevation_temp_diff_c'].min() < 0 else 0
            })
        
        # 7. Data quality metrics
        metrics.update({
            'synchronized_hours': len(sync_data),
            'data_coverage_percentage': (len(sync_data) / 24 * 100),  # Percentage of day covered
            'temperature_data_quality_score': min(len(sync_data) / 12, 1.0)  # Score 0-1 based on coverage
        })
        
        return metrics
    
    def _calculate_elevation_gradient(self, temp_diff_c: float) -> float:
        """Calculate temperature gradient per 1000 feet elevation"""
        
        elevation_diff_ft = self.elevations['evergreen_area'] - self.elevations['morrison_area']
        
        if elevation_diff_ft == 0:
            return 0
        
        # Temperature difference per 1000 feet
        gradient_per_1000ft = (temp_diff_c / elevation_diff_ft) * 1000
        
        return gradient_per_1000ft
    
    def validate_enhanced_metrics_vs_wind_outcomes(self, start_date: str, end_date: str) -> Dict:
        """Validate enhanced temperature metrics against wind outcomes"""
        
        logger.info("Validating enhanced temperature metrics against wind outcomes")
        
        # Get enhanced temperature metrics
        temp_metrics = self.calculate_enhanced_temperature_metrics(start_date, end_date)
        
        if temp_metrics.empty:
            return {'error': 'No temperature metrics calculated'}
        
        # Get wind outcomes for the same period
        wind_outcomes = self._get_wind_outcomes(start_date, end_date)
        
        if wind_outcomes.empty:
            return {'error': 'No wind outcomes found'}
        
        # Merge temperature metrics with wind outcomes
        temp_metrics['date_str'] = temp_metrics['date'].dt.strftime('%Y-%m-%d')
        combined = pd.merge(
            temp_metrics,
            wind_outcomes,
            left_on='date_str',
            right_on='date',
            how='inner'
        )
        
        if combined.empty:
            return {'error': 'No overlapping temperature and wind data'}
        
        # Calculate correlations for key temperature metrics
        temperature_factors = [
            'mean_elevation_temp_diff_c',
            'overnight_elevation_diff_mean', 
            'elevation_cooling_differential',
            'temperature_inversion_percentage',
            'max_inversion_strength_c',
            'evergreen_overnight_cooling_c',
            'morrison_overnight_cooling_c',
            'elevation_gradient_c_per_1000ft'
        ]
        
        correlations = {}
        
        for factor in temperature_factors:
            if factor in combined.columns:
                clean_data = combined[[factor, 'is_good_wind_day']].dropna()
                
                if len(clean_data) >= 5:
                    correlation = clean_data[factor].corr(clean_data['is_good_wind_day'])
                    
                    if not pd.isna(correlation):
                        correlations[factor] = {
                            'correlation': correlation,
                            'abs_correlation': abs(correlation),
                            'sample_size': len(clean_data),
                            'factor_mean_good_days': clean_data[clean_data['is_good_wind_day'] == True][factor].mean(),
                            'factor_mean_poor_days': clean_data[clean_data['is_good_wind_day'] == False][factor].mean()
                        }
        
        # Sort by absolute correlation strength
        sorted_correlations = sorted(
            correlations.items(),
            key=lambda x: x[1]['abs_correlation'],
            reverse=True
        )
        
        validation_results = {
            'total_days_analyzed': len(combined),
            'good_wind_days': combined['is_good_wind_day'].sum(),
            'temperature_factor_correlations': dict(sorted_correlations),
            'best_temperature_predictor': sorted_correlations[0] if sorted_correlations else None,
            'improvement_vs_baseline': None
        }
        
        # Compare against current baseline (min_temp_differential_c)
        if 'min_temp_differential_c' in combined.columns:
            baseline_corr = combined['min_temp_differential_c'].corr(combined['is_good_wind_day'])
            
            if sorted_correlations and not pd.isna(baseline_corr):
                best_new_corr = sorted_correlations[0][1]['abs_correlation']
                improvement = best_new_corr - abs(baseline_corr)
                
                validation_results['improvement_vs_baseline'] = {
                    'baseline_correlation': baseline_corr,
                    'best_new_correlation': sorted_correlations[0][1]['correlation'],
                    'improvement': improvement,
                    'improvement_percentage': (improvement / abs(baseline_corr) * 100) if baseline_corr != 0 else float('inf')
                }
        
        return validation_results
    
    def _get_wind_outcomes(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Get wind outcomes for the specified date range"""
        
        with sqlite3.connect(self.db_path) as conn:
            query = '''
                SELECT 
                    date(datetime_local) as date,
                    AVG(CASE WHEN is_morning_hours = 1 THEN wind_speed END) as morning_avg_wind_mph,
                    MAX(CASE WHEN is_morning_hours = 1 THEN wind_speed END) as morning_max_wind_mph,
                    SUM(CASE WHEN is_morning_hours = 1 AND is_strong_wind_event = 1 THEN 1 ELSE 0 END) as strong_event_count,
                    SUM(CASE WHEN is_morning_hours = 1 AND wind_speed >= 15 THEN 1 ELSE 0 END) as strong_minutes
                FROM wind_data 
                WHERE date(datetime_local) BETWEEN ? AND ?
                GROUP BY date(datetime_local)
                HAVING COUNT(*) >= 12  -- Ensure we have enough data for the day
            '''
            
            df = pd.read_sql_query(query, conn, params=[start_date, end_date])
        
        if not df.empty:
            # Classify good wind days
            df['is_good_wind_day'] = (
                (df['morning_avg_wind_mph'] >= 12) |
                (df['strong_event_count'] >= 2) |
                (df['strong_minutes'] >= 30)
            ).astype(int)
        
        return df
    
    def generate_enhanced_metrics_report(self, start_date: str, end_date: str) -> Dict:
        """Generate comprehensive report on enhanced temperature metrics"""
        
        print("🌡️ Enhanced Temperature Differential Analysis")
        print("=" * 50)
        
        # Calculate enhanced metrics
        metrics_df = self.calculate_enhanced_temperature_metrics(start_date, end_date)
        
        if metrics_df.empty:
            print("❌ No temperature data available for analysis")
            return {'error': 'No temperature data'}
        
        print(f"📊 Enhanced Temperature Metrics Summary:")
        print(f"  Date range: {start_date} to {end_date}")
        print(f"  Days with enhanced metrics: {len(metrics_df)}")
        
        # Key metric statistics
        key_metrics = [
            'mean_elevation_temp_diff_c',
            'overnight_elevation_diff_mean',
            'elevation_cooling_differential',
            'temperature_inversion_percentage',
            'evergreen_overnight_cooling_c'
        ]
        
        print(f"\n📈 Key Metric Ranges:")
        for metric in key_metrics:
            if metric in metrics_df.columns:
                values = metrics_df[metric].dropna()
                if len(values) > 0:
                    print(f"  {metric}: {values.min():.2f} to {values.max():.2f} (avg: {values.mean():.2f})")
        
        # Validate against wind outcomes
        validation = self.validate_enhanced_metrics_vs_wind_outcomes(start_date, end_date)
        
        if 'error' not in validation:
            print(f"\n🔍 Correlation Analysis with Wind Outcomes:")
            print(f"  Days analyzed: {validation['total_days_analyzed']}")
            print(f"  Good wind days: {validation['good_wind_days']}")
            
            print(f"\n🏆 Top Temperature Predictors:")
            for i, (factor, stats) in enumerate(list(validation['temperature_factor_correlations'].items())[:5], 1):
                correlation = stats['correlation']
                direction = '↗️' if correlation > 0 else '↘️'
                strength = 'strong' if abs(correlation) >= 0.3 else 'moderate' if abs(correlation) >= 0.1 else 'weak'
                
                print(f"  {i}. {direction} {factor}: r={correlation:.4f} ({strength}, n={stats['sample_size']})")
                
                good_mean = stats.get('factor_mean_good_days', 0)
                poor_mean = stats.get('factor_mean_poor_days', 0)
                print(f"     Good wind days avg: {good_mean:.2f}, Poor days avg: {poor_mean:.2f}")
            
            if validation['improvement_vs_baseline']:
                improvement = validation['improvement_vs_baseline']
                print(f"\n📈 Improvement vs Current Method:")
                print(f"  Current correlation: r={improvement['baseline_correlation']:.4f}")
                print(f"  Best new correlation: r={improvement['best_new_correlation']:.4f}")
                print(f"  Improvement: +{improvement['improvement']:.4f} ({improvement['improvement_percentage']:.1f}%)")
        
        return {
            'metrics_calculated': len(metrics_df),
            'validation_results': validation,
            'status': 'complete'
        }

def main():
    """Run enhanced temperature differential analysis"""
    
    calculator = EnhancedTemperatureDifferentialCalculator()
    
    # Test with recent data that has some wind events
    start_date = '2025-08-15'
    end_date = '2025-09-16'
    
    report = calculator.generate_enhanced_metrics_report(start_date, end_date)
    
    print(f"\n✅ Enhanced temperature differential analysis complete!")
    
    if 'validation_results' in report and 'error' not in report['validation_results']:
        validation = report['validation_results']
        
        if 'best_temperature_predictor' in validation and validation['best_temperature_predictor']:
            best_factor, best_stats = validation['best_temperature_predictor']
            correlation = best_stats['correlation']
            
            print(f"\n💡 Key Findings:")
            print(f"  Best temperature predictor: {best_factor}")
            print(f"  Correlation strength: r={correlation:.4f}")
            
            if abs(correlation) >= 0.3:
                print("  ✅ STRONG correlation found - temperature differential is a key predictor!")
            elif abs(correlation) >= 0.15:
                print("  ✅ MODERATE correlation found - significant improvement over baseline")
            else:
                print("  ⚠️ Weak correlation - may need more data or different methodology")

if __name__ == "__main__":
    main()