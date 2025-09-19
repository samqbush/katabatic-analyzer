#!/usr/bin/env python3
"""
Enhanced Pressure Analyzer

Analyzes pressure gradient evolution and temporal changes using existing Morrison/Evergreen
weather station data. Focuses on detecting pressure wave effects and gradient force evolution
that may enhance or disrupt katabatic wind formation.

Traceability: All analysis computed from raw weather_data table pressure measurements.
Uses existing two-station elevation gradient data without requiring additional stations.
"""

import sqlite3
import pandas as pd
import numpy as np
import logging
import warnings
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

# Suppress numpy warnings for calculations with sparse data
warnings.filterwarnings('ignore', category=RuntimeWarning, module='numpy')
from dataclasses import dataclass

from config import DATABASE_CONFIG, ANALYSIS_CONFIG
from timezone_utils import get_morrison_now

logger = logging.getLogger(__name__)


@dataclass
class PressureGradientMetrics:
    """Container for pressure gradient metrics for a single day"""
    date: str
    avg_pressure_gradient_mb: Optional[float]
    min_pressure_gradient_mb: Optional[float]
    max_pressure_gradient_mb: Optional[float]
    gradient_variability: Optional[float]
    pressure_tendency_morrison_mb_per_hr: Optional[float]
    pressure_tendency_evergreen_mb_per_hr: Optional[float]
    gradient_evolution_score: Optional[float]
    pressure_wave_indicators: Optional[float]
    overnight_gradient_strengthening: Optional[float]
    morning_gradient_persistence: Optional[float]


