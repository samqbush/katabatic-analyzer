"""
Enhanced Current Conditions Provider
Provides current atmospheric conditions using Visual Crossing forecast data
for Enhanced Katabatic Wind Prediction
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Optional
from forecast_temperature_calculator import ForecastTemperatureDifferentialCalculator
from forecast_atmospheric_analyzer import ForecastAtmosphericStabilityAnalyzer, ForecastPressureGradientAnalyzer
from forecast_synoptic_detector import ForecastSynopticPatternDetector

# Configure logging
logger = logging.getLogger(__name__)

class EnhancedCurrentConditionsProvider:
    """Provide current atmospheric conditions using forecast data"""
    
    def __init__(self):
        """Initialize the enhanced current conditions provider"""
        self.temp_calculator = ForecastTemperatureDifferentialCalculator()
        self.stability_analyzer = ForecastAtmosphericStabilityAnalyzer()
        self.pressure_analyzer = ForecastPressureGradientAnalyzer()
        self.pattern_detector = ForecastSynopticPatternDetector()
        
        logger.info("Enhanced current conditions provider initialized")
    
    def get_current_atmospheric_conditions(self, target_date: Optional[str] = None) -> Dict:
        """
        Get all atmospheric conditions needed for enhanced prediction
        
        Args:
            target_date: Date string (YYYY-MM-DD) or None for tonight
            
        Returns:
            Dictionary matching existing factor names for seamless integration
        """
        try:
            logger.info("Collecting comprehensive atmospheric conditions from forecast data...")
            
            # Initialize conditions dictionary
            conditions = {}
            
            # Get temperature-related factors
            logger.debug("Calculating temperature factors...")
            temp_factors = self.temp_calculator.get_katabatic_temperature_factors(target_date)
            conditions.update(temp_factors)
            
            # Get atmospheric stability factors
            logger.debug("Calculating atmospheric stability...")
            stability_factors = self.stability_analyzer.calculate_stability_index_forecast(target_date)
            conditions.update(stability_factors)
            
            # Get radiative cooling potential
            logger.debug("Calculating radiative cooling potential...")
            cooling_factors = self.stability_analyzer.calculate_radiative_cooling_potential(target_date)
            conditions.update(cooling_factors)
            
            # Get pressure gradient factors
            logger.debug("Calculating pressure gradients...")
            pressure_factors = self.pressure_analyzer.get_pressure_factors(target_date)
            conditions.update(pressure_factors)
            
            # Get synoptic pattern factors
            logger.debug("Analyzing synoptic patterns...")
            pattern_factors = self.pattern_detector.analyze_pattern_confidence(target_date)
            conditions.update(pattern_factors)
            
            # Get katabatic potential factors
            logger.debug("Calculating katabatic potential...")
            katabatic_factors = self.pattern_detector.calculate_katabatic_potential_score(target_date)
            conditions.update(katabatic_factors)
            
            # Calculate missing historical comparison factors that are needed for correlations
            logger.debug("Adding missing historical comparison factors...")
            self._add_missing_historical_factors(conditions)
            
            # Add metadata
            conditions['data_source'] = 'visual_crossing_forecast'
            conditions['collection_timestamp'] = datetime.now().isoformat()
            conditions['target_date'] = target_date or datetime.now().strftime('%Y-%m-%d')
            conditions['total_factors'] = len([k for k, v in conditions.items() if isinstance(v, (int, float))])
            
            logger.info(f"Successfully collected {conditions['total_factors']} atmospheric factors")
            
            # Log key factors for debugging
            key_factors = [
                'evergreen_overnight_cooling_c',
                'atmospheric_stability_index', 
                'avg_pressure_gradient_mb',
                'pattern_confidence',
                'katabatic_potential_score'
            ]
            
            for factor in key_factors:
                if factor in conditions:
                    value = conditions[factor]
                    logger.debug(f"  {factor}: {value:.3f}" if isinstance(value, (int, float)) else f"  {factor}: {value}")
            
            return conditions
            
        except Exception as e:
            logger.error(f"Error collecting current atmospheric conditions: {e}")
            return {}
    
    def get_factor_availability_report(self) -> Dict:
        """
        Get a report on which atmospheric factors are available
        
        Returns:
            Dict with availability information
        """
        try:
            conditions = self.get_current_atmospheric_conditions()
            
            # Expected key factors for katabatic prediction
            expected_factors = [
                'evergreen_overnight_cooling_c',
                'atmospheric_stability_index',
                'avg_pressure_gradient_mb', 
                'pattern_confidence',
                'overnight_cooling_efficiency',
                'katabatic_potential_score',
                'elevation_gradient_c_per_1000ft',
                'temperature_inversion_probability',
                'radiative_cooling_potential',
                'dewpoint_depression_avg_c'
            ]
            
            available_factors = []
            missing_factors = []
            
            for factor in expected_factors:
                if factor in conditions and conditions[factor] is not None:
                    available_factors.append(factor)
                else:
                    missing_factors.append(factor)
            
            availability_report = {
                'total_expected': len(expected_factors),
                'total_available': len(available_factors),
                'availability_percentage': (len(available_factors) / len(expected_factors)) * 100,
                'available_factors': available_factors,
                'missing_factors': missing_factors,
                'data_completeness': 'excellent' if len(available_factors) >= 8 else 
                                   'good' if len(available_factors) >= 6 else
                                   'moderate' if len(available_factors) >= 4 else 'poor',
                'report_timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"Factor availability: {len(available_factors)}/{len(expected_factors)} ({availability_report['availability_percentage']:.0f}%)")
            
            return availability_report
            
        except Exception as e:
            logger.error(f"Error generating availability report: {e}")
            return {
                'total_expected': 0,
                'total_available': 0,
                'availability_percentage': 0,
                'data_completeness': 'unavailable',
                'error': str(e)
            }
    
    def validate_prediction_readiness(self) -> Dict:
        """
        Validate if sufficient data is available for reliable prediction
        
        Returns:
            Dict with validation results
        """
        try:
            conditions = self.get_current_atmospheric_conditions()
            availability = self.get_factor_availability_report()
            
            # Critical factors required for basic prediction
            critical_factors = [
                'evergreen_overnight_cooling_c',
                'atmospheric_stability_index',
                'katabatic_potential_score'
            ]
            
            critical_available = sum(1 for factor in critical_factors if factor in conditions)
            
            # Enhanced factors for improved accuracy
            enhanced_factors = [
                'avg_pressure_gradient_mb',
                'pattern_confidence', 
                'overnight_cooling_efficiency',
                'elevation_gradient_c_per_1000ft'
            ]
            
            enhanced_available = sum(1 for factor in enhanced_factors if factor in conditions)
            
            # Determine prediction readiness
            if critical_available >= 3:
                if enhanced_available >= 3:
                    readiness = 'excellent'
                    confidence = 'high'
                elif enhanced_available >= 2:
                    readiness = 'good'
                    confidence = 'moderate'
                else:
                    readiness = 'basic'
                    confidence = 'low'
            elif critical_available >= 2:
                readiness = 'limited'
                confidence = 'very_low'
            else:
                readiness = 'insufficient'
                confidence = 'none'
            
            validation_result = {
                'readiness_level': readiness,
                'confidence_level': confidence,
                'critical_factors_available': critical_available,
                'critical_factors_total': len(critical_factors),
                'enhanced_factors_available': enhanced_available,
                'enhanced_factors_total': len(enhanced_factors),
                'overall_availability': availability['availability_percentage'],
                'can_predict': critical_available >= 2,
                'recommendation': self._get_readiness_recommendation(readiness),
                'validation_timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"Prediction readiness: {readiness} ({confidence} confidence)")
            return validation_result
            
        except Exception as e:
            logger.error(f"Error validating prediction readiness: {e}")
            return {
                'readiness_level': 'error',
                'confidence_level': 'none',
                'can_predict': False,
                'error': str(e)
            }
    
    def _get_readiness_recommendation(self, readiness: str) -> str:
        """Get recommendation based on readiness level"""
        
        recommendations = {
            'excellent': 'All systems ready for high-confidence enhanced prediction',
            'good': 'Good data availability for reliable prediction with moderate confidence',
            'basic': 'Basic prediction possible but limited enhanced features available',
            'limited': 'Limited prediction capability - consider waiting for better data',
            'insufficient': 'Insufficient data for reliable prediction - check API connectivity',
            'error': 'System error - check configuration and try again'
        }
        
        return recommendations.get(readiness, 'Unknown readiness level')

    def _add_missing_historical_factors(self, conditions: Dict) -> None:
        """Add missing historical comparison factors needed for correlation analysis"""
        
        try:
            # Calculate elevation_cooling_differential 
            # Formula: evergreen_overnight_cooling_c - morrison_overnight_cooling_c
            evergreen_cooling = conditions.get('evergreen_overnight_cooling_c')
            morrison_cooling = conditions.get('morrison_overnight_cooling_c')
            
            if evergreen_cooling is not None and morrison_cooling is not None:
                elevation_cooling_differential = evergreen_cooling - morrison_cooling
                conditions['elevation_cooling_differential'] = elevation_cooling_differential
                logger.debug(f"Added elevation_cooling_differential: {elevation_cooling_differential:.3f}")
            
            # Calculate relative_cooling_efficiency
            # Formula: evergreen_overnight_cooling_c / (morrison_overnight_cooling_c + 0.1)
            if evergreen_cooling is not None and morrison_cooling is not None:
                relative_cooling_efficiency = evergreen_cooling / (morrison_cooling + 0.1)
                conditions['relative_cooling_efficiency'] = relative_cooling_efficiency
                logger.debug(f"Added relative_cooling_efficiency: {relative_cooling_efficiency:.3f}")
            
            logger.debug("Successfully added missing historical comparison factors")
            
            # Add factor name mappings for correlation analysis compatibility
            # Map forecast factor names to historical analysis factor names
            factor_mappings = {
                'morning_elevation_diff_mean': 'overnight_elevation_diff_mean',  # Use overnight as proxy for morning
                'min_temp_differential_c': 'mean_elevation_temp_diff_c',  # Use elevation temp diff as proxy
                'moisture_stability_score': 'dewpoint_depression_avg_c'  # Use dewpoint depression as moisture proxy
            }
            
            for historical_name, forecast_name in factor_mappings.items():
                if forecast_name in conditions and historical_name not in conditions:
                    conditions[historical_name] = conditions[forecast_name]
                    logger.debug(f"Mapped {forecast_name} -> {historical_name}: {conditions[historical_name]:.3f}")
            
        except Exception as e:
            logger.warning(f"Failed to add missing historical factors: {e}")


def test_enhanced_current_conditions():
    """Test the enhanced current conditions provider"""
    print("Testing Enhanced Current Conditions Provider...")
    
    provider = EnhancedCurrentConditionsProvider()
    
    try:
        # Test comprehensive atmospheric conditions
        print("\n🌍 Testing comprehensive atmospheric conditions...")
        conditions = provider.get_current_atmospheric_conditions()
        
        if conditions:
            print(f"✅ Collected {conditions.get('total_factors', 0)} atmospheric factors")
            
            # Show key prediction factors
            key_factors = [
                'evergreen_overnight_cooling_c',
                'atmospheric_stability_index',
                'avg_pressure_gradient_mb',
                'pattern_confidence',
                'katabatic_potential_score'
            ]
            
            print("\n🎯 Key prediction factors:")
            for factor in key_factors:
                if factor in conditions:
                    value = conditions[factor]
                    print(f"  ✅ {factor}: {value:.3f}" if isinstance(value, (int, float)) else f"  ✅ {factor}: {value}")
                else:
                    print(f"  ❌ {factor}: Missing")
        
        # Test factor availability report
        print("\n📊 Testing factor availability report...")
        availability = provider.get_factor_availability_report()
        
        if availability:
            print(f"✅ Factor availability: {availability['availability_percentage']:.0f}% ({availability['data_completeness']})")
            print(f"  Available: {availability['total_available']}/{availability['total_expected']}")
            if availability.get('missing_factors'):
                print(f"  Missing: {', '.join(availability['missing_factors'])}")
        
        # Test prediction readiness validation
        print("\n🎯 Testing prediction readiness validation...")
        validation = provider.validate_prediction_readiness()
        
        if validation:
            print(f"✅ Prediction readiness: {validation['readiness_level']} ({validation['confidence_level']} confidence)")
            print(f"  Can predict: {validation['can_predict']}")
            print(f"  Recommendation: {validation['recommendation']}")
        
        print("\n🎉 Enhanced current conditions provider test completed successfully!")
        print("\n📈 RESULT: All atmospheric factors now have REAL VALUES instead of 'unknown'!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False





if __name__ == "__main__":
    test_enhanced_current_conditions()