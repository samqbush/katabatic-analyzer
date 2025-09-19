#!/usr/bin/env python3
"""
Multi-Factor Katabatic Correlation Analysis

Combines atmospheric stability, pressure gradients, and synoptic pattern analysis
to identify the best predictors for excellent wind days. Provides correlation
analysis and prediction scoring for enhanced katabatic wind forecasting.

Uses existing analyzers: AtmosphericStabilityAnalyzer, EnhancedPressureAnalyzer,
and SynopticPatternDetector to provide comprehensive multi-variable analysis.
"""

import pandas as pd
import numpy as np
import sqlite3
import logging
import warnings
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

from config import DATABASE_CONFIG, ANALYSIS_CONFIG
from timezone_utils import get_morrison_now
from atmospheric_stability_analyzer import AtmosphericStabilityAnalyzer
from enhanced_pressure_analyzer import EnhancedPressureAnalyzer
from synoptic_detector import SynopticPatternDetector
from raw_dashboard_analyzer import RawDataCausationAnalyzer
from enhanced_temperature_calculator import EnhancedTemperatureDifferentialCalculator

logger = logging.getLogger(__name__)

# Suppress numpy warnings for correlation calculations with sparse data
warnings.filterwarnings('ignore', category=RuntimeWarning, module='numpy')


@dataclass
class PredictionFactors:
    """Container for all prediction factors for a single day"""
    date: str
    # Wind outcome (what we're trying to predict)
    morning_avg_wind_mph: Optional[float]
    strong_minutes: int
    wind_category: str
    is_excellent_day: bool
    
    # Atmospheric stability factors
    atmospheric_stability_index: Optional[float]
    dewpoint_depression_avg_c: Optional[float]
    overnight_cooling_efficiency: Optional[float]
    radiative_cooling_potential: Optional[float]
    moisture_stability_score: Optional[float]
    
    # Pressure gradient factors
    avg_pressure_gradient_mb: Optional[float]
    gradient_variability: Optional[float]
    overnight_gradient_strengthening: Optional[float]
    morning_gradient_persistence: Optional[float]
    pressure_wave_indicators: Optional[float]
    
    # Synoptic pattern factors
    synoptic_disruption_risk: Optional[float]
    katabatic_potential_score: Optional[float]
    pattern_confidence: Optional[float]
    
    # Temperature factors (for comparison)
    min_temp_differential_c: Optional[float]


