"""
Forecast Temperature Differential Calculator
Calculates expected temperature differentials and cooling from Visual Crossing forecast data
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

class ForecastTemperatureDifferentialCalculator:
    """Calculate expected temperature differentials from forecast data"""
    
    def __init__(self):
        """Initialize the temperature calculator"""
        self.forecast_collector = VisualCrossingForecastCollector()
        logger.info("Forecast temperature differential calculator initialized")
    
    def calculate_overnight_cooling_forecast(self, target_date: Optional[str] = None) -> Dict:
        """
        Calculate expected overnight cooling at each location from forecast
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with cooling metrics or empty dict if error
        """
        try:
            # Get overnight forecast
            overnight_forecast = self.forecast_collector.get_overnight_forecast(target_date)
            
            if not overnight_forecast:
                logger.warning("No overnight forecast data available")
                return {}
            
            locations = overnight_forecast['locations']
            cooling_metrics = {}
            
            for location, data in locations.items():
                hours = data['hours']
                if not hours:
                    continue
                
                # Extract temperature data
                temperatures = [h['temperature_f'] for h in hours if h['temperature_f'] is not None]
                times = [h['datetime'] for h in hours if h['temperature_f'] is not None]
                
                if len(temperatures) < 2:
                    logger.warning(f"Insufficient temperature data for {location}")
                    continue
                
                # Calculate overnight cooling
                max_temp = max(temperatures)
                min_temp = min(temperatures)
                cooling_c = (max_temp - min_temp) * 5/9  # Convert F to C
                
                # Calculate cooling rate (°C/hour)
                total_hours = len(temperatures)
                cooling_rate_c_per_hour = cooling_c / total_hours if total_hours > 0 else 0
                
                # Find peak-to-minimum cooling (more accurate)
                peak_temp_index = temperatures.index(max_temp)
                post_peak_temps = temperatures[peak_temp_index:]
                
                if len(post_peak_temps) > 1:
                    actual_cooling_c = (max_temp - min(post_peak_temps)) * 5/9
                else:
                    actual_cooling_c = cooling_c
                
                cooling_metrics[f'{location}_overnight_cooling_c'] = -actual_cooling_c  # Negative indicates cooling
                cooling_metrics[f'{location}_max_temp_f'] = max_temp
                cooling_metrics[f'{location}_min_temp_f'] = min_temp
                cooling_metrics[f'{location}_cooling_rate_c_per_hour'] = -cooling_rate_c_per_hour
                
                logger.debug(f"{location}: {actual_cooling_c:.1f}°C overnight cooling expected")
            
            # Calculate elevation-specific metrics
            if 'morrison_overnight_cooling_c' in cooling_metrics and 'evergreen_overnight_cooling_c' in cooling_metrics:
                
                # Primary katabatic factor: Evergreen cooling (used in correlations)
                evergreen_cooling = cooling_metrics['evergreen_overnight_cooling_c']
                morrison_cooling = cooling_metrics['morrison_overnight_cooling_c']
                
                # Temperature difference between locations
                evergreen_min = cooling_metrics['evergreen_min_temp_f']
                morrison_min = cooling_metrics['morrison_min_temp_f']
                elevation_temp_diff_c = (evergreen_min - morrison_min) * 5/9
                
                # Elevation gradient (°C per 1000 feet)
                elevation_diff_ft = 7200 - 5500  # Evergreen - Morrison elevation
                elevation_gradient_c_per_1000ft = (elevation_temp_diff_c / elevation_diff_ft) * 1000
                
                # Add elevation metrics
                cooling_metrics['mean_elevation_temp_diff_c'] = elevation_temp_diff_c
                cooling_metrics['elevation_gradient_c_per_1000ft'] = elevation_gradient_c_per_1000ft
                cooling_metrics['overnight_elevation_diff_mean'] = elevation_temp_diff_c  # Alias for consistency
                
                # Cooling efficiency comparison
                cooling_diff = abs(evergreen_cooling) - abs(morrison_cooling)
                cooling_metrics['differential_cooling_advantage_c'] = cooling_diff
                
                logger.info(f"Elevation gradient: {elevation_gradient_c_per_1000ft:.1f}°C/1000ft")
                logger.info(f"Evergreen cooling advantage: {cooling_diff:.1f}°C")
            
            cooling_metrics['forecast_timestamp'] = datetime.now().isoformat()
            cooling_metrics['target_date'] = target_date or overnight_forecast.get('target_date')
            
            return cooling_metrics
            
        except Exception as e:
            logger.error(f"Error calculating overnight cooling forecast: {e}")
            return {}
    
    def calculate_temperature_inversion_potential(self, target_date: Optional[str] = None) -> Dict:
        """
        Calculate probability of temperature inversion development from forecast
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with inversion potential metrics
        """
        try:
            cooling_metrics = self.calculate_overnight_cooling_forecast(target_date)
            
            if not cooling_metrics:
                return {}
            
            # Temperature inversion indicators
            inversion_metrics = {}
            
            # Check if Evergreen gets colder than Morrison (inversion condition)
            if 'evergreen_min_temp_f' in cooling_metrics and 'morrison_min_temp_f' in cooling_metrics:
                evergreen_min = cooling_metrics['evergreen_min_temp_f']
                morrison_min = cooling_metrics['morrison_min_temp_f']
                
                # Temperature inversion strength (Evergreen colder = positive inversion)
                inversion_strength_c = (morrison_min - evergreen_min) * 5/9
                
                # Inversion probability based on temperature difference
                if inversion_strength_c > 2.0:
                    inversion_probability = 0.9  # Very likely
                    inversion_category = 'strong'
                elif inversion_strength_c > 1.0:
                    inversion_probability = 0.7  # Likely
                    inversion_category = 'moderate'
                elif inversion_strength_c > 0.0:
                    inversion_probability = 0.4  # Possible
                    inversion_category = 'weak'
                else:
                    inversion_probability = 0.1  # Unlikely
                    inversion_category = 'none'
                
                inversion_metrics['temperature_inversion_strength_c'] = inversion_strength_c
                inversion_metrics['temperature_inversion_probability'] = inversion_probability
                inversion_metrics['temperature_inversion_category'] = inversion_category
                
                logger.info(f"Temperature inversion: {inversion_category} ({inversion_strength_c:.1f}°C, {inversion_probability:.1%} probability)")
            
            # Cooling efficiency analysis
            if 'evergreen_overnight_cooling_c' in cooling_metrics:
                evergreen_cooling = abs(cooling_metrics['evergreen_overnight_cooling_c'])
                
                # Radiative cooling efficiency (stronger cooling = higher efficiency)
                if evergreen_cooling > 5.0:
                    cooling_efficiency = 0.9
                    efficiency_category = 'excellent'
                elif evergreen_cooling > 3.0:
                    cooling_efficiency = 0.7
                    efficiency_category = 'good'
                elif evergreen_cooling > 1.5:
                    cooling_efficiency = 0.5
                    efficiency_category = 'moderate'
                else:
                    cooling_efficiency = 0.2
                    efficiency_category = 'poor'
                
                inversion_metrics['overnight_cooling_efficiency'] = cooling_efficiency
                inversion_metrics['cooling_efficiency_category'] = efficiency_category
                inversion_metrics['expected_cooling_c'] = evergreen_cooling
                
                logger.info(f"Cooling efficiency: {efficiency_category} ({evergreen_cooling:.1f}°C expected)")
            
            inversion_metrics['forecast_timestamp'] = datetime.now().isoformat()
            return inversion_metrics
            
        except Exception as e:
            logger.error(f"Error calculating temperature inversion potential: {e}")
            return {}
    
    def get_hourly_temperature_evolution(self, target_date: Optional[str] = None) -> Dict:
        """
        Get detailed hourly temperature evolution for analysis
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with hourly temperature data
        """
        try:
            overnight_forecast = self.forecast_collector.get_overnight_forecast(target_date)
            
            if not overnight_forecast:
                return {}
            
            evolution_data = {}
            locations = overnight_forecast['locations']
            
            for location, data in locations.items():
                hours = data['hours']
                
                hourly_temps = []
                for hour in hours:
                    if hour['temperature_f'] is not None:
                        hourly_temps.append({
                            'datetime': hour['datetime'],
                            'hour': int(hour['datetime'].split(' ')[1].split(':')[0]),
                            'temperature_f': hour['temperature_f'],
                            'temperature_c': (hour['temperature_f'] - 32) * 5/9,
                            'humidity_percent': hour['humidity_percent'],
                            'cloud_cover_percent': hour['cloud_cover_percent']
                        })
                
                evolution_data[location] = {
                    'elevation_ft': data['elevation_ft'],
                    'hourly_temperatures': hourly_temps
                }
            
            return {
                'target_date': target_date or overnight_forecast.get('target_date'),
                'evolution_data': evolution_data,
                'forecast_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting hourly temperature evolution: {e}")
            return {}
    
    def get_katabatic_temperature_factors(self, target_date: Optional[str] = None) -> Dict:
        """
        Get all temperature-related factors needed for katabatic prediction
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with all temperature factors in the format expected by prediction system
        """
        try:
            # Get cooling forecast
            cooling_metrics = self.calculate_overnight_cooling_forecast(target_date)
            
            # Get inversion potential
            inversion_metrics = self.calculate_temperature_inversion_potential(target_date)
            
            # Combine all metrics
            katabatic_factors = {}
            katabatic_factors.update(cooling_metrics)
            katabatic_factors.update(inversion_metrics)
            
            logger.info(f"Generated {len(katabatic_factors)} temperature factors for katabatic prediction")
            return katabatic_factors
            
        except Exception as e:
            logger.error(f"Error getting katabatic temperature factors: {e}")
            return {}


def test_temperature_forecast_analysis():
    """Test temperature forecast analysis"""
    print("Testing Forecast Temperature Differential Calculator...")
    
    calculator = ForecastTemperatureDifferentialCalculator()
    
    try:
        # Test overnight cooling calculation
        print("\n🌡️ Testing overnight cooling forecast...")
        cooling_metrics = calculator.calculate_overnight_cooling_forecast()
        
        if cooling_metrics:
            print("✅ Overnight cooling metrics:")
            for key, value in cooling_metrics.items():
                if isinstance(value, (int, float)):
                    print(f"  {key}: {value:.2f}")
                else:
                    print(f"  {key}: {value}")
        
        # Test temperature inversion potential
        print("\n🔄 Testing temperature inversion potential...")
        inversion_metrics = calculator.calculate_temperature_inversion_potential()
        
        if inversion_metrics:
            print("✅ Temperature inversion metrics:")
            for key, value in inversion_metrics.items():
                if isinstance(value, (int, float)):
                    print(f"  {key}: {value:.2f}")
                else:
                    print(f"  {key}: {value}")
        
        # Test comprehensive katabatic factors
        print("\n🎯 Testing katabatic temperature factors...")
        katabatic_factors = calculator.get_katabatic_temperature_factors()
        
        if katabatic_factors:
            print(f"✅ Generated {len(katabatic_factors)} katabatic temperature factors")
            
            # Show key factors for prediction
            key_factors = ['evergreen_overnight_cooling_c', 'elevation_gradient_c_per_1000ft', 
                          'temperature_inversion_probability', 'overnight_cooling_efficiency']
            
            for factor in key_factors:
                if factor in katabatic_factors:
                    value = katabatic_factors[factor]
                    print(f"  🎯 {factor}: {value:.3f}" if isinstance(value, (int, float)) else f"  🎯 {factor}: {value}")
        
        print("\n🎉 Temperature forecast analysis test completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False


if __name__ == "__main__":
    test_temperature_forecast_analysis()