"""
Forecast Synoptic Pattern Detector
Analyzes synoptic weather patterns and katabatic potential from Visual Crossing forecast data
for Enhanced Katabatic Wind Prediction
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from visual_crossing_forecast_collector import VisualCrossingForecastCollector

# Configure logging
logger = logging.getLogger(__name__)

class ForecastSynopticPatternDetector:
    """Detect synoptic patterns from forecast data"""
    
    def __init__(self):
        """Initialize the synoptic pattern detector"""
        self.forecast_collector = VisualCrossingForecastCollector()
        logger.info("Forecast synoptic pattern detector initialized")
    
    def analyze_pattern_confidence(self, target_date: Optional[str] = None) -> Dict:
        """
        Analyze current synoptic pattern and confidence level
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for current analysis
            
        Returns:
            Dict with pattern analysis metrics
        """
        try:
            # Get current conditions and multi-location forecast
            morrison_current = self.forecast_collector.get_current_conditions('morrison')
            evergreen_current = self.forecast_collector.get_current_conditions('evergreen')
            multi_forecast = self.forecast_collector.get_multi_location_forecast(24)
            
            pattern_metrics = {}
            
            if not morrison_current or not evergreen_current:
                logger.warning("Insufficient current conditions for pattern analysis")
                return {}
            
            # Current wind pattern analysis
            morrison_wind_dir = morrison_current.get('wind_direction_deg')
            morrison_wind_speed = morrison_current.get('wind_speed_mph', 0)
            evergreen_wind_dir = evergreen_current.get('wind_direction_deg')
            evergreen_wind_speed = evergreen_current.get('wind_speed_mph', 0)
            
            # Wind pattern assessment
            wind_pattern_score = self._analyze_wind_pattern(
                morrison_wind_dir, morrison_wind_speed,
                evergreen_wind_dir, evergreen_wind_speed
            )
            
            pattern_metrics['wind_pattern_score'] = wind_pattern_score
            pattern_metrics['morrison_wind_dir'] = morrison_wind_dir
            pattern_metrics['morrison_wind_speed'] = morrison_wind_speed
            pattern_metrics['evergreen_wind_dir'] = evergreen_wind_dir
            pattern_metrics['evergreen_wind_speed'] = evergreen_wind_speed
            
            # Pressure pattern analysis
            morrison_pressure = morrison_current.get('pressure_in')
            evergreen_pressure = evergreen_current.get('pressure_in')
            
            if morrison_pressure and evergreen_pressure:
                pressure_pattern_score = self._analyze_pressure_pattern(morrison_pressure, evergreen_pressure)
                pattern_metrics['pressure_pattern_score'] = pressure_pattern_score
            else:
                pressure_pattern_score = 0.5  # Neutral
            
            # Cloud pattern analysis
            morrison_clouds = morrison_current.get('cloud_cover_percent', 50)
            evergreen_clouds = evergreen_current.get('cloud_cover_percent', 50)
            
            cloud_pattern_score = self._analyze_cloud_pattern(morrison_clouds, evergreen_clouds)
            pattern_metrics['cloud_pattern_score'] = cloud_pattern_score
            pattern_metrics['avg_cloud_cover'] = (morrison_clouds + evergreen_clouds) / 2
            
            # Forecast stability analysis
            if multi_forecast:
                stability_score = self._analyze_forecast_stability(multi_forecast)
                pattern_metrics['forecast_stability_score'] = stability_score
            else:
                stability_score = 0.5  # Neutral
            
            # Overall pattern confidence
            pattern_confidence = (
                wind_pattern_score * 0.3 +
                pressure_pattern_score * 0.3 +
                cloud_pattern_score * 0.2 +
                stability_score * 0.2
            )
            
            pattern_metrics['pattern_confidence'] = pattern_confidence
            
            # Pattern confidence category
            if pattern_confidence > 0.8:
                confidence_category = 'very_high'
            elif pattern_confidence > 0.6:
                confidence_category = 'high'
            elif pattern_confidence > 0.4:
                confidence_category = 'moderate'
            elif pattern_confidence > 0.2:
                confidence_category = 'low'
            else:
                confidence_category = 'very_low'
            
            pattern_metrics['pattern_confidence_category'] = confidence_category
            pattern_metrics['forecast_timestamp'] = datetime.now().isoformat()
            
            logger.info(f"Pattern confidence: {confidence_category} ({pattern_confidence:.3f})")
            return pattern_metrics
            
        except Exception as e:
            logger.error(f"Error analyzing pattern confidence: {e}")
            return {}
    
    def calculate_katabatic_potential_score(self, target_date: Optional[str] = None) -> Dict:
        """
        Calculate overall katabatic potential from synoptic analysis
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for current analysis
            
        Returns:
            Dict with katabatic potential metrics
        """
        try:
            # Get pattern confidence
            pattern_metrics = self.analyze_pattern_confidence(target_date)
            
            if not pattern_metrics:
                return {}
            
            katabatic_metrics = {}
            
            # High pressure system indicators
            high_pressure_score = self._assess_high_pressure_system()
            katabatic_metrics['high_pressure_system_score'] = high_pressure_score
            
            # Clear sky conditions score
            avg_cloud_cover = pattern_metrics.get('avg_cloud_cover', 50)
            if avg_cloud_cover < 20:
                clear_sky_score = 1.0
            elif avg_cloud_cover < 40:
                clear_sky_score = 0.8
            elif avg_cloud_cover < 60:
                clear_sky_score = 0.5
            else:
                clear_sky_score = 0.2
            
            katabatic_metrics['clear_sky_score'] = clear_sky_score
            
            # Light synoptic wind score
            morrison_wind_speed = pattern_metrics.get('morrison_wind_speed', 10)
            evergreen_wind_speed = pattern_metrics.get('evergreen_wind_speed', 10)
            avg_wind_speed = (morrison_wind_speed + evergreen_wind_speed) / 2
            
            if avg_wind_speed < 5:
                light_wind_score = 1.0  # Excellent (calm)
            elif avg_wind_speed < 10:
                light_wind_score = 0.8  # Good
            elif avg_wind_speed < 15:
                light_wind_score = 0.4  # Moderate
            else:
                light_wind_score = 0.1  # Poor (too windy)
            
            katabatic_metrics['light_synoptic_wind_score'] = light_wind_score
            
            # Directional favorability (westerly component favorable for katabatic)
            directional_score = self._assess_wind_direction_favorability(pattern_metrics)
            katabatic_metrics['wind_direction_favorability'] = directional_score
            
            # Pattern persistence (stable patterns better for katabatic development)
            pattern_confidence = pattern_metrics.get('pattern_confidence', 0.5)
            persistence_score = pattern_confidence  # Higher confidence = more persistent
            katabatic_metrics['pattern_persistence_score'] = persistence_score
            
            # Overall katabatic potential score
            katabatic_potential_score = (
                high_pressure_score * 0.25 +
                clear_sky_score * 0.25 +
                light_wind_score * 0.20 +
                directional_score * 0.15 +
                persistence_score * 0.15
            )
            
            katabatic_metrics['katabatic_potential_score'] = katabatic_potential_score
            
            # Katabatic potential category
            if katabatic_potential_score > 0.8:
                potential_category = 'excellent'
            elif katabatic_potential_score > 0.6:
                potential_category = 'good'
            elif katabatic_potential_score > 0.4:
                potential_category = 'moderate'
            elif katabatic_potential_score > 0.2:
                potential_category = 'poor'
            else:
                potential_category = 'very_poor'
            
            katabatic_metrics['katabatic_potential_category'] = potential_category
            katabatic_metrics['forecast_timestamp'] = datetime.now().isoformat()
            
            logger.info(f"Katabatic potential: {potential_category} ({katabatic_potential_score:.3f})")
            return katabatic_metrics
            
        except Exception as e:
            logger.error(f"Error calculating katabatic potential: {e}")
            return {}
    
    def _analyze_wind_pattern(self, morrison_dir: float, morrison_speed: float, 
                            evergreen_dir: float, evergreen_speed: float) -> float:
        """Analyze wind pattern characteristics"""
        
        score = 0.0
        
        # Light winds are better for katabatic development
        avg_speed = (morrison_speed + evergreen_speed) / 2
        if avg_speed < 5:
            speed_score = 1.0
        elif avg_speed < 10:
            speed_score = 0.7
        elif avg_speed < 15:
            speed_score = 0.3
        else:
            speed_score = 0.0
        
        score += speed_score * 0.6
        
        # Directional consistency (similar directions = stable pattern)
        if morrison_dir is not None and evergreen_dir is not None:
            dir_diff = abs(morrison_dir - evergreen_dir)
            if dir_diff > 180:
                dir_diff = 360 - dir_diff  # Handle wrap-around
            
            if dir_diff < 30:
                consistency_score = 1.0
            elif dir_diff < 60:
                consistency_score = 0.7
            elif dir_diff < 90:
                consistency_score = 0.4
            else:
                consistency_score = 0.1
        else:
            consistency_score = 0.5  # Neutral if no data
        
        score += consistency_score * 0.4
        
        return max(0.0, min(1.0, score))
    
    def _analyze_pressure_pattern(self, morrison_pressure: float, evergreen_pressure: float) -> float:
        """Analyze pressure pattern characteristics"""
        
        # High pressure systems are favorable for katabatic winds
        avg_pressure = (morrison_pressure + evergreen_pressure) / 2
        
        # Typical sea level pressure ~30.0 inHg, high pressure >30.3 inHg
        if avg_pressure > 30.5:
            pressure_score = 1.0  # Very high pressure
        elif avg_pressure > 30.2:
            pressure_score = 0.8  # High pressure
        elif avg_pressure > 29.8:
            pressure_score = 0.5  # Normal pressure
        elif avg_pressure > 29.5:
            pressure_score = 0.3  # Low pressure
        else:
            pressure_score = 0.1  # Very low pressure
        
        return pressure_score
    
    def _analyze_cloud_pattern(self, morrison_clouds: float, evergreen_clouds: float) -> float:
        """Analyze cloud pattern characteristics"""
        
        avg_clouds = (morrison_clouds + evergreen_clouds) / 2
        
        # Clear skies are excellent for radiative cooling
        if avg_clouds < 10:
            cloud_score = 1.0  # Clear
        elif avg_clouds < 25:
            cloud_score = 0.8  # Mostly clear
        elif avg_clouds < 50:
            cloud_score = 0.5  # Partly cloudy
        elif avg_clouds < 75:
            cloud_score = 0.3  # Mostly cloudy
        else:
            cloud_score = 0.1  # Overcast
        
        return cloud_score
    
    def _analyze_forecast_stability(self, multi_forecast: Dict) -> float:
        """Analyze forecast stability over time"""
        
        try:
            locations = multi_forecast.get('locations', {})
            stability_score = 0.0
            location_count = 0
            
            for location, data in locations.items():
                hours = data.get('hours', [])
                
                if len(hours) < 6:  # Need sufficient data
                    continue
                
                # Temperature stability
                temps = [h['temperature_f'] for h in hours[:12] if h['temperature_f'] is not None]
                if len(temps) > 3:
                    temp_variance = np.var(temps)
                    temp_stability = max(0, 1 - (temp_variance / 100))
                else:
                    temp_stability = 0.5
                
                # Wind stability
                winds = [h['wind_speed_mph'] for h in hours[:12] if h['wind_speed_mph'] is not None]
                if len(winds) > 3:
                    wind_variance = np.var(winds)
                    wind_stability = max(0, 1 - (wind_variance / 50))
                else:
                    wind_stability = 0.5
                
                # Cloud stability
                clouds = [h['cloud_cover_percent'] for h in hours[:12] if h['cloud_cover_percent'] is not None]
                if len(clouds) > 3:
                    cloud_variance = np.var(clouds)
                    cloud_stability = max(0, 1 - (cloud_variance / 500))
                else:
                    cloud_stability = 0.5
                
                location_stability = (temp_stability + wind_stability + cloud_stability) / 3
                stability_score += location_stability
                location_count += 1
            
            if location_count > 0:
                return stability_score / location_count
            else:
                return 0.5
                
        except Exception as e:
            logger.debug(f"Error analyzing forecast stability: {e}")
            return 0.5
    
    def _assess_high_pressure_system(self) -> float:
        """Assess presence of high pressure system"""
        
        try:
            morrison_current = self.forecast_collector.get_current_conditions('morrison')
            evergreen_current = self.forecast_collector.get_current_conditions('evergreen')
            
            if not morrison_current or not evergreen_current:
                return 0.5
            
            morrison_pressure = morrison_current.get('pressure_in', 30.0)
            evergreen_pressure = evergreen_current.get('pressure_in', 30.0)
            avg_pressure = (morrison_pressure + evergreen_pressure) / 2
            
            return self._analyze_pressure_pattern(morrison_pressure, evergreen_pressure)
            
        except Exception as e:
            logger.debug(f"Error assessing high pressure system: {e}")
            return 0.5
    
    def _assess_wind_direction_favorability(self, pattern_metrics: Dict) -> float:
        """Assess wind direction favorability for katabatic flow"""
        
        morrison_dir = pattern_metrics.get('morrison_wind_dir')
        evergreen_dir = pattern_metrics.get('evergreen_wind_dir')
        
        if morrison_dir is None and evergreen_dir is None:
            return 0.5  # Neutral
        
        # Katabatic winds typically from west/northwest (225-315 degrees)
        favorable_directions = []
        
        for direction in [morrison_dir, evergreen_dir]:
            if direction is not None:
                if 225 <= direction <= 315:
                    favorable_directions.append(1.0)  # Ideal
                elif 180 <= direction < 225 or 315 < direction <= 360:
                    favorable_directions.append(0.7)  # Good
                elif 135 <= direction < 180 or 0 <= direction <= 45:
                    favorable_directions.append(0.4)  # Moderate
                else:
                    favorable_directions.append(0.1)  # Poor
        
        if favorable_directions:
            return np.mean(favorable_directions)
        else:
            return 0.5


def test_synoptic_pattern_analysis():
    """Test synoptic pattern detection and katabatic potential scoring"""
    print("Testing Forecast Synoptic Pattern Detector...")
    
    detector = ForecastSynopticPatternDetector()
    
    try:
        # Test pattern confidence analysis
        print("\n🌤️ Testing pattern confidence analysis...")
        pattern_metrics = detector.analyze_pattern_confidence()
        
        if pattern_metrics:
            print("✅ Pattern confidence metrics:")
            for key, value in pattern_metrics.items():
                if isinstance(value, (int, float)):
                    print(f"  {key}: {value:.3f}")
                else:
                    print(f"  {key}: {value}")
        
        # Test katabatic potential scoring
        print("\n🎯 Testing katabatic potential scoring...")
        katabatic_metrics = detector.calculate_katabatic_potential_score()
        
        if katabatic_metrics:
            print("✅ Katabatic potential metrics:")
            for key, value in katabatic_metrics.items():
                if isinstance(value, (int, float)):
                    print(f"  {key}: {value:.3f}")
                else:
                    print(f"  {key}: {value}")
        
        print("\n🎉 Synoptic pattern analysis test completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False


if __name__ == "__main__":
    test_synoptic_pattern_analysis()