class EnhancedPressureAnalyzer:
    """Analyzes pressure gradients and temporal evolution for katabatic prediction"""
    
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_CONFIG['path']
        
        # Elevation data for gradient calculations
        # Morrison area (Wheat Ridge 2): 5,395 ft
        # Evergreen area: 7,002 ft
        # Difference: 1,607 ft
        self.elevation_diff_ft = 1607
        self.elevation_diff_m = self.elevation_diff_ft * 0.3048  # Convert to meters
    
    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=DATABASE_CONFIG.get('timeout', 30))
    
    def get_pressure_gradient_metrics(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Calculate pressure gradient metrics for date range
        
        Returns DataFrame with one row per date containing pressure gradient analysis
        """
        results = []
        
        # Get date range for analysis
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
        dates = [(start_dt + timedelta(days=i)).strftime('%Y-%m-%d') 
                for i in range((end_dt - start_dt).days + 1)]
        
        for date in dates:
            metrics = self._compute_daily_pressure_metrics(date)
            if metrics:
                results.append(metrics)
        
        if not results:
            return pd.DataFrame()
        
        # Convert to DataFrame
        data = []
        for metrics in results:
            data.append({
                'date': metrics.date,
                'avg_pressure_gradient_mb': metrics.avg_pressure_gradient_mb,
                'min_pressure_gradient_mb': metrics.min_pressure_gradient_mb,
                'max_pressure_gradient_mb': metrics.max_pressure_gradient_mb,
                'gradient_variability': metrics.gradient_variability,
                'pressure_tendency_morrison_mb_per_hr': metrics.pressure_tendency_morrison_mb_per_hr,
                'pressure_tendency_evergreen_mb_per_hr': metrics.pressure_tendency_evergreen_mb_per_hr,
                'gradient_evolution_score': metrics.gradient_evolution_score,
                'pressure_wave_indicators': metrics.pressure_wave_indicators,
                'overnight_gradient_strengthening': metrics.overnight_gradient_strengthening,
                'morning_gradient_persistence': metrics.morning_gradient_persistence
            })
        
        return pd.DataFrame(data)
    
    def _compute_daily_pressure_metrics(self, date: str) -> Optional[PressureGradientMetrics]:
        """Compute pressure gradient metrics for a single date"""
        try:
            # Get overnight to morning pressure data (previous day 20:00 through target day 10:00)
            prev_date = (datetime.fromisoformat(date) - timedelta(days=1)).strftime('%Y-%m-%d')
            
            with self._connect() as conn:
                # Get pressure data from both locations over extended window
                query = """
                    SELECT location_key, datetime, pressure_mb
                    FROM weather_data 
                    WHERE pressure_mb IS NOT NULL
                      AND ((DATE(datetime) = ? AND CAST(substr(datetime, 12, 2) AS INTEGER) >= 20)
                       OR  (DATE(datetime) = ? AND CAST(substr(datetime, 12, 2) AS INTEGER) <= 10))
                    ORDER BY datetime
                """
                df = pd.read_sql_query(query, conn, params=[prev_date, date])
            
            if df.empty:
                logger.debug(f"No pressure data available for gradient analysis on {date}")
                return None
            
            # Parse datetime and add hour column
            df['dt'] = pd.to_datetime(df['datetime'], format='mixed')
            df['hour'] = df['dt'].dt.hour
            
            # Calculate pressure gradients
            gradient_analysis = self._calculate_pressure_gradients(df)
            
            # Calculate pressure tendencies
            pressure_tendencies = self._calculate_pressure_tendencies(df)
            
            # Calculate gradient evolution metrics
            evolution_metrics = self._calculate_gradient_evolution(df)
            
            # Detect pressure wave indicators
            wave_indicators = self._detect_pressure_wave_effects(df)
            
            # Calculate overnight strengthening
            overnight_strengthening = self._calculate_overnight_gradient_strengthening(df)
            
            # Calculate morning persistence
            morning_persistence = self._calculate_morning_gradient_persistence(df)
            
            return PressureGradientMetrics(
                date=date,
                avg_pressure_gradient_mb=gradient_analysis.get('avg_gradient'),
                min_pressure_gradient_mb=gradient_analysis.get('min_gradient'),
                max_pressure_gradient_mb=gradient_analysis.get('max_gradient'),
                gradient_variability=gradient_analysis.get('variability'),
                pressure_tendency_morrison_mb_per_hr=pressure_tendencies.get('morrison_tendency'),
                pressure_tendency_evergreen_mb_per_hr=pressure_tendencies.get('evergreen_tendency'),
                gradient_evolution_score=evolution_metrics.get('evolution_score'),
                pressure_wave_indicators=wave_indicators,
                overnight_gradient_strengthening=overnight_strengthening,
                morning_gradient_persistence=morning_persistence
            )
            
        except Exception as e:
            logger.error(f"Error computing pressure metrics for {date}: {e}")
            return None
    
    def _calculate_pressure_gradients(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate pressure gradients between Morrison and Evergreen using available data
        
        If both stations available: calculate spatial gradient
        If only one station: use temporal pressure changes as proxy
        Positive gradient = higher pressure at lower elevation (supports katabatic flow)
        """
        morrison_data = df[df['location_key'] == 'morrison_area']['pressure_mb'].dropna()
        evergreen_data = df[df['location_key'] == 'evergreen_area']['pressure_mb'].dropna()
        
        if morrison_data.empty and evergreen_data.empty:
            return {}
        
        # Case 1: Both stations have data - calculate spatial gradient
        if not morrison_data.empty and not evergreen_data.empty:
            morrison_avg = morrison_data.mean()
            evergreen_avg = evergreen_data.mean()
            
            # Calculate pressure gradient
            pressure_diff = morrison_avg - evergreen_avg
            gradient_mb_per_1000ft = (pressure_diff / self.elevation_diff_ft) * 1000
            
            # Calculate combined variability
            morrison_variability = morrison_data.std() if len(morrison_data) > 1 else 0
            evergreen_variability = evergreen_data.std() if len(evergreen_data) > 1 else 0
            combined_variability = (morrison_variability + evergreen_variability) / 2
            
            return {
                'avg_gradient': gradient_mb_per_1000ft,
                'min_gradient': gradient_mb_per_1000ft,
                'max_gradient': gradient_mb_per_1000ft,
                'variability': combined_variability,
                'positive_gradient_pct': 100.0 if gradient_mb_per_1000ft > 0 else 0.0,
                'strong_gradient_pct': 100.0 if abs(gradient_mb_per_1000ft) > 0.5 else 0.0
            }
        
        # Case 2: Only one station - use temporal analysis as proxy
        single_station_data = morrison_data if not morrison_data.empty else evergreen_data
        location_name = 'morrison' if not morrison_data.empty else 'evergreen'
        
        if len(single_station_data) < 2:
            return {'avg_gradient': 0.0, 'variability': 0.0}
        
        # Calculate pressure change over time as proxy for gradient strength
        pressure_change = single_station_data.max() - single_station_data.min()
        pressure_trend = single_station_data.iloc[-1] - single_station_data.iloc[0] if len(single_station_data) > 1 else 0
        
        # Convert to gradient-like metric (pressure change per 1000ft equivalent)
        # Use temporal change as proxy for spatial gradient potential
        proxy_gradient = pressure_change / 2.0  # Scale down temporal to spatial equivalent
        
        return {
            'avg_gradient': proxy_gradient,
            'min_gradient': proxy_gradient - single_station_data.std(),
            'max_gradient': proxy_gradient + single_station_data.std(),
            'variability': single_station_data.std(),
            'positive_gradient_pct': 50.0,  # Neutral when only one station
            'strong_gradient_pct': 100.0 if pressure_change > 1.0 else 0.0
        }
    
    def _calculate_pressure_tendencies(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate pressure tendencies (rate of change) at each location"""
        tendencies = {}
        
        for location in ['morrison_area', 'evergreen_area']:
            location_data = df[df['location_key'] == location].copy()
            
            if len(location_data) < 2:
                continue
                
            location_data = location_data.sort_values('dt')
            location_data['time_diff_hours'] = location_data['dt'].diff().dt.total_seconds() / 3600
            location_data['pressure_diff'] = location_data['pressure_mb'].diff()
            
            # Calculate tendency (mb per hour)
            valid_data = location_data.dropna(subset=['time_diff_hours', 'pressure_diff'])
            if not valid_data.empty:
                # Filter out unrealistic time differences (must be between 0.5 and 3 hours)
                valid_data = valid_data[
                    (valid_data['time_diff_hours'] >= 0.5) & 
                    (valid_data['time_diff_hours'] <= 3.0)
                ]
                
                if not valid_data.empty:
                    tendency_per_hour = (valid_data['pressure_diff'] / valid_data['time_diff_hours']).mean()
                    tendencies[f"{location.split('_')[0]}_tendency"] = tendency_per_hour
        
        return tendencies
    
    def _calculate_gradient_evolution(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate how pressure gradient evolves over time"""
        gradient_analysis = self._calculate_pressure_gradients(df)
        
        if not gradient_analysis:
            return {}
        
        # For detailed evolution, we need to track gradients over time
        morrison_data = df[df['location_key'] == 'morrison_area'].copy()
        evergreen_data = df[df['location_key'] == 'evergreen_area'].copy()
        
        if morrison_data.empty or evergreen_data.empty:
            return {}
        
        # Create time series of gradients
        hourly_gradients = []
        hours = []
        
        for hour in range(20, 35):  # 20:00 prev day through 10:00 target day
            actual_hour = hour if hour < 24 else hour - 24
            
            hour_morrison = morrison_data[morrison_data['hour'] == actual_hour]['pressure_mb']
            hour_evergreen = evergreen_data[evergreen_data['hour'] == actual_hour]['pressure_mb']
            
            if not hour_morrison.empty and not hour_evergreen.empty:
                pressure_diff = hour_morrison.mean() - hour_evergreen.mean()
                gradient = (pressure_diff / self.elevation_diff_ft) * 1000
                hourly_gradients.append(gradient)
                hours.append(actual_hour)
        
        if len(hourly_gradients) < 3:
            return {'evolution_score': None}
        
        # Calculate evolution score based on gradient stability and strengthening
        gradients = np.array(hourly_gradients)
        
        # Score components:
        # 1. Stability (lower variability = better)
        stability_score = max(0, 1.0 - (gradients.std() / 2.0))
        
        # 2. Positive gradient bias (positive gradients support katabatic flow)
        positive_bias_score = max(0, gradients.mean() / 2.0) if gradients.mean() > 0 else 0
        
        # 3. Overnight strengthening (gradient increases towards morning)
        if len(gradients) >= 6:
            early_gradient = gradients[:3].mean()
            late_gradient = gradients[-3:].mean()
            strengthening_score = max(0, (late_gradient - early_gradient) / 2.0)
        else:
            strengthening_score = 0
        
        # Combined evolution score (0-1 scale)
        evolution_score = (stability_score * 0.4 + 
                          positive_bias_score * 0.3 + 
                          strengthening_score * 0.3)
        
        return {
            'evolution_score': min(1.0, evolution_score),
            'gradient_stability': stability_score,
            'positive_bias': positive_bias_score,
            'strengthening': strengthening_score
        }
    
    def _detect_pressure_wave_effects(self, df: pd.DataFrame) -> Optional[float]:
        """Detect rapid pressure changes that might indicate mountain wave effects
        
        Returns wave indicator score (0-1, higher = more wave activity)
        """
        wave_indicators = []
        
        for location in ['morrison_area', 'evergreen_area']:
            location_data = df[df['location_key'] == location].copy()
            
            if len(location_data) < 3:
                continue
            
            location_data = location_data.sort_values('dt')
            
            # Calculate pressure changes between consecutive measurements
            pressure_changes = location_data['pressure_mb'].diff().abs()
            
            # Detect rapid changes (> 1 mb per hour equivalent)
            time_diffs = location_data['dt'].diff().dt.total_seconds() / 3600
            rapid_changes = pressure_changes / time_diffs
            
            # Count significant rapid changes
            rapid_change_count = (rapid_changes > 1.0).sum()
            wave_indicator = min(1.0, rapid_change_count / len(location_data))
            wave_indicators.append(wave_indicator)
        
        if not wave_indicators:
            return None
        
        return np.mean(wave_indicators)
    
    def _calculate_overnight_gradient_strengthening(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate how much pressure gradient strengthens overnight
        
        Compares evening (20:00-23:00) vs pre-dawn (03:00-06:00) gradients
        """
        evening_data = df[df['hour'].between(20, 23)]
        predawn_data = df[df['hour'].between(3, 6)]
        
        if evening_data.empty or predawn_data.empty:
            return None
        
        # Calculate average gradients for each period
        evening_gradient = self._calculate_period_gradient(evening_data)
        predawn_gradient = self._calculate_period_gradient(predawn_data)
        
        if evening_gradient is None or predawn_gradient is None:
            return None
        
        # Strengthening = predawn gradient - evening gradient
        # Positive values indicate strengthening favorable for katabatic flow
        strengthening = predawn_gradient - evening_gradient
        
        return strengthening
    
    def _calculate_morning_gradient_persistence(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate how well pressure gradient persists through morning hours
        
        Compares pre-dawn (04:00-06:00) vs morning (07:00-09:00) gradients
        """
        predawn_data = df[df['hour'].between(4, 6)]
        morning_data = df[df['hour'].between(7, 9)]
        
        if predawn_data.empty or morning_data.empty:
            return None
        
        predawn_gradient = self._calculate_period_gradient(predawn_data)
        morning_gradient = self._calculate_period_gradient(morning_data)
        
        if predawn_gradient is None or morning_gradient is None:
            return None
        
        # Persistence = how much gradient is retained (ratio)
        if predawn_gradient != 0:
            persistence_ratio = morning_gradient / predawn_gradient
            # Convert to 0-1 score (1.0 = perfect persistence, 0 = complete loss)
            persistence_score = max(0, min(1, persistence_ratio))
        else:
            persistence_score = 0
        
        return persistence_score
    
    def _calculate_period_gradient(self, period_data: pd.DataFrame) -> Optional[float]:
        """Calculate average pressure gradient for a specific time period"""
        morrison_pressure = period_data[period_data['location_key'] == 'morrison_area']['pressure_mb']
        evergreen_pressure = period_data[period_data['location_key'] == 'evergreen_area']['pressure_mb']
        
        if morrison_pressure.empty or evergreen_pressure.empty:
            return None
        
        avg_morrison = morrison_pressure.mean()
        avg_evergreen = evergreen_pressure.mean()
        
        pressure_diff = avg_morrison - avg_evergreen
        gradient = (pressure_diff / self.elevation_diff_ft) * 1000
        
        return gradient
    
    def analyze_pressure_patterns(self, start_date: str, end_date: str) -> Dict:
        """Analyze pressure gradient patterns and correlations over time period"""
        pressure_df = self.get_pressure_gradient_metrics(start_date, end_date)
        
        if pressure_df.empty:
            return {'error': 'No pressure data available for analysis period'}
        
        analysis = {
            'period': f"{start_date} to {end_date}",
            'total_days': len(pressure_df),
            'gradient_summary': {},
            'pressure_patterns': {},
            'favorable_conditions': {}
        }
        
        # Summary statistics
        numeric_cols = pressure_df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            if col != 'date':
                data = pressure_df[col].dropna()
                if not data.empty:
                    analysis['gradient_summary'][col] = {
                        'mean': data.mean(),
                        'std': data.std(),
                        'min': data.min(),
                        'max': data.max(),
                        'favorable_days': (data > 0).sum() if 'gradient' in col else None
                    }
        
        # Identify favorable pressure conditions
        if 'avg_pressure_gradient_mb' in pressure_df.columns:
            favorable_gradients = pressure_df[pressure_df['avg_pressure_gradient_mb'] > 0]
            analysis['favorable_conditions'] = {
                'favorable_gradient_days': len(favorable_gradients),
                'favorable_gradient_pct': (len(favorable_gradients) / len(pressure_df)) * 100,
                'avg_favorable_gradient': favorable_gradients['avg_pressure_gradient_mb'].mean() if not favorable_gradients.empty else 0
            }
        
        return analysis


if __name__ == "__main__":
    # Quick test
    analyzer = EnhancedPressureAnalyzer()
    
    # Test with recent data
    end_date = get_morrison_now().date().strftime('%Y-%m-%d')
    start_date = (get_morrison_now().date() - timedelta(days=7)).strftime('%Y-%m-%d')
    
    print(f"Testing pressure gradient analysis from {start_date} to {end_date}")
    
    try:
        metrics = analyzer.get_pressure_gradient_metrics(start_date, end_date)
        print(f"Computed pressure metrics for {len(metrics)} days")
        
        if not metrics.empty:
            print("\nSample pressure gradient metrics:")
            print(metrics.head())
            
            # Show analysis summary
            analysis = analyzer.analyze_pressure_patterns(start_date, end_date)
            print(f"\nPressure analysis summary:")
            print(f"- Total days analyzed: {analysis.get('total_days', 0)}")
            print(f"- Favorable gradient days: {analysis.get('favorable_conditions', {}).get('favorable_gradient_days', 0)}")
        
    except Exception as e:
        print(f"Error during testing: {e}")