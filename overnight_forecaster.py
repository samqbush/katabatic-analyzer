#!/usr/bin/env python3
"""
Overnight Katabatic Forecasting System
Integrates weather forecasts with overnight cooling analysis for enhanced predictions
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from weather_collector import WeatherDataCollector
from overnight_cooling_analyzer import OvernightCoolingAnalyzer
from database import WindDatabase

# Set up logging
logger = logging.getLogger(__name__)

class OvernightKatabataticForecaster:
    """Enhanced katabatic forecasting using overnight temperature evolution"""
    
    def __init__(self):
        """Initialize the forecaster components"""
        self.weather_collector = WeatherDataCollector()
        self.cooling_analyzer = OvernightCoolingAnalyzer()
        self.db = WindDatabase()
        
        logger.info("Overnight katabatic forecaster initialized")
    
    def generate_enhanced_prediction(self, target_date: str = None) -> Dict:
        """
        Generate enhanced katabatic prediction using overnight evolution analysis
        
        Args:
            target_date (str): Date to predict for (default: tomorrow)
            
        Returns:
            Dict: Enhanced prediction with overnight evolution data
        """
        if target_date is None:
            target_date = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        logger.info(f"Generating enhanced katabatic prediction for {target_date}")
        
        try:
            # Step 1: Collect overnight forecast data
            forecast_data = self._collect_overnight_forecast(target_date)
            
            # Step 2: Analyze expected cooling evolution
            evolution_analysis = self._analyze_forecast_evolution(forecast_data, target_date)
            
            # Step 3: Generate base prediction
            base_prediction = self._get_base_prediction()
            
            # Step 4: Enhance with overnight analysis
            enhanced_prediction = self._enhance_prediction_with_overnight(
                base_prediction, evolution_analysis, target_date
            )
            
            # Step 5: Store prediction in database
            self._store_enhanced_prediction(enhanced_prediction)
            
            logger.info(f"Generated enhanced prediction for {target_date}")
            return enhanced_prediction
            
        except Exception as e:
            logger.error(f"Failed to generate enhanced prediction: {e}")
            # Fall back to basic prediction
            return self._get_base_prediction()
    
    def _collect_overnight_forecast(self, target_date: str) -> List[Dict]:
        """Collect overnight forecast data for the target date"""
        
        try:
            # Collect forecast for overnight period (11pm target_date to 6am next day)
            forecast_records = self.weather_collector.collect_overnight_forecast(target_date)
            
            if forecast_records:
                # Store forecast data in database
                stored_count = self.weather_collector.store_weather_data(forecast_records)
                logger.info(f"Collected and stored {stored_count} overnight forecast records")
                
            return forecast_records
            
        except Exception as e:
            logger.warning(f"Failed to collect overnight forecast: {e}")
            return []
    
    def _analyze_forecast_evolution(self, forecast_data: List[Dict], target_date: str) -> Dict:
        """Analyze forecast data to predict overnight cooling evolution"""
        
        if not forecast_data:
            return {
                'analysis_available': False,
                'predicted_peak_hour': None,
                'confidence': 'low',
                'reasoning': 'No forecast data available'
            }
        
        # Organize forecast data by location and hour
        evolution_by_location = {}
        
        for record in forecast_data:
            location = record['location_key']
            if location not in evolution_by_location:
                evolution_by_location[location] = []
            evolution_by_location[location].append(record)
        
        # Calculate expected temperature differentials
        if 'morrison' in evolution_by_location and 'evergreen' in evolution_by_location:
            # Sort by hour
            morrison_data = sorted(evolution_by_location['morrison'], key=lambda x: x['hour'])
            evergreen_data = sorted(evolution_by_location['evergreen'], key=lambda x: x['hour'])
            
            evolution_forecast = []
            
            for i, (m_data, e_data) in enumerate(zip(morrison_data, evergreen_data)):
                if m_data['hour'] == e_data['hour']:  # Ensure same hour
                    temp_diff = e_data['temp_c'] - m_data['temp_c']  # Negative = inversion
                    
                    evolution_forecast.append({
                        'hour': m_data['hour'],
                        'morrison_temp': m_data['temp_c'],
                        'evergreen_temp': e_data['temp_c'],
                        'temp_differential': temp_diff,
                        'forecast_datetime': m_data['datetime']
                    })
            
            # Analyze the evolution pattern
            return self._analyze_evolution_pattern(evolution_forecast, target_date)
        
        return {
            'analysis_available': False,
            'predicted_peak_hour': None,
            'confidence': 'low',
            'reasoning': 'Incomplete forecast data'
        }
    
    def _analyze_evolution_pattern(self, evolution_forecast: List[Dict], target_date: str) -> Dict:
        """Analyze the overnight evolution pattern from forecast data"""
        
        if not evolution_forecast:
            return {
                'analysis_available': False,
                'predicted_peak_hour': None,
                'confidence': 'low'
            }
        
        # Find the strongest inversion (most negative differential)
        min_differential = min(data['temp_differential'] for data in evolution_forecast)
        peak_entries = [data for data in evolution_forecast if data['temp_differential'] == min_differential]
        
        if not peak_entries:
            return {
                'analysis_available': False,
                'predicted_peak_hour': None,
                'confidence': 'low'
            }
        
        peak_hour = peak_entries[0]['hour']
        
        # Assess confidence based on inversion strength and timing
        inversion_strength = abs(min_differential)
        
        if inversion_strength >= 3.0:
            confidence = 'high'
            confidence_score = 0.9
        elif inversion_strength >= 2.0:
            confidence = 'medium'
            confidence_score = 0.7
        elif inversion_strength >= 1.0:
            confidence = 'low-medium'
            confidence_score = 0.5
        else:
            confidence = 'low'
            confidence_score = 0.3
        
        # Format peak time for display
        if peak_hour == 0:
            peak_time_str = "12:00 AM"
        elif peak_hour < 12:
            peak_time_str = f"{peak_hour}:00 AM"
        else:
            peak_time_str = f"{peak_hour-12 if peak_hour > 12 else 12}:00 PM"
        
        return {
            'analysis_available': True,
            'predicted_peak_hour': peak_hour,
            'predicted_peak_time': peak_time_str,
            'predicted_max_differential': min_differential,
            'confidence': confidence,
            'confidence_score': confidence_score,
            'inversion_strength': inversion_strength,
            'evolution_data': evolution_forecast,
            'reasoning': f"Forecast shows {inversion_strength:.1f}°C inversion at {peak_time_str}"
        }
    
    def _get_base_prediction(self) -> Dict:
        """Get base prediction using current weather analysis"""
        
        try:
            from weather_analysis_summary import WeatherAnalysisSummary
            
            weather_summary = WeatherAnalysisSummary()
            return weather_summary.get_katabatic_prediction()
            
        except Exception as e:
            logger.error(f"Failed to get base prediction: {e}")
            return {
                'prediction_time': datetime.now().isoformat(),
                'confidence': 'UNKNOWN',
                'prediction': 'Unable to generate prediction',
                'katabatic_score': 0
            }
    
    def _enhance_prediction_with_overnight(self, base_prediction: Dict, evolution_analysis: Dict, target_date: str) -> Dict:
        """Enhance base prediction with overnight evolution analysis"""
        
        enhanced = base_prediction.copy()
        
        if evolution_analysis.get('analysis_available', False):
            # Update with forecast-based timing
            enhanced['predicted_peak_time'] = evolution_analysis.get('predicted_peak_time')
            enhanced['predicted_max_differential'] = evolution_analysis.get('predicted_max_differential')
            enhanced['overnight_confidence'] = evolution_analysis.get('confidence_score', 0.5)
            
            # Enhance verification note
            peak_time = evolution_analysis.get('predicted_peak_time', 'overnight')
            enhanced['verification_note'] = f"Forecast-based analysis: peak at {peak_time} - monitor 11PM-6AM"
            
            # Update confidence if forecast shows strong signal
            if evolution_analysis.get('confidence') == 'high':
                if base_prediction.get('confidence') in ['MODERATE', 'LOW']:
                    enhanced['confidence'] = 'HIGH'
                    enhanced['prediction'] = 'Strong overnight cooling predicted - enhanced katabatic potential'
            
            # Add forecast reasoning
            enhanced['forecast_reasoning'] = evolution_analysis.get('reasoning', 'Forecast analysis completed')
            enhanced['forecast_available'] = True
            
        else:
            # Mark as climatological prediction
            enhanced['forecast_available'] = False
            enhanced['forecast_reasoning'] = 'Using climatological patterns - no forecast data'
        
        # Add overnight analysis metadata
        enhanced['overnight_analysis'] = {
            'analysis_type': 'forecast-based' if evolution_analysis.get('analysis_available') else 'climatological',
            'target_date': target_date,
            'generation_time': datetime.now().isoformat(),
            'confidence_source': 'overnight_evolution' if evolution_analysis.get('analysis_available') else 'base_conditions'
        }
        
        return enhanced
    
    def _store_enhanced_prediction(self, prediction: Dict) -> Optional[int]:
        """Store enhanced prediction in database"""
        
        try:
            # Prepare prediction data for database storage
            prediction_data = {
                'prediction_timestamp': prediction.get('prediction_time'),
                'target_date': prediction.get('date_predicted_for'),
                'confidence_level': prediction.get('confidence', 'UNKNOWN'),
                'katabatic_score': prediction.get('katabatic_score', 0),
                'prediction_text': prediction.get('prediction', 'No prediction available'),
                'expected_peak_start': None,  # Could be calculated from predicted_peak_time
                'expected_peak_end': None,
                'expected_direction_min': 225,  # Default katabatic range
                'expected_direction_max': 315,
                'expected_strength': prediction.get('expected_strength'),
                'weather_conditions': prediction.get('forecast_reasoning'),
                'predicted_peak_time': prediction.get('predicted_peak_time'),
                'predicted_max_differential': prediction.get('predicted_max_differential'),
                'overnight_confidence': prediction.get('overnight_confidence')
            }
            
            prediction_id = self.db.insert_katabatic_prediction(prediction_data)
            logger.info(f"Stored enhanced prediction with ID {prediction_id}")
            return prediction_id
            
        except Exception as e:
            logger.error(f"Failed to store enhanced prediction: {e}")
            return None
    
    def update_overnight_analysis(self, date: str) -> Dict:
        """
        Update overnight analysis with actual data for verification
        
        Args:
            date (str): Date to update analysis for
            
        Returns:
            Dict: Updated overnight analysis
        """
        try:
            # Calculate actual overnight evolution
            evolution_data = self.cooling_analyzer.calculate_cooling_evolution(date)
            
            if evolution_data:
                # Store evolution data
                stored_count = self.cooling_analyzer.store_evolution_data(evolution_data)
                logger.info(f"Stored {stored_count} overnight evolution records for {date}")
                
                # Get peak analysis
                peak_info = self.cooling_analyzer.get_peak_timing_prediction(date)
                
                return {
                    'date': date,
                    'analysis_updated': True,
                    'peak_info': peak_info,
                    'evolution_records': len(evolution_data)
                }
            
        except Exception as e:
            logger.error(f"Failed to update overnight analysis for {date}: {e}")
        
        return {
            'date': date,
            'analysis_updated': False,
            'error': 'No data available or analysis failed'
        }


def test_overnight_forecaster():
    """Test the overnight forecasting system"""
    
    try:
        forecaster = OvernightKatabataticForecaster()
        
        # Test enhanced prediction for tomorrow
        tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        print(f"Testing enhanced katabatic prediction for {tomorrow}")
        
        prediction = forecaster.generate_enhanced_prediction(tomorrow)
        
        print(f"\nEnhanced Prediction Results:")
        print(f"  Confidence: {prediction.get('confidence', 'Unknown')}")
        print(f"  Prediction: {prediction.get('prediction', 'No prediction')}")
        print(f"  Peak Timing: {prediction.get('predicted_peak_time', 'Unknown')}")
        print(f"  Overnight Confidence: {prediction.get('overnight_confidence', 0):.1f}")
        print(f"  Forecast Available: {prediction.get('forecast_available', False)}")
        
        if prediction.get('forecast_reasoning'):
            print(f"  Forecast Reasoning: {prediction['forecast_reasoning']}")
        
        print(f"  Verification: {prediction.get('verification_note', 'No verification note')}")
        
        # Test overnight analysis update (using yesterday's data)
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        print(f"\nTesting overnight analysis update for {yesterday}")
        
        update_result = forecaster.update_overnight_analysis(yesterday)
        print(f"  Analysis Updated: {update_result.get('analysis_updated', False)}")
        print(f"  Evolution Records: {update_result.get('evolution_records', 0)}")
        
    except Exception as e:
        print(f"Error testing overnight forecaster: {e}")
        logger.error(f"Overnight forecaster test failed: {e}")


if __name__ == "__main__":
    test_overnight_forecaster()
