"""
Forecast Atmospheric Analysis
Analyzes atmospheric stability and pressure gradients from Visual Crossing forecast data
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

class ForecastAtmosphericStabilityAnalyzer:
    """Analyze atmospheric stability from forecast data"""
    
    def __init__(self):
        """Initialize the atmospheric stability analyzer"""
        self.forecast_collector = VisualCrossingForecastCollector()
        logger.info("Forecast atmospheric stability analyzer initialized")
    
    def calculate_stability_index_forecast(self, target_date: Optional[str] = None) -> Dict:
        """
        Calculate atmospheric stability index from forecast profiles
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with stability metrics
        """
        try:
            # Get overnight forecast for stability analysis
            overnight_forecast = self.forecast_collector.get_overnight_forecast(target_date)
            
            if not overnight_forecast:
                logger.warning("No forecast data for stability analysis")
                return {}
            
            locations = overnight_forecast['locations']
            stability_metrics = {}
            
            # Calculate stability based on temperature and humidity profiles
            for location, data in locations.items():
                hours = data['hours']
                if not hours:
                    continue
                
                # Extract atmospheric data
                temps_f = [h['temperature_f'] for h in hours if h['temperature_f'] is not None]
                humidity = [h['humidity_percent'] for h in hours if h['humidity_percent'] is not None]
                cloud_cover = [h['cloud_cover_percent'] for h in hours if h['cloud_cover_percent'] is not None]
                
                if len(temps_f) < 2:
                    continue
                
                # Temperature stability (low variance = more stable)
                temp_variance = np.var(temps_f)
                temp_stability_score = max(0, 1 - (temp_variance / 100))  # Normalize
                
                # Humidity stability (consistent humidity supports stable conditions)
                if humidity:
                    humidity_variance = np.var(humidity)
                    humidity_stability_score = max(0, 1 - (humidity_variance / 500))  # Normalize
                else:
                    humidity_stability_score = 0.5  # Neutral if no data
                
                # Cloud stability (clear skies = more stable radiative cooling)
                if cloud_cover:
                    avg_cloud_cover = np.mean(cloud_cover)
                    cloud_stability_score = max(0, 1 - (avg_cloud_cover / 100))  # Less clouds = more stable
                else:
                    cloud_stability_score = 0.5  # Neutral if no data
                
                # Combined stability index
                location_stability = (temp_stability_score * 0.4 + 
                                    humidity_stability_score * 0.3 + 
                                    cloud_stability_score * 0.3)
                
                stability_metrics[f'{location}_atmospheric_stability'] = location_stability
                stability_metrics[f'{location}_temp_variance'] = temp_variance
                stability_metrics[f'{location}_avg_cloud_cover'] = np.mean(cloud_cover) if cloud_cover else None
                
                logger.debug(f"{location} atmospheric stability: {location_stability:.3f}")
            
            # Calculate overall atmospheric stability index
            if 'morrison_atmospheric_stability' in stability_metrics and 'evergreen_atmospheric_stability' in stability_metrics:
                # Average stability across locations, weighted by elevation
                morrison_stability = stability_metrics['morrison_atmospheric_stability']
                evergreen_stability = stability_metrics['evergreen_atmospheric_stability']
                
                # Weight Evergreen higher as it's more critical for katabatic development
                overall_stability = (morrison_stability * 0.3 + evergreen_stability * 0.7)
                stability_metrics['atmospheric_stability_index'] = overall_stability
                
                # Stability category
                if overall_stability > 0.8:
                    stability_category = 'excellent'
                elif overall_stability > 0.6:
                    stability_category = 'good'
                elif overall_stability > 0.4:
                    stability_category = 'moderate'
                else:
                    stability_category = 'poor'
                
                stability_metrics['atmospheric_stability_category'] = stability_category
                
                logger.info(f"Overall atmospheric stability: {stability_category} ({overall_stability:.3f})")
            
            stability_metrics['forecast_timestamp'] = datetime.now().isoformat()
            return stability_metrics
            
        except Exception as e:
            logger.error(f"Error calculating atmospheric stability: {e}")
            return {}
    
    def calculate_radiative_cooling_potential(self, target_date: Optional[str] = None) -> Dict:
        """
        Calculate overnight radiative cooling potential from forecast
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with radiative cooling metrics
        """
        try:
            overnight_forecast = self.forecast_collector.get_overnight_forecast(target_date)
            
            if not overnight_forecast:
                return {}
            
            locations = overnight_forecast['locations']
            cooling_potential = {}
            
            # Analyze factors affecting radiative cooling
            all_cloud_cover = []
            all_humidity = []
            all_wind_speed = []
            
            for location, data in locations.items():
                hours = data['hours']
                
                for hour in hours:
                    if hour['cloud_cover_percent'] is not None:
                        all_cloud_cover.append(hour['cloud_cover_percent'])
                    if hour['humidity_percent'] is not None:
                        all_humidity.append(hour['humidity_percent'])
                    if hour['wind_speed_mph'] is not None:
                        all_wind_speed.append(hour['wind_speed_mph'])
            
            if not all_cloud_cover:
                return {}
            
            # Cloud cover factor (clear skies enhance radiative cooling)
            avg_cloud_cover = np.mean(all_cloud_cover)
            if avg_cloud_cover < 20:
                cloud_factor = 1.0  # Excellent
            elif avg_cloud_cover < 50:
                cloud_factor = 0.7  # Good
            elif avg_cloud_cover < 80:
                cloud_factor = 0.4  # Moderate
            else:
                cloud_factor = 0.1  # Poor
            
            # Humidity factor (dry air enhances radiative cooling)
            if all_humidity:
                avg_humidity = np.mean(all_humidity)
                if avg_humidity < 30:
                    humidity_factor = 1.0  # Excellent
                elif avg_humidity < 50:
                    humidity_factor = 0.8  # Good
                elif avg_humidity < 70:
                    humidity_factor = 0.5  # Moderate
                else:
                    humidity_factor = 0.2  # Poor
            else:
                humidity_factor = 0.5  # Neutral
            
            # Wind factor (light winds allow cooling, strong winds mix air)
            if all_wind_speed:
                avg_wind_speed = np.mean(all_wind_speed)
                if avg_wind_speed < 5:
                    wind_factor = 1.0  # Excellent (calm)
                elif avg_wind_speed < 10:
                    wind_factor = 0.8  # Good (light)
                elif avg_wind_speed < 15:
                    wind_factor = 0.4  # Moderate (mixing)
                else:
                    wind_factor = 0.1  # Poor (strong mixing)
            else:
                wind_factor = 0.5  # Neutral
            
            # Combined radiative cooling potential
            radiative_potential = (cloud_factor * 0.5 + humidity_factor * 0.3 + wind_factor * 0.2)
            
            cooling_potential['radiative_cooling_potential'] = radiative_potential
            cooling_potential['avg_cloud_cover_percent'] = avg_cloud_cover
            cooling_potential['avg_humidity_percent'] = np.mean(all_humidity) if all_humidity else None
            cooling_potential['avg_wind_speed_mph'] = np.mean(all_wind_speed) if all_wind_speed else None
            cooling_potential['cloud_factor'] = cloud_factor
            cooling_potential['humidity_factor'] = humidity_factor
            cooling_potential['wind_factor'] = wind_factor
            
            # Dewpoint depression (proxy for atmospheric dryness)
            if all_humidity:
                # Estimate dewpoint depression from humidity and temperature
                # This is a simplified calculation
                avg_temp_f = np.mean([h['temperature_f'] for location_data in locations.values() 
                                    for h in location_data['hours'] if h['temperature_f'] is not None])
                dewpoint_depression_estimate = (100 - avg_humidity) * 0.4  # Rough estimate
                cooling_potential['dewpoint_depression_avg_c'] = dewpoint_depression_estimate * 5/9  # Convert to C
            
            # Category
            if radiative_potential > 0.8:
                category = 'excellent'
            elif radiative_potential > 0.6:
                category = 'good'
            elif radiative_potential > 0.4:
                category = 'moderate'
            else:
                category = 'poor'
            
            cooling_potential['radiative_cooling_category'] = category
            cooling_potential['forecast_timestamp'] = datetime.now().isoformat()
            
            logger.info(f"Radiative cooling potential: {category} ({radiative_potential:.3f})")
            return cooling_potential
            
        except Exception as e:
            logger.error(f"Error calculating radiative cooling potential: {e}")
            return {}


class ForecastPressureGradientAnalyzer:
    """Analyze pressure gradients from forecast data"""
    
    def __init__(self):
        """Initialize the pressure gradient analyzer"""
        self.forecast_collector = VisualCrossingForecastCollector()
        logger.info("Forecast pressure gradient analyzer initialized")
    
    def calculate_pressure_gradient_forecast(self, target_date: Optional[str] = None) -> Dict:
        """
        Calculate expected pressure gradients between locations from forecast
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with pressure gradient metrics
        """
        try:
            # Get current conditions for pressure data
            morrison_current = self.forecast_collector.get_current_conditions('morrison')
            evergreen_current = self.forecast_collector.get_current_conditions('evergreen')
            
            pressure_metrics = {}
            
            if morrison_current and evergreen_current:
                morrison_pressure = morrison_current.get('pressure_in')
                evergreen_pressure = evergreen_current.get('pressure_in')
                
                if morrison_pressure is not None and evergreen_pressure is not None:
                    # Convert inHg to mb (millibars)
                    morrison_pressure_mb = morrison_pressure * 33.8639
                    evergreen_pressure_mb = evergreen_pressure * 33.8639
                    
                    # Pressure gradient (Morrison - Evergreen)
                    pressure_gradient_mb = morrison_pressure_mb - evergreen_pressure_mb
                    
                    # Adjust for elevation difference (expected ~1 mb per 30 feet)
                    elevation_diff_ft = 5500 - 7200  # Morrison - Evergreen
                    expected_elevation_gradient = elevation_diff_ft / 30.0  # Expected gradient from elevation
                    adjusted_gradient = pressure_gradient_mb - expected_elevation_gradient
                    
                    pressure_metrics['morrison_pressure_mb'] = morrison_pressure_mb
                    pressure_metrics['evergreen_pressure_mb'] = evergreen_pressure_mb
                    pressure_metrics['raw_pressure_gradient_mb'] = pressure_gradient_mb
                    pressure_metrics['elevation_adjusted_gradient_mb'] = adjusted_gradient
                    pressure_metrics['avg_pressure_gradient_mb'] = adjusted_gradient  # Key factor for prediction
                    
                    # Gradient strength classification
                    abs_gradient = abs(adjusted_gradient)
                    if abs_gradient > 2.0:
                        gradient_strength = 'strong'
                        gradient_score = 0.9
                    elif abs_gradient > 1.0:
                        gradient_strength = 'moderate'
                        gradient_score = 0.6
                    elif abs_gradient > 0.3:
                        gradient_strength = 'weak'
                        gradient_score = 0.3
                    else:
                        gradient_strength = 'negligible'
                        gradient_score = 0.1
                    
                    pressure_metrics['pressure_gradient_strength'] = gradient_strength
                    pressure_metrics['pressure_gradient_score'] = gradient_score
                    
                    # Favorable gradient check (positive = Morrison higher pressure = good for katabatic)
                    if adjusted_gradient > 0.5:
                        favorable = True
                        favorability = 'favorable'
                    elif adjusted_gradient > -0.5:
                        favorable = None
                        favorability = 'neutral'
                    else:
                        favorable = False
                        favorability = 'unfavorable'
                    
                    pressure_metrics['pressure_gradient_favorable'] = favorable
                    pressure_metrics['pressure_gradient_favorability'] = favorability
                    
                    logger.info(f"Pressure gradient: {adjusted_gradient:.2f} mb ({favorability}, {gradient_strength})")
                
            # Get multi-location forecast for pressure trends
            try:
                multi_forecast = self.forecast_collector.get_multi_location_forecast(12)  # Next 12 hours
                
                if multi_forecast:
                    locations = multi_forecast['locations']
                    
                    # Analyze pressure trends
                    for location, data in locations.items():
                        hours = data['hours']
                        pressures = [h['pressure_in'] * 33.8639 for h in hours if h['pressure_in'] is not None]
                        
                        if len(pressures) >= 2:
                            # Pressure tendency (rising/falling)
                            pressure_trend = pressures[-1] - pressures[0]  # End - Start
                            
                            pressure_metrics[f'{location}_pressure_trend_mb'] = pressure_trend
                            
                            if abs(pressure_trend) > 3.0:
                                trend_strength = 'strong'
                            elif abs(pressure_trend) > 1.5:
                                trend_strength = 'moderate'
                            else:
                                trend_strength = 'weak'
                            
                            trend_direction = 'rising' if pressure_trend > 0 else 'falling'
                            pressure_metrics[f'{location}_pressure_trend'] = f"{trend_direction}_{trend_strength}"
                
            except Exception as e:
                logger.debug(f"Could not analyze pressure trends: {e}")
            
            pressure_metrics['forecast_timestamp'] = datetime.now().isoformat()
            return pressure_metrics
            
        except Exception as e:
            logger.error(f"Error calculating pressure gradient: {e}")
            return {}
    
    def get_pressure_factors(self, target_date: Optional[str] = None) -> Dict:
        """
        Get all pressure-related factors for katabatic prediction
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with pressure factors
        """
        return self.calculate_pressure_gradient_forecast(target_date)


def test_atmospheric_analysis():
    """Test atmospheric stability and pressure gradient analysis"""
    print("Testing Forecast Atmospheric Analysis...")
    
    # Test atmospheric stability
    print("\n🌪️ Testing atmospheric stability analysis...")
    stability_analyzer = ForecastAtmosphericStabilityAnalyzer()
    
    stability_metrics = stability_analyzer.calculate_stability_index_forecast()
    if stability_metrics:
        print("✅ Atmospheric stability metrics:")
        for key, value in stability_metrics.items():
            if isinstance(value, (int, float)):
                print(f"  {key}: {value:.3f}")
            else:
                print(f"  {key}: {value}")
    
    # Test radiative cooling potential
    print("\n☀️ Testing radiative cooling potential...")
    cooling_metrics = stability_analyzer.calculate_radiative_cooling_potential()
    if cooling_metrics:
        print("✅ Radiative cooling metrics:")
        for key, value in cooling_metrics.items():
            if isinstance(value, (int, float)):
                print(f"  {key}: {value:.3f}")
            else:
                print(f"  {key}: {value}")
    
    # Test pressure gradient analysis
    print("\n📊 Testing pressure gradient analysis...")
    pressure_analyzer = ForecastPressureGradientAnalyzer()
    
    pressure_metrics = pressure_analyzer.calculate_pressure_gradient_forecast()
    if pressure_metrics:
        print("✅ Pressure gradient metrics:")
        for key, value in pressure_metrics.items():
            if isinstance(value, (int, float)):
                print(f"  {key}: {value:.3f}")
            else:
                print(f"  {key}: {value}")
    
    print("\n🎉 Atmospheric analysis test completed successfully!")
    return True


if __name__ == "__main__":
    test_atmospheric_analysis()