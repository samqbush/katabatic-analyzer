#!/usr/bin/env python3
"""
Atmospheric Stability Analyzer

Computes atmospheric stability indicators from existing weather data to enhance
katabatic wind prediction. Focuses on stability metrics that can be derived from
temperature, humidity, dewpoint, and cloud cover data already being collected.

Traceability: All metrics computed from raw weather_data table rows.
No new data collection required - enhances analysis of existing data.
"""

import sqlite3
import pandas as pd
import numpy as np
import logging
import warnings
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

# Suppress numpy warnings for calculations with sparse data
warnings.filterwarnings('ignore', category=RuntimeWarning, module='numpy')

from config import DATABASE_CONFIG, ANALYSIS_CONFIG
from timezone_utils import get_morrison_now

logger = logging.getLogger(__name__)


@dataclass
class StabilityMetrics:
    """Container for atmospheric stability metrics for a single day"""
    date: str
    dewpoint_depression_avg_c: Optional[float]
    dewpoint_depression_min_c: Optional[float]
    humidity_gradient_pct_per_1000ft: Optional[float]
    overnight_cooling_efficiency: Optional[float]
    atmospheric_stability_index: Optional[float]
    cloud_cover_stability_factor: Optional[float]
    radiative_cooling_potential: Optional[float]
    moisture_stability_score: Optional[float]


