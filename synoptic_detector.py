"""
Synoptic Pattern Detector
Identifies when regional weather systems override or disrupt katabatic wind patterns
Enhanced with atmospheric stability and pressure gradient analysis integration
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import sqlite3
from typing import Dict, List, Tuple, Optional

from database import WindDatabase
from timezone_utils import get_morrison_now

# Import new analyzers for enhanced synoptic detection
try:
    from atmospheric_stability_analyzer import AtmosphericStabilityAnalyzer
    from enhanced_pressure_analyzer import EnhancedPressureAnalyzer
    ENHANCED_ANALYSIS_AVAILABLE = True
except ImportError:
    ENHANCED_ANALYSIS_AVAILABLE = False
    logging.warning("Enhanced analysis modules not available - using basic synoptic detection only")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SynopticPatternDetector:
    """Detects synoptic (regional weather) patterns that disrupt katabatic flows"""
    
    def __init__(self):
        self.db = WindDatabase()
        
        # Initialize enhanced analyzers if available
        if ENHANCED_ANALYSIS_AVAILABLE:
            self.stability_analyzer = AtmosphericStabilityAnalyzer()
            self.pressure_analyzer = EnhancedPressureAnalyzer()
        else:
            self.stability_analyzer = None
            self.pressure_analyzer = None
        
    def analyze_synoptic_interference(self, date: str = None) -> Dict:
        """Analyze synoptic interference patterns for a given date or recent period"""
        if date is None:
            date = get_morrison_now().strftime('%Y-%m-%d')
            
        logger.info(f"Analyzing synoptic interference for {date}")
        
        analysis = {
            'target_date': date,
            'synoptic_indicators': {},
            'katabatic_disruption_risk': 0,
            'pattern_classification': '',
            'interference_timeline': {},
            'stability_assessment': {},
            'early_warning_signals': []
        }
        
        # Analyze multi-day pattern leading up to target date
        analysis['synoptic_indicators'] = self._detect_synoptic_indicators(date)
        analysis['pattern_classification'] = self._classify_weather_pattern(date)
        analysis['interference_timeline'] = self._analyze_interference_timeline(date)
        analysis['stability_assessment'] = self._assess_pattern_stability(date)
        analysis['early_warning_signals'] = self._identify_early_warning_signals(date)
        
        # Calculate overall disruption risk
        analysis['katabatic_disruption_risk'] = self._calculate_disruption_risk(analysis)
        
        return analysis

    def get_enhanced_analysis(self, target_date: str) -> Dict:
        """Get enhanced atmospheric analysis using stability and pressure data"""
        enhanced = {
            'atmospheric_stability': {},
            'pressure_gradients': {},
            'multi_factor_assessment': {},
            'prediction_confidence': 0
        }
        
        if not ENHANCED_ANALYSIS_AVAILABLE:
            enhanced['error'] = 'Enhanced analysis modules not available'
            return enhanced
        
        try:
            # Get 3-day analysis window
            end_date = target_date
            start_date = (datetime.strptime(target_date, '%Y-%m-%d') - timedelta(days=2)).strftime('%Y-%m-%d')
            
            # Atmospheric stability analysis
            if self.stability_analyzer:
                stability_metrics = self.stability_analyzer.get_stability_metrics(start_date, end_date)
                if not stability_metrics.empty:
                    target_stability = stability_metrics[stability_metrics['date'] == target_date]
                    if not target_stability.empty:
                        enhanced['atmospheric_stability'] = {
                            'stability_index': target_stability['atmospheric_stability_index'].iloc[0],
                            'dewpoint_depression': target_stability['dewpoint_depression_avg_c'].iloc[0],
                            'cooling_efficiency': target_stability['overnight_cooling_efficiency'].iloc[0],
                            'radiative_potential': target_stability['radiative_cooling_potential'].iloc[0]
                        }
            
            # Pressure gradient analysis
            if self.pressure_analyzer:
                pressure_metrics = self.pressure_analyzer.get_pressure_gradient_metrics(start_date, end_date)
                if not pressure_metrics.empty:
                    target_pressure = pressure_metrics[pressure_metrics['date'] == target_date]
                    if not target_pressure.empty:
                        enhanced['pressure_gradients'] = {
                            'avg_gradient': target_pressure['avg_pressure_gradient_mb'].iloc[0],
                            'gradient_variability': target_pressure['gradient_variability'].iloc[0],
                            'overnight_strengthening': target_pressure['overnight_gradient_strengthening'].iloc[0],
                            'morning_persistence': target_pressure['morning_gradient_persistence'].iloc[0],
                            'wave_indicators': target_pressure['pressure_wave_indicators'].iloc[0]
                        }
            
            # Multi-factor assessment
            enhanced['multi_factor_assessment'] = self._assess_multi_factor_katabatic_potential(enhanced)
            
        except Exception as e:
            logger.error(f"Error in enhanced atmospheric analysis: {e}")
            enhanced['error'] = str(e)
        
        return enhanced
    
    def _assess_multi_factor_katabatic_potential(self, enhanced_data: Dict) -> Dict:
        """Assess katabatic potential using multiple atmospheric factors"""
        assessment = {
            'overall_potential': 0,
            'limiting_factors': [],
            'enhancing_factors': [],
            'confidence_score': 0
        }
        
        potential_factors = []
        confidence_factors = []
        
        # Atmospheric stability factors
        stability_data = enhanced_data.get('atmospheric_stability', {})
        if stability_data:
            stability_index = stability_data.get('stability_index')
            if stability_index is not None:
                potential_factors.append(('stability', stability_index * 0.3))
                confidence_factors.append(0.25)
                
                if stability_index > 0.7:
                    assessment['enhancing_factors'].append('High atmospheric stability')
                elif stability_index < 0.3:
                    assessment['limiting_factors'].append('Low atmospheric stability')
            
            cooling_efficiency = stability_data.get('cooling_efficiency')
            if cooling_efficiency is not None and cooling_efficiency < -2.0:  # Good cooling
                potential_factors.append(('cooling', 0.2))
                assessment['enhancing_factors'].append('Efficient overnight cooling')
                confidence_factors.append(0.15)
            elif cooling_efficiency is not None and cooling_efficiency > -0.5:  # Poor cooling
                assessment['limiting_factors'].append('Poor overnight cooling')
        
        # Pressure gradient factors
        pressure_data = enhanced_data.get('pressure_gradients', {})
        if pressure_data:
            avg_gradient = pressure_data.get('avg_gradient')
            if avg_gradient is not None:
                # Positive gradient favors katabatic flow
                gradient_score = max(0, min(avg_gradient / 2.0, 1.0))  # Normalize
                potential_factors.append(('pressure_gradient', gradient_score * 0.25))
                confidence_factors.append(0.2)
                
                if avg_gradient > 0.5:
                    assessment['enhancing_factors'].append('Favorable pressure gradient')
                elif avg_gradient < -0.5:
                    assessment['limiting_factors'].append('Unfavorable pressure gradient')
            
            wave_indicators = pressure_data.get('wave_indicators')
            if wave_indicators is not None and wave_indicators > 0.5:
                assessment['limiting_factors'].append('Mountain wave interference detected')
                potential_factors.append(('wave_interference', -0.15))
            
            morning_persistence = pressure_data.get('morning_persistence')
            if morning_persistence is not None:
                potential_factors.append(('persistence', morning_persistence * 0.15))
                confidence_factors.append(0.1)
                
                if morning_persistence > 0.7:
                    assessment['enhancing_factors'].append('Good morning gradient persistence')
                elif morning_persistence < 0.3:
                    assessment['limiting_factors'].append('Poor morning gradient persistence')
        
        # Calculate overall potential (0-1 scale)
        if potential_factors:
            total_potential = sum(score for _, score in potential_factors)
            assessment['overall_potential'] = max(0, min(1, total_potential))
        
        # Calculate confidence score
        if confidence_factors:
            assessment['confidence_score'] = min(1, sum(confidence_factors))
        
        return assessment


# Backward compatibility alias for older test/import expectations
class SynopticDetector(SynopticPatternDetector):
    """Compatibility alias: legacy name referenced in older tests."""
    pass
    
    def _detect_synoptic_indicators(self, target_date: str) -> Dict:
        """Detect indicators of synoptic weather patterns"""
        indicators = {
            'pressure_changes': {},
            'wind_direction_patterns': {},
            'regional_flow_signals': {},
            'timing_indicators': {}
        }
        
        # Analyze 3-day period before target date
        end_date = datetime.strptime(target_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=3)
        
        # Get wind data for analysis period
        data = self.db.get_wind_data(
            start_date.strftime('%Y-%m-%d'), 
            target_date
        )
        
        if data.empty:
            return indicators
            
        # Add datetime parsing
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        data['hour'] = data['datetime_obj'].dt.hour
        data['date'] = data['datetime_obj'].dt.date
        
        # Analyze wind direction patterns
        indicators['wind_direction_patterns'] = self._analyze_direction_patterns(data)
        
        # Look for regional flow indicators
        indicators['regional_flow_signals'] = self._detect_regional_flow(data)
        
        # Analyze timing patterns that suggest synoptic vs katabatic
        indicators['timing_indicators'] = self._analyze_timing_patterns(data)
        
        return indicators
    
    def _analyze_direction_patterns(self, data: pd.DataFrame) -> Dict:
        """Analyze wind direction patterns for synoptic signatures"""
        if data.empty:
            return {}
            
        direction_analysis = {
            'daily_direction_trends': {},
            'synoptic_direction_dominance': 0,
            'direction_consistency_by_day': {},
            'cross_day_pattern_shifts': []
        }
        
        # Analyze by day
        for date in data['date'].unique():
            day_data = data[data['date'] == date]
            if day_data.empty:
                continue
                
            daily_directions = day_data['wind_direction'].dropna()
            if daily_directions.empty:
                continue
                
            # Calculate direction statistics for this day
            avg_direction = daily_directions.mean()
            direction_std = daily_directions.std()
            
            # Count direction types
            katabatic_count = len(daily_directions[(daily_directions >= 225) & (daily_directions <= 315)])
            southerly_count = len(daily_directions[(daily_directions >= 135) & (daily_directions <= 225)])
            easterly_count = len(daily_directions[(daily_directions >= 45) & (daily_directions <= 135)])
            
            total_count = len(daily_directions)
            
            synoptic_percentage = (southerly_count + easterly_count) / total_count * 100
            
            direction_analysis['daily_direction_trends'][str(date)] = {
                'avg_direction': avg_direction,
                'direction_std': direction_std,
                'katabatic_pct': (katabatic_count / total_count) * 100,
                'synoptic_pct': synoptic_percentage,
                'dominant_pattern': self._determine_daily_pattern(
                    katabatic_count, southerly_count, easterly_count, total_count
                )
            }
        
        # Calculate overall synoptic dominance
        synoptic_days = sum(1 for day_data in direction_analysis['daily_direction_trends'].values() 
                           if day_data['synoptic_pct'] > 50)
        total_days = len(direction_analysis['daily_direction_trends'])
        
        if total_days > 0:
            direction_analysis['synoptic_direction_dominance'] = (synoptic_days / total_days) * 100
        
        return direction_analysis
    
    def _determine_daily_pattern(self, katabatic: int, southerly: int, easterly: int, total: int) -> str:
        """Determine the dominant pattern for a single day"""
        if total == 0:
            return 'no_data'
            
        katabatic_pct = (katabatic / total) * 100
        southerly_pct = (southerly / total) * 100
        easterly_pct = (easterly / total) * 100
        
        if katabatic_pct >= 60:
            return 'katabatic_dominant'
        elif southerly_pct >= 50:
            return 'synoptic_southerly'
        elif easterly_pct >= 50:
            return 'synoptic_easterly'
        else:
            return 'mixed_patterns'
    
    def _detect_regional_flow(self, data: pd.DataFrame) -> Dict:
        """Detect indicators of regional weather system flow"""
        if data.empty:
            return {}
            
        regional_indicators = {
            'sustained_non_katabatic_periods': 0,
            'daytime_vs_nighttime_patterns': {},
            'gradient_flow_indicators': {},
            'system_persistence_signals': []
        }
        
        # Separate day vs night patterns
        day_data = data[data['hour'].between(8, 18)]  # 8am-6pm
        night_data = data[data['hour'].between(21, 23) | data['hour'].between(0, 5)]  # 9pm-5am
        
        if not day_data.empty and not night_data.empty:
            # Analyze day vs night direction patterns
            day_dirs = day_data['wind_direction'].dropna()
            night_dirs = night_data['wind_direction'].dropna()
            
            if not day_dirs.empty and not night_dirs.empty:
                day_avg_dir = day_dirs.mean()
                night_avg_dir = night_dirs.mean()
                
                # Calculate difference (handling circular nature)
                dir_diff = abs(day_avg_dir - night_avg_dir)
                if dir_diff > 180:
                    dir_diff = 360 - dir_diff
                
                regional_indicators['daytime_vs_nighttime_patterns'] = {
                    'day_avg_direction': day_avg_dir,
                    'night_avg_direction': night_avg_dir,
                    'direction_difference': dir_diff,
                    'pattern_consistency': 'high' if dir_diff < 30 else 'moderate' if dir_diff < 60 else 'low'
                }
                
                # If day and night directions are similar, it suggests regional flow
                if dir_diff < 45:
                    regional_indicators['system_persistence_signals'].append(
                        'Day/night direction similarity suggests persistent regional system'
                    )
        
        # Look for sustained non-katabatic periods (>6 hours)
        non_katabatic_periods = self._find_sustained_non_katabatic_periods(data)
        regional_indicators['sustained_non_katabatic_periods'] = len(non_katabatic_periods)
        
        if len(non_katabatic_periods) > 0:
            regional_indicators['system_persistence_signals'].append(
                f'Found {len(non_katabatic_periods)} sustained non-katabatic periods suggesting regional systems'
            )
        
        return regional_indicators
    
    def _find_sustained_non_katabatic_periods(self, data: pd.DataFrame) -> List[Dict]:
        """Find periods of sustained non-katabatic flow"""
        if data.empty:
            return []
            
        periods = []
        current_period = None
        
        for _, row in data.iterrows():
            wind_dir = row['wind_direction']
            
            # Check if this is non-katabatic direction
            is_non_katabatic = not (225 <= wind_dir <= 315) if pd.notna(wind_dir) else False
            
            if is_non_katabatic:
                if current_period is None:
                    current_period = {
                        'start': row['datetime_local'],
                        'start_hour': row['hour'],
                        'directions': [wind_dir],
                        'count': 1
                    }
                else:
                    current_period['directions'].append(wind_dir)
                    current_period['count'] += 1
            else:
                if current_period is not None and current_period['count'] >= 12:  # ~1 hour
                    current_period['end'] = row['datetime_local']
                    current_period['end_hour'] = row['hour']
                    current_period['avg_direction'] = np.mean(current_period['directions'])
                    periods.append(current_period)
                current_period = None
        
        # Check final period
        if current_period is not None and current_period['count'] >= 12:
            current_period['avg_direction'] = np.mean(current_period['directions'])
            periods.append(current_period)
            
        return periods
    
    def _analyze_timing_patterns(self, data: pd.DataFrame) -> Dict:
        """Analyze timing patterns to distinguish synoptic vs katabatic signatures"""
        if data.empty:
            return {}
            
        timing_analysis = {
            'morning_pattern_evolution': {},
            'overnight_consistency': {},
            'diurnal_vs_persistent_patterns': {}
        }
        
        # Focus on morning evolution (critical for detecting failures)
        morning_data = data[data['hour'].between(4, 8)]
        if not morning_data.empty:
            timing_analysis['morning_pattern_evolution'] = self._analyze_morning_evolution(morning_data)
        
        # Analyze overnight consistency
        overnight_data = data[data['hour'].between(22, 23) | data['hour'].between(0, 6)]
        if not overnight_data.empty:
            timing_analysis['overnight_consistency'] = self._analyze_overnight_consistency(overnight_data)
        
        return timing_analysis
    
    def _analyze_morning_evolution(self, morning_data: pd.DataFrame) -> Dict:
        """Analyze how wind patterns evolve during critical morning hours"""
        if morning_data.empty:
            return {}
            
        evolution = {}
        
        # Group by hour and analyze trends
        hourly_stats = []
        for hour in range(4, 9):
            hour_data = morning_data[morning_data['hour'] == hour]
            if not hour_data.empty:
                hourly_stats.append({
                    'hour': hour,
                    'avg_speed': hour_data['wind_speed'].mean(),
                    'avg_direction': hour_data['wind_direction'].mean(),
                    'katabatic_pct': len(hour_data[
                        (hour_data['wind_direction'] >= 225) & 
                        (hour_data['wind_direction'] <= 315)
                    ]) / len(hour_data) * 100
                })
        
        if len(hourly_stats) >= 3:
            # Calculate trends
            hours = [stat['hour'] for stat in hourly_stats]
            speeds = [stat['avg_speed'] for stat in hourly_stats]
            katabatic_pcts = [stat['katabatic_pct'] for stat in hourly_stats]
            
            speed_trend = np.polyfit(hours, speeds, 1)[0]
            direction_trend = np.polyfit(hours, katabatic_pcts, 1)[0]
            
            evolution = {
                'speed_trend_per_hour': speed_trend,
                'katabatic_percentage_trend': direction_trend,
                'pattern_sustainability': 'sustainable' if speed_trend > -1.0 and direction_trend > -5.0 else 'unsustainable',
                'early_failure_risk': 'high' if speed_trend < -2.0 or direction_trend < -10.0 else 'moderate' if speed_trend < -1.0 else 'low'
            }
        
        return evolution
    
    def _analyze_overnight_consistency(self, overnight_data: pd.DataFrame) -> Dict:
        """Analyze consistency of overnight wind patterns"""
        if overnight_data.empty:
            return {}
            
        directions = overnight_data['wind_direction'].dropna()
        speeds = overnight_data['wind_speed'].dropna()
        
        if directions.empty or speeds.empty:
            return {}
            
        consistency = {
            'direction_std': directions.std(),
            'speed_std': speeds.std(),
            'direction_consistency_score': self._calculate_direction_consistency(directions),
            'pattern_type': 'katabatic' if self._is_predominantly_katabatic(directions) else 'synoptic'
        }
        
        return consistency
    
    def _calculate_direction_consistency(self, directions: pd.Series) -> float:
        """Calculate direction consistency score (0-100)"""
        if directions.empty:
            return 0
            
        # Convert to radians for circular statistics
        directions_rad = np.radians(directions)
        avg_x = np.mean(np.cos(directions_rad))
        avg_y = np.mean(np.sin(directions_rad))
        
        # Calculate resultant vector magnitude
        consistency = np.sqrt(avg_x**2 + avg_y**2)
        return consistency * 100
    
    def _is_predominantly_katabatic(self, directions: pd.Series) -> bool:
        """Check if directions are predominantly katabatic"""
        if directions.empty:
            return False
            
        katabatic_count = len(directions[(directions >= 225) & (directions <= 315)])
        return (katabatic_count / len(directions)) > 0.6
    
    def _classify_weather_pattern(self, target_date: str) -> str:
        """Classify the overall weather pattern for the target period"""
        
        # Get 2-day analysis period
        end_date = datetime.strptime(target_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=2)
        
        data = self.db.get_wind_data(
            start_date.strftime('%Y-%m-%d'),
            target_date
        )
        
        if data.empty:
            return 'insufficient_data'
            
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        data['hour'] = data['datetime_obj'].dt.hour
        
        # Analyze direction patterns
        directions = data['wind_direction'].dropna()
        if directions.empty:
            return 'no_direction_data'
            
        # Count direction types
        katabatic_count = len(directions[(directions >= 225) & (directions <= 315)])
        southerly_count = len(directions[(directions >= 135) & (directions <= 225)])
        easterly_count = len(directions[(directions >= 45) & (directions <= 135)])
        
        total_count = len(directions)
        
        katabatic_pct = (katabatic_count / total_count) * 100
        southerly_pct = (southerly_count / total_count) * 100
        easterly_pct = (easterly_count / total_count) * 100
        
        # Analyze timing patterns
        night_data = data[data['hour'].between(21, 23) | data['hour'].between(0, 5)]
        day_data = data[data['hour'].between(8, 18)]
        
        night_katabatic_pct = 0
        day_katabatic_pct = 0
        
        if not night_data.empty:
            night_directions = night_data['wind_direction'].dropna()
            if not night_directions.empty:
                night_katabatic = len(night_directions[(night_directions >= 225) & (night_directions <= 315)])
                night_katabatic_pct = (night_katabatic / len(night_directions)) * 100
        
        if not day_data.empty:
            day_directions = day_data['wind_direction'].dropna()
            if not day_directions.empty:
                day_katabatic = len(day_directions[(day_directions >= 225) & (day_directions <= 315)])
                day_katabatic_pct = (day_katabatic / len(day_directions)) * 100
        
        # Classification logic
        if katabatic_pct >= 70 and night_katabatic_pct > day_katabatic_pct:
            return 'true_katabatic_dominant'
        elif katabatic_pct >= 50 and night_katabatic_pct >= 60:
            return 'katabatic_with_synoptic_influence'
        elif southerly_pct >= 50:
            return 'synoptic_southerly_dominant'
        elif easterly_pct >= 40:
            return 'synoptic_easterly_flow'
        elif katabatic_pct >= 30:
            return 'mixed_katabatic_synoptic'
        else:
            return 'synoptic_regional_dominant'
    
    def _analyze_interference_timeline(self, target_date: str) -> Dict:
        """Analyze when synoptic interference typically occurs"""
        
        timeline = {
            'interference_periods': [],
            'peak_interference_hours': [],
            'katabatic_window_prediction': {}
        }
        
        # Get 1-day analysis period
        data = self.db.get_wind_data(target_date, target_date)
        
        if data.empty:
            return timeline
            
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        data['hour'] = data['datetime_obj'].dt.hour
        
        # Analyze hour by hour
        hourly_interference = []
        for hour in range(24):
            hour_data = data[data['hour'] == hour]
            if not hour_data.empty:
                directions = hour_data['wind_direction'].dropna()
                if not directions.empty:
                    non_katabatic_pct = len(directions[
                        (directions < 225) | (directions > 315)
                    ]) / len(directions) * 100
                    
                    hourly_interference.append({
                        'hour': hour,
                        'interference_pct': non_katabatic_pct,
                        'sample_size': len(directions)
                    })
        
        # Identify peak interference periods
        for hour_data in hourly_interference:
            if hour_data['interference_pct'] > 70:
                timeline['peak_interference_hours'].append(hour_data['hour'])
        
        # Predict katabatic window
        low_interference_hours = [
            h['hour'] for h in hourly_interference 
            if h['interference_pct'] < 30 and h['sample_size'] >= 3
        ]
        
        if low_interference_hours:
            timeline['katabatic_window_prediction'] = {
                'favorable_hours': low_interference_hours,
                'best_window_start': min(low_interference_hours),
                'best_window_end': max(low_interference_hours)
            }
        
        return timeline
    
    def _assess_pattern_stability(self, target_date: str) -> Dict:
        """Assess the stability of wind patterns"""
        
        stability = {
            'overall_stability_score': 0,
            'direction_stability': 0,
            'speed_stability': 0,
            'temporal_consistency': 0,
            'sustainability_prediction': 'unknown'
        }
        
        data = self.db.get_wind_data(target_date, target_date)
        
        if data.empty:
            return stability
            
        # Calculate stability metrics
        directions = data['wind_direction'].dropna()
        speeds = data['wind_speed'].dropna()
        
        if not directions.empty:
            stability['direction_stability'] = self._calculate_direction_consistency(directions)
        
        if not speeds.empty:
            # Lower coefficient of variation = higher stability
            speed_cv = speeds.std() / speeds.mean() if speeds.mean() > 0 else 100
            stability['speed_stability'] = max(0, 100 - (speed_cv * 20))  # Scale to 0-100
        
        # Temporal consistency (how well patterns match expected katabatic timing)
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        data['hour'] = data['datetime_obj'].dt.hour
        
        night_data = data[data['hour'].between(21, 23) | data['hour'].between(0, 5)]
        morning_data = data[data['hour'].between(6, 8)]
        
        temporal_score = 0
        if not night_data.empty and not morning_data.empty:
            night_katabatic_pct = len(night_data[
                (night_data['wind_direction'] >= 225) & 
                (night_data['wind_direction'] <= 315)
            ]) / len(night_data) * 100
            
            morning_katabatic_pct = len(morning_data[
                (morning_data['wind_direction'] >= 225) & 
                (morning_data['wind_direction'] <= 315)
            ]) / len(morning_data) * 100
            
            # Good temporal consistency = high night katabatic, moderate morning katabatic
            if night_katabatic_pct >= 70 and morning_katabatic_pct >= 40:
                temporal_score = 80
            elif night_katabatic_pct >= 50:
                temporal_score = 60
            else:
                temporal_score = 30
        
        stability['temporal_consistency'] = temporal_score
        
        # Overall stability score
        stability['overall_stability_score'] = (
            stability['direction_stability'] * 0.4 +
            stability['speed_stability'] * 0.3 +
            stability['temporal_consistency'] * 0.3
        )
        
        # Sustainability prediction
        if stability['overall_stability_score'] >= 70:
            stability['sustainability_prediction'] = 'highly_sustainable'
        elif stability['overall_stability_score'] >= 50:
            stability['sustainability_prediction'] = 'moderately_sustainable'
        else:
            stability['sustainability_prediction'] = 'unsustainable'
        
        return stability
    
    def _identify_early_warning_signals(self, target_date: str) -> List[str]:
        """Identify early warning signals for pattern failure"""
        
        warnings = []
        
        # Get recent data for trend analysis
        end_date = datetime.strptime(target_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=1)
        
        data = self.db.get_wind_data(
            start_date.strftime('%Y-%m-%d'),
            target_date
        )
        
        if data.empty:
            warnings.append("Insufficient data for early warning analysis")
            return warnings
            
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        data['hour'] = data['datetime_obj'].dt.hour
        
        # Check for early morning rapid weakening
        morning_data = data[data['hour'].between(4, 8)]
        if not morning_data.empty and len(morning_data) >= 12:  # At least 1 hour of data
            speeds = morning_data['wind_speed'].values
            if len(speeds) >= 6:
                # Check for rapid decline pattern
                early_speeds = speeds[:len(speeds)//2]
                late_speeds = speeds[len(speeds)//2:]
                
                early_avg = np.mean(early_speeds)
                late_avg = np.mean(late_speeds)
                
                if early_avg > 12 and late_avg < early_avg * 0.7:
                    warnings.append("Rapid morning weakening detected - typical failure pattern")
        
        # Check for direction instability
        if not morning_data.empty:
            directions = morning_data['wind_direction'].dropna()
            if not directions.empty:
                direction_std = directions.std()
                if direction_std > 45:
                    warnings.append("High direction variability suggests synoptic interference")
        
        # Check for non-katabatic direction dominance during expected katabatic hours
        night_data = data[data['hour'].between(22, 23) | data['hour'].between(0, 5)]
        if not night_data.empty:
            night_directions = night_data['wind_direction'].dropna()
            if not night_directions.empty:
                katabatic_count = len(night_directions[
                    (night_directions >= 225) & (night_directions <= 315)
                ])
                katabatic_pct = (katabatic_count / len(night_directions)) * 100
                
                if katabatic_pct < 50:
                    warnings.append("Poor katabatic establishment overnight - synoptic patterns dominating")
        
        # Check for sustained high-speed non-katabatic winds
        strong_non_katabatic = data[
            (data['wind_speed'] >= 15) & 
            ((data['wind_direction'] < 225) | (data['wind_direction'] > 315))
        ]
        
        if not strong_non_katabatic.empty:
            if len(strong_non_katabatic) > len(data) * 0.3:
                warnings.append("Strong non-katabatic winds suggest active regional weather system")
        
        return warnings
    
    def _calculate_disruption_risk(self, analysis: Dict) -> float:
        """Calculate overall risk of katabatic disruption (0-100)"""
        
        risk_score = 0
        
        # Pattern classification risk
        pattern = analysis.get('pattern_classification', '')
        if 'synoptic' in pattern and 'dominant' in pattern:
            risk_score += 40
        elif 'synoptic_influence' in pattern:
            risk_score += 25
        elif 'mixed' in pattern:
            risk_score += 15
        
        # Stability assessment risk
        stability = analysis.get('stability_assessment', {})
        sustainability = stability.get('sustainability_prediction', 'unknown')
        
        if sustainability == 'unsustainable':
            risk_score += 30
        elif sustainability == 'moderately_sustainable':
            risk_score += 15
        
        # Early warning signals risk
        warnings = analysis.get('early_warning_signals', [])
        risk_score += min(len(warnings) * 10, 30)  # Max 30 points for warnings
        
        return min(risk_score, 100)
    
    def print_synoptic_analysis(self, analysis: Dict):
        """Print human-readable synoptic analysis"""
        target_date = analysis['target_date']
        pattern = analysis['pattern_classification']
        risk = analysis['katabatic_disruption_risk']
        
        print(f"🌤️ SYNOPTIC PATTERN ANALYSIS FOR {target_date}")
        print("=" * 55)
        
        print(f"\n📊 PATTERN CLASSIFICATION: {pattern.replace('_', ' ').title()}")
        
        if risk >= 70:
            risk_level = "🚨 VERY HIGH"
        elif risk >= 50:
            risk_level = "⚠️ HIGH"
        elif risk >= 30:
            risk_level = "🟡 MODERATE"
        else:
            risk_level = "✅ LOW"
            
        print(f"🎯 KATABATIC DISRUPTION RISK: {risk:.0f}% ({risk_level})")
        
        # Stability assessment
        stability = analysis.get('stability_assessment', {})
        sustainability = stability.get('sustainability_prediction', 'unknown')
        stability_score = stability.get('overall_stability_score', 0)
        
        print(f"🔄 PATTERN SUSTAINABILITY: {sustainability.replace('_', ' ').title()} ({stability_score:.0f}%)")
        
        # Early warning signals
        warnings = analysis.get('early_warning_signals', [])
        if warnings:
            print(f"\n⚠️ EARLY WARNING SIGNALS:")
            for warning in warnings:
                print(f"  • {warning}")
        else:
            print(f"\n✅ No significant warning signals detected")
        
        # Timeline analysis
        timeline = analysis.get('interference_timeline', {})
        katabatic_window = timeline.get('katabatic_window_prediction', {})
        
        if katabatic_window:
            favorable_hours = katabatic_window.get('favorable_hours', [])
            if favorable_hours:
                start_hour = min(favorable_hours)
                end_hour = max(favorable_hours)
                print(f"\n🕐 PREDICTED KATABATIC WINDOW: {start_hour:02d}:00 - {end_hour:02d}:00")
            else:
                print(f"\n❌ NO CLEAR KATABATIC WINDOW PREDICTED")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        if risk >= 70:
            print("  • HIGH RISK - Avoid planning sessions, synoptic patterns likely dominant")
            print("  • Monitor for rapid morning decline patterns")
        elif risk >= 50:
            print("  • MODERATE-HIGH RISK - Proceed with caution, have backup plans")
            print("  • Watch for early warning signs of pattern failure")
        elif risk >= 30:
            print("  • MODERATE RISK - Conditions may be mixed, monitor closely")
            print("  • Focus on predicted katabatic windows if available")
        else:
            print("  • LOW RISK - Favorable for katabatic development")
            print("  • Good sustainability expected if katabatic patterns establish")


def main():
    """Run synoptic pattern analysis"""
    detector = SynopticPatternDetector()
    
    # Analyze recent failed day
    today = get_morrison_now().strftime('%Y-%m-%d')
    print(f"Analyzing synoptic patterns for {today}...")
    
    analysis = detector.analyze_synoptic_interference(today)
    detector.print_synoptic_analysis(analysis)
    
    return analysis


if __name__ == "__main__":
    main()