class MultiFactorKatabacticAnalyzer:
    """Analyzes multiple meteorological factors to predict excellent wind days"""
    
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_CONFIG['path']
        
        # Initialize component analyzers
        self.stability_analyzer = AtmosphericStabilityAnalyzer(self.db_path)
        self.pressure_analyzer = EnhancedPressureAnalyzer(self.db_path)
        self.synoptic_detector = SynopticPatternDetector()
        self.wind_analyzer = RawDataCausationAnalyzer(self.db_path)
        self.enhanced_temp_calculator = EnhancedTemperatureDifferentialCalculator(self.db_path)
    
    def get_comprehensive_analysis(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Get comprehensive multi-factor analysis for date range
        
        Returns DataFrame with all factors plus wind outcomes for correlation analysis
        """
        logger.info(f"Computing comprehensive analysis from {start_date} to {end_date}")
        
        # Get wind data and classification
        wind_data = self.wind_analyzer.get_morning_wind_metrics(start_date, end_date)
        if wind_data.empty:
            logger.warning("No wind data available for analysis period")
            return pd.DataFrame()
        
        # Classify wind days
        wind_classified = self.wind_analyzer.classify_good_wind_days(wind_data)
        
        # Get atmospheric stability data
        stability_data = self.stability_analyzer.get_stability_metrics(start_date, end_date)
        
        # Get pressure gradient data
        pressure_data = self.pressure_analyzer.get_pressure_gradient_metrics(start_date, end_date)
        
        # Get temperature data for comparison
        overnight_data = self.wind_analyzer.get_overnight_metrics(start_date, end_date)
        
        # Combine all data
        comprehensive_df = self._merge_all_factors(
            wind_classified, stability_data, pressure_data, overnight_data, start_date, end_date
        )
        
        return comprehensive_df
    
    def _merge_all_factors(self, wind_df: pd.DataFrame, stability_df: pd.DataFrame, 
                          pressure_df: pd.DataFrame, overnight_df: pd.DataFrame,
                          start_date: str, end_date: str) -> pd.DataFrame:
        """Merge all factor data into comprehensive DataFrame"""
        
        # Start with wind data as base
        merged = wind_df.copy()
        
        # Merge stability data
        if not stability_df.empty:
            merged = pd.merge(merged, stability_df, on='date', how='left')
        
        # Merge pressure data
        if not pressure_df.empty:
            merged = pd.merge(merged, pressure_df, on='date', how='left')
        
        # Merge overnight temperature data (baseline)
        if not overnight_df.empty:
            temp_subset = overnight_df[['date', 'min_temp_differential_c']].copy()
            merged = pd.merge(merged, temp_subset, on='date', how='left')
        
        # Add enhanced temperature metrics
        try:
            enhanced_temp_metrics = self.enhanced_temp_calculator.calculate_enhanced_temperature_metrics(start_date, end_date)
            if not enhanced_temp_metrics.empty:
                # Convert date column for merging
                enhanced_temp_metrics['date_str'] = enhanced_temp_metrics['date'].dt.strftime('%Y-%m-%d')
                
                # Select key enhanced temperature factors for correlation
                key_temp_factors = [
                    'evergreen_overnight_cooling_c',
                    'mean_elevation_temp_diff_c',
                    'overnight_elevation_diff_mean',
                    'elevation_gradient_c_per_1000ft',
                    'elevation_cooling_differential',
                    'temperature_inversion_percentage',
                    'morning_elevation_diff_mean',
                    'relative_cooling_efficiency'
                ]
                
                # Filter to available factors
                available_temp_factors = [col for col in key_temp_factors if col in enhanced_temp_metrics.columns]
                enhanced_temp_subset = enhanced_temp_metrics[['date_str'] + available_temp_factors].copy()
                
                # Merge with main dataset
                merged = pd.merge(merged, enhanced_temp_subset, left_on='date', right_on='date_str', how='left')
                
                # Drop the temporary date column
                if 'date_str' in merged.columns:
                    merged = merged.drop('date_str', axis=1)
                
                logger.info(f"Added {len(available_temp_factors)} enhanced temperature factors to analysis")
        except Exception as e:
            logger.warning(f"Could not add enhanced temperature metrics: {e}")
        
        # Add synoptic analysis for each date
        synoptic_data = []
        for _, row in merged.iterrows():
            date = row['date']
            try:
                enhanced_analysis = self.synoptic_detector.get_enhanced_analysis(date)
                
                synoptic_data.append({
                    'date': date,
                    'synoptic_disruption_risk': None,  # Would need full analysis
                    'katabatic_potential_score': enhanced_analysis.get('multi_factor_assessment', {}).get('overall_potential'),
                    'pattern_confidence': enhanced_analysis.get('multi_factor_assessment', {}).get('confidence_score')
                })
            except Exception as e:
                logger.debug(f"Could not get synoptic analysis for {date}: {e}")
                synoptic_data.append({
                    'date': date,
                    'synoptic_disruption_risk': None,
                    'katabatic_potential_score': None,
                    'pattern_confidence': None
                })
        
        synoptic_df = pd.DataFrame(synoptic_data)
        merged = pd.merge(merged, synoptic_df, on='date', how='left')
        
        return merged
    
    def compute_factor_correlations(self, comprehensive_df: pd.DataFrame) -> Dict[str, Dict]:
        """Compute correlations between meteorological factors and wind outcomes"""
        
        if comprehensive_df.empty:
            return {'error': 'No data available for correlation analysis'}
        
        # Define factor groups for analysis
        atmospheric_factors = [
            'atmospheric_stability_index', 'dewpoint_depression_avg_c', 
            'overnight_cooling_efficiency', 'radiative_cooling_potential', 'moisture_stability_score'
        ]
        
        pressure_factors = [
            'avg_pressure_gradient_mb', 'gradient_variability', 
            'overnight_gradient_strengthening', 'morning_gradient_persistence', 'pressure_wave_indicators'
        ]
        
        synoptic_factors = [
            'katabatic_potential_score', 'pattern_confidence'
        ]
        
        temperature_factors = ['min_temp_differential_c']
        
        # Wind outcome variables - these should NOT be used as predictors!
        wind_outcomes = ['morning_avg_wind_mph', 'strong_minutes', 'is_good_wind_day']
        
        # Define meteorological factors that can actually predict wind (exclude wind outcomes)
        meteorological_predictors = [
            'atmospheric_stability_index', 'dewpoint_depression_avg_c', 
            'overnight_cooling_efficiency', 'radiative_cooling_potential', 'moisture_stability_score',
            'avg_pressure_gradient_mb', 'gradient_variability', 
            'overnight_gradient_strengthening', 'morning_gradient_persistence', 'pressure_wave_indicators',
            'katabatic_potential_score', 'pattern_confidence',
            'min_temp_differential_c'
        ]
        
        correlations = {
            'atmospheric_factors': self._compute_factor_group_correlations(
                comprehensive_df, atmospheric_factors, wind_outcomes
            ),
            'pressure_factors': self._compute_factor_group_correlations(
                comprehensive_df, pressure_factors, wind_outcomes
            ),
            'synoptic_factors': self._compute_factor_group_correlations(
                comprehensive_df, synoptic_factors, wind_outcomes
            ),
            'temperature_factors': self._compute_factor_group_correlations(
                comprehensive_df, temperature_factors, wind_outcomes
            ),
            'summary': self._create_correlation_summary(comprehensive_df, wind_outcomes)
        }
        
        return correlations
    
    def _compute_factor_group_correlations(self, df: pd.DataFrame, factors: List[str], 
                                         outcomes: List[str]) -> Dict:
        """Compute correlations for a specific group of factors"""
        group_correlations = {}
        
        for factor in factors:
            if factor not in df.columns:
                continue
                
            factor_correlations = {}
            
            for outcome in outcomes:
                if outcome not in df.columns:
                    continue
                
                # Get clean data for correlation
                clean_data = df[[factor, outcome]].dropna()
                
                if len(clean_data) < 3:
                    factor_correlations[outcome] = {
                        'correlation': None,
                        'p_value': None,
                        'sample_size': len(clean_data),
                        'note': 'Insufficient data'
                    }
                    continue
                
                try:
                    # Check for variance before computing correlation
                    factor_var = clean_data[factor].var()
                    outcome_var = clean_data[outcome].var()
                    
                    if factor_var == 0 or outcome_var == 0 or pd.isna(factor_var) or pd.isna(outcome_var):
                        factor_correlations[outcome] = {
                            'correlation': 0.0,
                            'sample_size': len(clean_data),
                            'strength': 'No Variance',
                            'data_availability_pct': (len(clean_data) / len(df)) * 100,
                            'note': 'One or both variables have zero variance'
                        }
                        continue
                    
                    # Suppress warnings for this specific calculation
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        
                        # For binary outcomes (is_good_wind_day), use point-biserial correlation
                        if outcome == 'is_good_wind_day':
                            correlation = self._point_biserial_correlation(
                                clean_data[factor], clean_data[outcome]
                            )
                        else:
                            correlation = clean_data[factor].corr(clean_data[outcome])
                    
                    # Handle NaN correlations
                    if pd.isna(correlation):
                        correlation = 0.0
                    
                    factor_correlations[outcome] = {
                        'correlation': correlation,
                        'sample_size': len(clean_data),
                        'strength': self._interpret_correlation_strength(correlation),
                        'data_availability_pct': (len(clean_data) / len(df)) * 100
                    }
                    
                except Exception as e:
                    factor_correlations[outcome] = {
                        'correlation': None,
                        'error': str(e),
                        'sample_size': len(clean_data)
                    }
            
            group_correlations[factor] = factor_correlations
        
        return group_correlations
    
    def _point_biserial_correlation(self, continuous_var: pd.Series, binary_var: pd.Series) -> float:
        """Calculate point-biserial correlation between continuous and binary variables"""
        try:
            # Group continuous variable by binary variable
            group_0 = continuous_var[binary_var == 0]
            group_1 = continuous_var[binary_var == 1]
            
            if len(group_0) == 0 or len(group_1) == 0:
                return 0.0
            
            # Calculate means
            mean_0 = group_0.mean()
            mean_1 = group_1.mean()
            
            # Handle NaN means
            if pd.isna(mean_0) or pd.isna(mean_1):
                return 0.0
            
            # Calculate overall standard deviation
            overall_std = continuous_var.std()
            
            if overall_std == 0 or pd.isna(overall_std):
                return 0.0
            
            # Calculate proportions
            n = len(continuous_var)
            n_1 = len(group_1)
            n_0 = len(group_0)
            
            if n <= 1:
                return 0.0
            
            # Point-biserial correlation formula
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                r_pb = ((mean_1 - mean_0) / overall_std) * np.sqrt((n_1 * n_0) / (n * (n - 1)))
            
            # Handle potential NaN result
            if pd.isna(r_pb):
                return 0.0
                
            return r_pb
            
        except Exception as e:
            logger.debug(f"Error in point-biserial correlation: {e}")
            return 0.0
    
    def _interpret_correlation_strength(self, correlation: Optional[float]) -> str:
        """Interpret correlation strength"""
        if correlation is None:
            return 'N/A'
        
        abs_corr = abs(correlation)
        
        if abs_corr >= 0.7:
            return 'Very Strong'
        elif abs_corr >= 0.5:
            return 'Strong'
        elif abs_corr >= 0.3:
            return 'Moderate'
        elif abs_corr >= 0.1:
            return 'Weak'
        else:
            return 'Very Weak'
    
    def _create_correlation_summary(self, df: pd.DataFrame, outcomes: List[str]) -> Dict:
        """Create summary of top correlations across all factors"""
        
        # Only use meteorological factors as predictors (exclude wind outcomes and derived metrics)
        meteorological_factors = [
            'atmospheric_stability_index', 'dewpoint_depression_avg_c', 
            'overnight_cooling_efficiency', 'radiative_cooling_potential', 'moisture_stability_score',
            'avg_pressure_gradient_mb', 'gradient_variability', 
            'overnight_gradient_strengthening', 'morning_gradient_persistence', 'pressure_wave_indicators',
            'katabatic_potential_score', 'pattern_confidence',
            'min_temp_differential_c',
            # Enhanced temperature factors
            'evergreen_overnight_cooling_c',
            'mean_elevation_temp_diff_c',
            'overnight_elevation_diff_mean',
            'elevation_gradient_c_per_1000ft',
            'elevation_cooling_differential',
            'temperature_inversion_percentage',
            'morning_elevation_diff_mean',
            'relative_cooling_efficiency'
        ]
        
        # Filter to only factors that exist in the dataframe
        available_factors = [col for col in meteorological_factors if col in df.columns]
        
        summary = {
            'top_excellent_day_predictors': [],
            'top_wind_speed_predictors': [],
            'top_strong_minutes_predictors': [],
            'data_summary': {}
        }
        
        # Analyze correlations with each outcome
        for outcome in outcomes:
            if outcome not in df.columns:
                continue
                
            correlations = []
            
            for factor in available_factors:
                clean_data = df[[factor, outcome]].dropna()
                
                if len(clean_data) < 5:  # Need minimum data
                    continue
                
                try:
                    if outcome == 'is_good_wind_day':
                        corr = self._point_biserial_correlation(clean_data[factor], clean_data[outcome])
                    else:
                        corr = clean_data[factor].corr(clean_data[outcome])
                    
                    if corr is not None and not np.isnan(corr):
                        correlations.append({
                            'factor': factor,
                            'correlation': corr,
                            'abs_correlation': abs(corr),
                            'sample_size': len(clean_data),
                            'data_coverage_pct': (len(clean_data) / len(df)) * 100
                        })
                        
                except Exception:
                    continue
            
            # Sort by absolute correlation strength
            correlations.sort(key=lambda x: x['abs_correlation'], reverse=True)
            
            # Store top predictors
            if outcome == 'is_good_wind_day':
                summary['top_excellent_day_predictors'] = correlations[:5]
            elif outcome == 'morning_avg_wind_mph':
                summary['top_wind_speed_predictors'] = correlations[:5]
            elif outcome == 'strong_minutes':
                summary['top_strong_minutes_predictors'] = correlations[:5]
        
        # Data summary
        summary['data_summary'] = {
            'total_days': len(df),
            'excellent_days': df['is_good_wind_day'].sum() if 'is_good_wind_day' in df.columns else 0,
            'date_range': f"{df['date'].min()} to {df['date'].max()}" if 'date' in df.columns else 'N/A',
            'factor_coverage': {
                factor: f"{(df[factor].notna().sum() / len(df)) * 100:.1f}%" 
                for factor in available_factors[:10]  # Top 10 meteorological factors
                if factor in df.columns
            }
        }
        
        return summary
    
    def create_prediction_model(self, comprehensive_df: pd.DataFrame) -> Dict:
        """Create simple prediction model based on top correlations"""
        
        correlations = self.compute_factor_correlations(comprehensive_df)
        summary = correlations.get('summary', {})
        
        # Get top predictors for excellent days
        top_predictors = summary.get('top_excellent_day_predictors', [])
        
        if not top_predictors:
            return {'error': 'No valid predictors found for excellent day prediction'}
        
        # Create weighted prediction model using top 3-5 factors
        model_factors = top_predictors[:5]  # Use top 5 factors
        
        model = {
            'factors': model_factors,
            'prediction_formula': 'Weighted sum of normalized factor scores',
            'factor_weights': {},
            'expected_accuracy': 'To be determined through validation'
        }
        
        # Calculate weights based on correlation strength
        total_abs_correlation = sum(factor['abs_correlation'] for factor in model_factors)
        
        for factor in model_factors:
            weight = factor['abs_correlation'] / total_abs_correlation
            model['factor_weights'][factor['factor']] = {
                'weight': weight,
                'correlation': factor['correlation'],
                'strength': self._interpret_correlation_strength(factor['correlation'])
            }
        
        return model
    
    def predict_excellent_day_probability(self, date: str, model: Dict) -> Dict:
        """Predict probability of excellent day using the prediction model"""
        
        if 'factors' not in model:
            return {'error': 'Invalid prediction model provided'}
        
        try:
            # Get all factor data for the target date
            comprehensive_data = self.get_comprehensive_analysis(date, date)
            
            if comprehensive_data.empty:
                return {'error': f'No data available for {date}'}
            
            target_row = comprehensive_data.iloc[0]
            
            prediction = {
                'date': date,
                'probability': 0,
                'contributing_factors': {},
                'confidence': 0,
                'notes': []
            }
            
            total_weight = 0
            weighted_score = 0
            available_factors = 0
            
            for factor_info in model['factors']:
                factor_name = factor_info['factor']
                weight = model['factor_weights'][factor_name]['weight']
                correlation = model['factor_weights'][factor_name]['correlation']
                
                if factor_name in target_row and pd.notna(target_row[factor_name]):
                    factor_value = target_row[factor_name]
                    
                    # Normalize factor value (simple z-score approach would require population stats)
                    # For now, use simple scaling based on expected ranges
                    normalized_value = self._normalize_factor_value(factor_name, factor_value)
                    
                    # Apply correlation direction
                    if correlation > 0:
                        factor_score = normalized_value
                    else:
                        factor_score = 1 - normalized_value
                    
                    weighted_score += factor_score * weight
                    total_weight += weight
                    available_factors += 1
                    
                    prediction['contributing_factors'][factor_name] = {
                        'value': factor_value,
                        'normalized_score': factor_score,
                        'weight': weight,
                        'contribution': factor_score * weight
                    }
                else:
                    prediction['notes'].append(f'Missing data for {factor_name}')
            
            if total_weight > 0:
                prediction['probability'] = weighted_score / total_weight
                prediction['confidence'] = available_factors / len(model['factors'])
            else:
                prediction['probability'] = 0
                prediction['confidence'] = 0
                prediction['notes'].append('No factor data available for prediction')
            
            return prediction
            
        except Exception as e:
            return {'error': f'Prediction error: {e}'}
    
    def _normalize_factor_value(self, factor_name: str, value: float) -> float:
        """Normalize factor value to 0-1 range based on expected ranges"""
        
        # Define expected ranges for different factor types
        ranges = {
            'atmospheric_stability_index': (0, 1),
            'dewpoint_depression_avg_c': (0, 20),
            'overnight_cooling_efficiency': (-10, 0),
            'radiative_cooling_potential': (0, 1),
            'avg_pressure_gradient_mb': (-2, 2),
            'gradient_variability': (0, 2),
            'overnight_gradient_strengthening': (-1, 1),
            'morning_gradient_persistence': (0, 1),
            'katabatic_potential_score': (0, 1),
            'pattern_confidence': (0, 1),
            'min_temp_differential_c': (-15, 0)
        }
        
        if factor_name in ranges:
            min_val, max_val = ranges[factor_name]
            normalized = (value - min_val) / (max_val - min_val)
            return max(0, min(1, normalized))  # Clamp to 0-1
        else:
            # Default normalization for unknown factors
            return 0.5


if __name__ == "__main__":
    # Quick test
    analyzer = MultiFactorKatabacticAnalyzer()
    
    # Test with recent data
    end_date = get_morrison_now().date().strftime('%Y-%m-%d')
    start_date = (get_morrison_now().date() - timedelta(days=14)).strftime('%Y-%m-%d')
    
    print(f"Testing multi-factor analysis from {start_date} to {end_date}")
    
    try:
        # Get comprehensive analysis
        comprehensive_data = analyzer.get_comprehensive_analysis(start_date, end_date)
        print(f"Analyzed {len(comprehensive_data)} days")
        
        if not comprehensive_data.empty:
            print(f"Available factors: {list(comprehensive_data.columns)}")
            
            # Compute correlations
            correlations = analyzer.compute_factor_correlations(comprehensive_data)
            print(f"\nTop predictors for excellent days:")
            
            top_predictors = correlations.get('summary', {}).get('top_excellent_day_predictors', [])
            for i, predictor in enumerate(top_predictors[:3], 1):
                print(f"{i}. {predictor['factor']}: r={predictor['correlation']:.3f} ({predictor['abs_correlation']:.3f})")
        
    except Exception as e:
        print(f"Error during testing: {e}")