class AtmosphericStabilityAnalyzer:
    """Analyzes atmospheric stability indicators for katabatic wind prediction"""
    
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_CONFIG['path']
    
    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=DATABASE_CONFIG.get('timeout', 30))
    
    def get_stability_metrics(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Calculate atmospheric stability metrics for date range
        
        Returns DataFrame with one row per date containing stability indicators
        """
        results = []
        
        # Get date range for analysis
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
        dates = [(start_dt + timedelta(days=i)).strftime('%Y-%m-%d') 
                for i in range((end_dt - start_dt).days + 1)]
        
        for date in dates:
            metrics = self._compute_daily_stability_metrics(date)
            if metrics:
                results.append(metrics)
        
        if not results:
            return pd.DataFrame()
        
        # Convert to DataFrame
        data = []
        for metrics in results:
            data.append({
                'date': metrics.date,
                'dewpoint_depression_avg_c': metrics.dewpoint_depression_avg_c,
                'dewpoint_depression_min_c': metrics.dewpoint_depression_min_c,
                'humidity_gradient_pct_per_1000ft': metrics.humidity_gradient_pct_per_1000ft,
                'overnight_cooling_efficiency': metrics.overnight_cooling_efficiency,
                'atmospheric_stability_index': metrics.atmospheric_stability_index,
                'cloud_cover_stability_factor': metrics.cloud_cover_stability_factor,
                'radiative_cooling_potential': metrics.radiative_cooling_potential,
                'moisture_stability_score': metrics.moisture_stability_score
            })
        
        return pd.DataFrame(data)
    
    def _compute_daily_stability_metrics(self, date: str) -> Optional[StabilityMetrics]:
        """Compute stability metrics for a single date"""
        try:
            # Get overnight weather data (previous day 23:00 through target day 06:00)
            prev_date = (datetime.fromisoformat(date) - timedelta(days=1)).strftime('%Y-%m-%d')
            
            with self._connect() as conn:
                # Get overnight weather data from both locations  
                # Fixed query to properly handle datetime parsing and hour extraction
                query = """
                    SELECT location_key, datetime, temp_c, humidity, 
                           cloudcover, pressure_mb
                    FROM weather_data 
                    WHERE (DATE(datetime) = ? AND CAST(substr(datetime, 12, 2) AS INTEGER) = 23)
                       OR (DATE(datetime) = ? AND CAST(substr(datetime, 12, 2) AS INTEGER) BETWEEN 0 AND 6)
                    ORDER BY datetime, location_key
                """
                df = pd.read_sql_query(query, conn, params=[prev_date, date])
            
            if df.empty:
                logger.debug(f"No weather data available for stability analysis on {date}")
                return None
            
            # Parse datetime and add hour column
            df['dt'] = pd.to_datetime(df['datetime'], format='mixed')
            df['hour'] = df['dt'].dt.hour
            
            # Calculate dewpoint depression
            dewpoint_depression = self._calculate_dewpoint_depression(df)
            
            # Calculate humidity gradient between elevations
            humidity_gradient = self._calculate_humidity_gradient(df)
            
            # Calculate overnight cooling efficiency
            cooling_efficiency = self._calculate_overnight_cooling_efficiency(df)
            
            # Calculate cloud cover stability factor
            cloud_stability = self._calculate_cloud_cover_stability_factor(df)
            
            # Calculate radiative cooling potential
            radiative_potential = self._calculate_radiative_cooling_potential(df)
            
            # Calculate overall atmospheric stability index
            stability_index = self._calculate_atmospheric_stability_index(
                dewpoint_depression, humidity_gradient, cooling_efficiency, cloud_stability
            )
            
            # Calculate moisture stability score
            moisture_score = self._calculate_moisture_stability_score(df)
            
            return StabilityMetrics(
                date=date,
                dewpoint_depression_avg_c=dewpoint_depression.get('avg'),
                dewpoint_depression_min_c=dewpoint_depression.get('min'),
                humidity_gradient_pct_per_1000ft=humidity_gradient,
                overnight_cooling_efficiency=cooling_efficiency,
                atmospheric_stability_index=stability_index,
                cloud_cover_stability_factor=cloud_stability,
                radiative_cooling_potential=radiative_potential,
                moisture_stability_score=moisture_score
            )
            
        except Exception as e:
            logger.error(f"Error computing stability metrics for {date}: {e}")
            return None
    
    def _calculate_dewpoint_depression(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate dewpoint depression using calculated dewpoint from temp + humidity
        
        Since dewpoint_c is not available in NOAA data, calculate it from temp and humidity.
        Larger values indicate drier, more stable air
        """
        df_clean = df.dropna(subset=['temp_c', 'humidity'])
        if df_clean.empty:
            return {}
        
        # Calculate dewpoint from temperature and humidity using Magnus formula
        # Td = T - ((100 - RH)/5)  (simplified approximation)
        # More accurate: Magnus-Tetens formula
        df_clean = df_clean.copy()
        df_clean['calculated_dewpoint'] = self._calculate_dewpoint_from_humidity(
            df_clean['temp_c'], df_clean['humidity']
        )
        
        depression = df_clean['temp_c'] - df_clean['calculated_dewpoint']
        
        return {
            'avg': depression.mean(),
            'min': depression.min(),
            'max': depression.max(),
            'std': depression.std()
        }
    
    def _calculate_dewpoint_from_humidity(self, temp_c: pd.Series, humidity: pd.Series) -> pd.Series:
        """Calculate dewpoint from temperature and humidity using Magnus-Tetens formula
        
        Args:
            temp_c: Temperature in Celsius
            humidity: Relative humidity (0-100)
            
        Returns:
            Dewpoint in Celsius
        """
        # Magnus-Tetens formula constants
        a = 17.27
        b = 237.7
        
        # Calculate intermediate value
        alpha = ((a * temp_c) / (b + temp_c)) + np.log(humidity / 100.0)
        
        # Calculate dewpoint
        dewpoint = (b * alpha) / (a - alpha)
        
        return dewpoint
    
    def _calculate_humidity_gradient(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate humidity gradient between Morrison and Evergreen areas
        
        Returns humidity difference per 1000 ft elevation change
        """
        morrison_data = df[df['location_key'] == 'morrison_area']['humidity'].dropna()
        evergreen_data = df[df['location_key'] == 'evergreen_area']['humidity'].dropna()
        
        if morrison_data.empty or evergreen_data.empty:
            return None
        
        # Average humidity at each location
        morrison_humidity = morrison_data.mean()
        evergreen_humidity = evergreen_data.mean()
        
        # Elevation difference: Evergreen (7,002 ft) - Morrison area (5,395 ft) = 1,607 ft
        elevation_diff_ft = 1607
        humidity_diff = evergreen_humidity - morrison_humidity
        
        # Convert to per 1000 ft
        gradient_per_1000ft = (humidity_diff / elevation_diff_ft) * 1000
        
        return gradient_per_1000ft
    
    def _calculate_overnight_cooling_efficiency(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate how efficiently the atmosphere cools overnight
        
        Compares evening vs early morning temperatures
        """
        evening_data = df[df['hour'] == 23]['temp_c'].dropna()
        morning_data = df[df['hour'].isin([5, 6])]['temp_c'].dropna()
        
        if evening_data.empty or morning_data.empty:
            return None
        
        evening_temp = evening_data.mean()
        morning_temp = morning_data.mean()
        
        # Cooling efficiency: larger negative values = more efficient cooling
        cooling_efficiency = (morning_temp - evening_temp)  # Negative = cooling
        
        return cooling_efficiency
    
    def _calculate_cloud_cover_stability_factor(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate cloud cover stability factor
        
        Clear skies enhance radiative cooling and stability
        Returns factor from 0 (cloudy) to 1 (clear)
        """
        cloud_data = df['cloudcover'].dropna()
        if cloud_data.empty:
            return None
        
        avg_cloud_cover = cloud_data.mean()
        
        # Convert cloud cover to stability factor (inverted)
        # 0% cloud = 1.0 stability factor
        # 100% cloud = 0.0 stability factor
        stability_factor = (100 - avg_cloud_cover) / 100
        
        return max(0.0, min(1.0, stability_factor))
    
    def _calculate_radiative_cooling_potential(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate radiative cooling potential
        
        Combines dewpoint depression and cloud cover for cooling assessment
        """
        dewpoint_depression = self._calculate_dewpoint_depression(df)
        cloud_stability = self._calculate_cloud_cover_stability_factor(df)
        
        if not dewpoint_depression or cloud_stability is None:
            return None
        
        # Radiative cooling potential combines dry air (high dewpoint depression)
        # with clear skies (high cloud stability factor)
        avg_depression = dewpoint_depression.get('avg', 0)
        
        # Normalize dewpoint depression (typical range 0-20°C)
        normalized_depression = min(avg_depression / 20.0, 1.0)
        
        # Combine factors (equal weighting)
        radiative_potential = (normalized_depression + cloud_stability) / 2.0
        
        return radiative_potential
    
    def _calculate_atmospheric_stability_index(self, dewpoint_depression: Dict, 
                                             humidity_gradient: Optional[float],
                                             cooling_efficiency: Optional[float],
                                             cloud_stability: Optional[float]) -> Optional[float]:
        """Calculate overall atmospheric stability index (0-1 scale)
        
        Combines multiple stability indicators into single metric
        """
        components = []
        weights = []
        
        # Dewpoint depression component (higher = more stable)
        if dewpoint_depression and 'avg' in dewpoint_depression:
            depression_score = min(dewpoint_depression['avg'] / 15.0, 1.0)  # Normalize to 0-1
            components.append(depression_score)
            weights.append(0.3)
        
        # Humidity gradient component (drier at altitude = more stable)
        if humidity_gradient is not None:
            # Negative gradient (drier at altitude) is more stable
            gradient_score = max(0, min(-humidity_gradient / 10.0, 1.0))
            components.append(gradient_score)
            weights.append(0.2)
        
        # Cooling efficiency component (more cooling = more stable)
        if cooling_efficiency is not None:
            # More negative = better cooling = higher stability
            cooling_score = max(0, min(-cooling_efficiency / 10.0, 1.0))
            components.append(cooling_score)
            weights.append(0.3)
        
        # Cloud cover component
        if cloud_stability is not None:
            components.append(cloud_stability)
            weights.append(0.2)
        
        if not components:
            return None
        
        # Weighted average
        total_weight = sum(weights[:len(components)])
        weighted_sum = sum(comp * weight for comp, weight in zip(components, weights))
        
        return weighted_sum / total_weight
    
    def _calculate_moisture_stability_score(self, df: pd.DataFrame) -> Optional[float]:
        """Calculate moisture-based stability score using available humidity data
        
        Considers humidity patterns and calculated dewpoint consistency
        """
        humidity_data = df['humidity'].dropna()
        temp_data = df['temp_c'].dropna()
        
        if humidity_data.empty or temp_data.empty:
            return None
        
        # Lower humidity variability = more stable
        humidity_stability = max(0, 1.0 - (humidity_data.std() / 50.0))
        
        # Calculate dewpoint for consistency check
        calculated_dewpoint = self._calculate_dewpoint_from_humidity(temp_data, humidity_data)
        dewpoint_stability = max(0, 1.0 - (calculated_dewpoint.std() / 10.0))
        
        # Combine humidity and dewpoint stability
        moisture_score = (humidity_stability + dewpoint_stability) / 2.0
        
        return moisture_score
        dewpoint_stability = max(0, 1.0 - (dewpoint_data.std() / 10.0))
        
        # Average humidity (lower = more stable for katabatic development)
        avg_humidity = humidity_data.mean()
        humidity_score = max(0, (100 - avg_humidity) / 100.0)
        
        # Combine components
        moisture_score = (humidity_stability * 0.3 + 
                         dewpoint_stability * 0.3 + 
                         humidity_score * 0.4)
        
        return moisture_score
    
    def analyze_stability_trends(self, start_date: str, end_date: str) -> Dict:
        """Analyze stability trends and correlations over time period"""
        stability_df = self.get_stability_metrics(start_date, end_date)
        
        if stability_df.empty:
            return {'error': 'No stability data available for analysis period'}
        
        analysis = {
            'period': f"{start_date} to {end_date}",
            'total_days': len(stability_df),
            'metrics_summary': {},
            'correlations': {},
            'stability_patterns': {}
        }
        
        # Summary statistics for each metric
        numeric_cols = stability_df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            if col != 'date':
                data = stability_df[col].dropna()
                if not data.empty:
                    analysis['metrics_summary'][col] = {
                        'mean': data.mean(),
                        'std': data.std(),
                        'min': data.min(),
                        'max': data.max(),
                        'data_availability_pct': (len(data) / len(stability_df)) * 100
                    }
        
        # Identify most stable conditions
        if 'atmospheric_stability_index' in stability_df.columns:
            stability_df_clean = stability_df.dropna(subset=['atmospheric_stability_index'])
            if not stability_df_clean.empty:
                high_stability_days = stability_df_clean[
                    stability_df_clean['atmospheric_stability_index'] >= 
                    stability_df_clean['atmospheric_stability_index'].quantile(0.75)
                ]
                
                analysis['stability_patterns'] = {
                    'high_stability_days': len(high_stability_days),
                    'avg_high_stability_index': high_stability_days['atmospheric_stability_index'].mean(),
                    'sample_high_stability_dates': high_stability_days['date'].head(5).tolist()
                }
        
        return analysis


if __name__ == "__main__":
    # Quick test
    analyzer = AtmosphericStabilityAnalyzer()
    
    # Test with recent data
    end_date = get_morrison_now().date().strftime('%Y-%m-%d')
    start_date = (get_morrison_now().date() - timedelta(days=7)).strftime('%Y-%m-%d')
    
    print(f"Testing atmospheric stability analysis from {start_date} to {end_date}")
    
    try:
        metrics = analyzer.get_stability_metrics(start_date, end_date)
        print(f"Computed stability metrics for {len(metrics)} days")
        
        if not metrics.empty:
            print("\nSample metrics:")
            print(metrics.head())
            
            # Show analysis summary
            analysis = analyzer.analyze_stability_trends(start_date, end_date)
            print(f"\nAnalysis summary:")
            print(f"- Total days analyzed: {analysis.get('total_days', 0)}")
            print(f"- Metrics computed: {len(analysis.get('metrics_summary', {}))}")
        
    except Exception as e:
        print(f"Error during testing: {e}")