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
        Calculate katabatic temperature gradient potential from forecast (CORRECTED)
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dict with katabatic gradient potential metrics
        """
        try:
            # Get detailed overnight forecast with hourly data
            overnight_forecast = self.forecast_collector.get_overnight_forecast(target_date)
            
            if not overnight_forecast or 'locations' not in overnight_forecast:
                logger.warning("No overnight forecast data available for katabatic analysis")
                return {}
            
            locations = overnight_forecast['locations']
            morrison_hours = locations.get('morrison', {}).get('hours', [])
            evergreen_hours = locations.get('evergreen', {}).get('hours', [])
            
            if not morrison_hours or not evergreen_hours:
                logger.warning("Insufficient hourly data for katabatic gradient analysis")
                return {}
            
            # Calculate hourly temperature gradients (CORRECT katabatic physics)
            hourly_gradients = []
            morning_gradients = []  # 6AM-9AM critical period
            
            for i, m_hour in enumerate(morrison_hours):
                if i < len(evergreen_hours):
                    e_hour = evergreen_hours[i]
                    m_temp = m_hour.get('temperature_f')
                    e_temp = e_hour.get('temperature_f')
                    hour_num = m_hour.get('hour')
                    
                    if isinstance(m_temp, (int, float)) and isinstance(e_temp, (int, float)):
                        # CORRECT: Evergreen - Morrison (negative = good katabatic)
                        gradient_f = e_temp - m_temp
                        gradient_c = gradient_f * 5/9
                        hourly_gradients.append(gradient_c)
                        
                        # Track critical morning period
                        if 6 <= hour_num <= 8:  # 6AM-8AM peak katabatic period
                            morning_gradients.append(gradient_c)
            
            if not hourly_gradients:
                return {}
            
            # Katabatic gradient analysis
            avg_gradient_c = sum(hourly_gradients) / len(hourly_gradients)
            morning_avg_c = sum(morning_gradients) / len(morning_gradients) if morning_gradients else avg_gradient_c
            
            # Count excellent katabatic hours (Evergreen significantly colder)
            excellent_hours = sum(1 for g in hourly_gradients if g < -3.0)  # >3°C colder
            good_hours = sum(1 for g in hourly_gradients if -3.0 <= g < -1.0)  # 1-3°C colder
            
            # Katabatic potential assessment (CORRECTED)
            if avg_gradient_c < -3.0:
                katabatic_probability = 0.9
                katabatic_category = 'excellent'
            elif avg_gradient_c < -1.5:
                katabatic_probability = 0.7
                katabatic_category = 'good'
            elif avg_gradient_c < -0.5:
                katabatic_probability = 0.5
                katabatic_category = 'moderate'
            elif avg_gradient_c < 1.0:
                katabatic_probability = 0.3
                katabatic_category = 'marginal'
            else:
                katabatic_probability = 0.1
                katabatic_category = 'poor'
            
            # Build metrics (using correct terminology)
            inversion_metrics = {
                'mean_elevation_temp_diff_c': avg_gradient_c,  # Maintain existing key name
                'temperature_inversion_strength_c': abs(avg_gradient_c),  # Magnitude for compatibility
                'temperature_inversion_probability': katabatic_probability,
                'temperature_inversion_category': katabatic_category,
                'morning_katabatic_gradient_c': morning_avg_c,
                'excellent_katabatic_hours': excellent_hours,
                'good_katabatic_hours': good_hours,
                'total_forecast_hours': len(hourly_gradients)
            }
            
            logger.info(f"Katabatic gradient: {katabatic_category} (avg: {avg_gradient_c:.1f}°C, morning: {morning_avg_c:.1f}°C, {katabatic_probability:.1%} probability)")
            logger.info(f"Favorable hours: {excellent_hours + good_hours}/{len(hourly_gradients)} ({excellent_hours} excellent, {good_hours} good)")
            
            return inversion_metrics
            
        except Exception as e:
            logger.error(f"Error calculating katabatic temperature gradient potential: {e}")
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