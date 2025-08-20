"""
Enhanced Weather Analysis
Improves katabatic scoring to include synoptic interference factors
and provides morning sustainability probability scoring.
"""
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sqlite3

from database import WindDatabase
from weather_analysis_summary import WeatherAnalysisSummary
from synoptic_detector import SynopticDetector
from morning_transition_monitor import MorningTransitionMonitor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnhancedWeatherAnalysis:
    """Enhanced weather analysis with synoptic interference detection"""
    
    def __init__(self):
        """Initialize enhanced weather analysis"""
        self.db = WindDatabase()
        self.base_weather_analysis = WeatherAnalysisSummary()
        self.synoptic_detector = SynopticDetector()
        logger.info("Enhanced weather analysis initialized")
    
    def get_enhanced_katabatic_analysis(self) -> Dict:
        """
        Get enhanced katabatic analysis including synoptic interference factors
        
        Returns:
            Dict: Enhanced analysis with interference detection
        """
        logger.info("Generating enhanced katabatic analysis")
        
        # Get base analysis
        base_analysis = self.base_weather_analysis.get_current_analysis_summary()
        
        # Add synoptic interference analysis
        synoptic_analysis = self._analyze_synoptic_interference()
        
        # Calculate enhanced scoring
        enhanced_scoring = self._calculate_enhanced_katabatic_score()
        
        # Add morning sustainability analysis
        sustainability_analysis = self._analyze_morning_sustainability()
        
        # Generate comprehensive warnings
        warnings_and_alerts = self._generate_enhanced_warnings()
        
        enhanced_analysis = {
            'timestamp': datetime.now().isoformat(),
            'base_analysis': base_analysis,
            'synoptic_interference': synoptic_analysis,
            'enhanced_scoring': enhanced_scoring,
            'morning_sustainability': sustainability_analysis,
            'warnings_and_alerts': warnings_and_alerts,
            'session_recommendations': self._generate_session_recommendations(
                enhanced_scoring, synoptic_analysis, sustainability_analysis
            ),
            'failure_risk_assessment': self._assess_failure_risk()
        }
        
        return enhanced_analysis
    
    def _analyze_synoptic_interference(self) -> Dict:
        """Analyze synoptic weather system interference"""
        try:
            # Get synoptic pattern analysis
            synoptic_patterns = self.synoptic_detector.detect_synoptic_patterns(analysis_days=3)
            
            interference_analysis = {
                'current_synoptic_risk': self._assess_current_synoptic_risk(),
                'recent_interference_events': self._get_recent_interference_events(),
                'pattern_classification': self._classify_current_pattern(),
                'interference_strength': self._calculate_interference_strength(),
                'timing_predictions': self._predict_interference_timing(),
                'override_probability': self._calculate_override_probability()
            }
            
            return interference_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing synoptic interference: {e}")
            return {'error': f'Synoptic analysis failed: {str(e)}'}
    
    def _calculate_enhanced_katabatic_score(self) -> Dict:
        """Calculate enhanced katabatic score with synoptic factors"""
        try:
            # Get base katabatic score
            base_analysis = self.base_weather_analysis.get_current_analysis_summary()
            base_score = base_analysis.get('katabatic_score', {}).get('score', 0)
            
            # Calculate synoptic interference penalty
            synoptic_penalty = self._calculate_synoptic_penalty()
            
            # Calculate mixed pattern adjustments
            pattern_adjustments = self._calculate_pattern_adjustments()
            
            # Calculate temporal stability bonus/penalty
            stability_adjustment = self._calculate_stability_adjustment()
            
            # Calculate final enhanced score
            enhanced_score = base_score + synoptic_penalty + pattern_adjustments + stability_adjustment
            enhanced_score = max(0, min(10, enhanced_score))  # Clamp to 0-10 range
            
            enhanced_scoring = {
                'base_score': base_score,
                'synoptic_penalty': synoptic_penalty,
                'pattern_adjustments': pattern_adjustments,
                'stability_adjustment': stability_adjustment,
                'enhanced_score': enhanced_score,
                'score_breakdown': self._get_enhanced_score_breakdown(
                    base_score, synoptic_penalty, pattern_adjustments, stability_adjustment
                ),
                'confidence_level': self._calculate_enhanced_confidence(enhanced_score),
                'score_explanation': self._explain_enhanced_score(
                    base_score, enhanced_score, synoptic_penalty
                )
            }
            
            return enhanced_scoring
            
        except Exception as e:
            logger.error(f"Error calculating enhanced katabatic score: {e}")
            return {'error': f'Enhanced scoring failed: {str(e)}'}
    
    def _analyze_morning_sustainability(self) -> Dict:
        """Analyze morning session sustainability probability"""
        try:
            sustainability_analysis = {
                'sustainability_score': self._calculate_sustainability_score(),
                'expected_duration': self._estimate_session_duration(),
                'degradation_timeline': self._predict_degradation_timeline(),
                'critical_times': self._identify_critical_times(),
                'session_quality_forecast': self._forecast_session_quality(),
                'early_warning_triggers': self._setup_early_warning_triggers()
            }
            
            return sustainability_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing morning sustainability: {e}")
            return {'error': f'Sustainability analysis failed: {str(e)}'}
    
    def _generate_enhanced_warnings(self) -> Dict:
        """Generate enhanced warnings including synoptic factors"""
        warnings = {
            'synoptic_warnings': [],
            'pattern_warnings': [],
            'timing_warnings': [],
            'sustainability_warnings': [],
            'critical_alerts': []
        }
        
        # Synoptic interference warnings
        synoptic_risk = self._assess_current_synoptic_risk()
        if synoptic_risk.get('risk_level') == 'high':
            warnings['synoptic_warnings'].append(
                f"High synoptic interference risk: {synoptic_risk.get('reason', 'Strong regional weather patterns')}"
            )
        
        # Pattern stability warnings
        pattern_stability = self._assess_pattern_stability()
        if pattern_stability.get('stability') == 'unstable':
            warnings['pattern_warnings'].append(
                f"Unstable wind patterns detected: {pattern_stability.get('reason', 'High variability')}"
            )
        
        # Morning sustainability warnings
        sustainability_score = self._calculate_sustainability_score()
        if sustainability_score < 0.5:
            warnings['sustainability_warnings'].append(
                f"Low morning sustainability: {sustainability_score:.2f} (session likely to fail early)"
            )
        
        # Critical timing warnings
        current_hour = datetime.now().hour
        if 4 <= current_hour <= 8:  # Morning hours
            failure_risk = self._assess_immediate_failure_risk()
            if failure_risk > 0.7:
                warnings['critical_alerts'].append(
                    "CRITICAL: High probability of session failure within next hour - consider ending session"
                )
        
        return warnings
    
    def _generate_session_recommendations(self, enhanced_scoring: Dict, synoptic_analysis: Dict, sustainability_analysis: Dict) -> Dict:
        """Generate session recommendations based on all analyses"""
        recommendations = {
            'session_advice': [],
            'timing_recommendations': [],
            'gear_recommendations': [],
            'safety_considerations': [],
            'alternative_suggestions': []
        }
        
        enhanced_score = enhanced_scoring.get('enhanced_score', 0)
        
        # Session advice based on enhanced score
        if enhanced_score >= 8:
            recommendations['session_advice'].append(
                "Excellent conditions - high probability of successful sustained session"
            )
        elif enhanced_score >= 6:
            recommendations['session_advice'].append(
                "Good conditions with some risk factors - monitor for changes"
            )
        elif enhanced_score >= 4:
            recommendations['session_advice'].append(
                "Marginal conditions - consider shorter session or wait for improvement"
            )
        else:
            recommendations['session_advice'].append(
                "Poor conditions - session likely to fail, consider alternative timing"
            )
        
        # Synoptic-specific recommendations
        synoptic_risk = synoptic_analysis.get('current_synoptic_risk', {}).get('risk_level')
        if synoptic_risk == 'high':
            recommendations['session_advice'].append(
                "Strong synoptic patterns detected - expect variable conditions and potential rapid changes"
            )
        
        # Sustainability recommendations
        sustainability_score = sustainability_analysis.get('sustainability_score', 0.5)
        if sustainability_score < 0.4:
            recommendations['timing_recommendations'].append(
                "Session likely to degrade quickly - plan for shorter duration"
            )
        
        # Safety considerations
        if enhanced_score < 5 and synoptic_risk == 'high':
            recommendations['safety_considerations'].append(
                "High variability expected - stay close to shore and monitor conditions closely"
            )
        
        return recommendations
    
    def _assess_failure_risk(self) -> Dict:
        """Assess overall session failure risk"""
        try:
            # Get current conditions
            today = datetime.now().strftime('%Y-%m-%d')
            df = self.db.get_wind_data(today, today)
            
            if df.empty:
                return {
                    'risk_level': 'unknown',
                    'confidence': 0.0,
                    'reason': 'No current data available'
                }
            
            # Analyze recent data for failure indicators
            df['datetime_obj'] = pd.to_datetime(df['datetime_local'])
            recent_df = df[df['datetime_obj'] >= (datetime.now() - timedelta(hours=2))]
            
            if recent_df.empty:
                return {
                    'risk_level': 'unknown',
                    'confidence': 0.0,
                    'reason': 'No recent data available'
                }
            
            # Calculate failure risk factors
            risk_factors = self._calculate_failure_risk_factors(recent_df)
            
            # Combine risk factors
            overall_risk = self._combine_failure_risk_factors(risk_factors)
            
            # Determine risk level
            if overall_risk >= 0.7:
                risk_level = 'high'
            elif overall_risk >= 0.4:
                risk_level = 'moderate'
            else:
                risk_level = 'low'
            
            return {
                'risk_level': risk_level,
                'risk_score': overall_risk,
                'confidence': abs(overall_risk - 0.5) * 2,  # Distance from uncertain (0.5)
                'risk_factors': risk_factors,
                'time_to_failure_estimate': self._estimate_time_to_failure(overall_risk),
                'mitigation_strategies': self._suggest_mitigation_strategies(risk_factors)
            }
            
        except Exception as e:
            logger.error(f"Error assessing failure risk: {e}")
            return {'error': f'Failure risk assessment failed: {str(e)}'}
    
    # Helper methods for analysis components
    def _assess_current_synoptic_risk(self) -> Dict:
        """Assess current synoptic interference risk"""
        today = datetime.now().strftime('%Y-%m-%d')
        df = self.db.get_wind_data(today, today)
        
        if df.empty:
            return {'risk_level': 'unknown', 'reason': 'No current data'}
        
        # Get recent data (last 2 hours)
        df['datetime_obj'] = pd.to_datetime(df['datetime_local'])
        recent_df = df[df['datetime_obj'] >= (datetime.now() - timedelta(hours=2))]
        
        if recent_df.empty:
            return {'risk_level': 'unknown', 'reason': 'No recent data'}
        
        # Calculate synoptic indicators
        non_katabatic_percentage = len(recent_df[
            ~((recent_df['wind_direction'] >= 225) & (recent_df['wind_direction'] <= 315))
        ]) / len(recent_df) * 100
        
        avg_speed = recent_df['wind_speed'].mean()
        direction_variability = recent_df['wind_direction'].std()
        
        # Assess risk level
        if non_katabatic_percentage > 70 and avg_speed > 15:
            risk_level = 'high'
            reason = f'Strong non-katabatic winds ({avg_speed:.1f} mph, {non_katabatic_percentage:.1f}% non-katabatic)'
        elif non_katabatic_percentage > 50 or direction_variability > 45:
            risk_level = 'moderate'
            reason = f'Mixed patterns detected (variability: {direction_variability:.1f}°)'
        else:
            risk_level = 'low'
            reason = 'Stable katabatic-favorable patterns'
        
        return {
            'risk_level': risk_level,
            'reason': reason,
            'non_katabatic_percentage': non_katabatic_percentage,
            'direction_variability': direction_variability,
            'avg_speed': avg_speed
        }
    
    def _get_recent_interference_events(self) -> List[Dict]:
        """Get recent synoptic interference events"""
        try:
            synoptic_results = self.synoptic_detector.detect_synoptic_patterns(analysis_days=3)
            interference_events = synoptic_results.get('interference_events', {}).get('detected_events', [])
            
            # Return last 3 events
            return interference_events[-3:] if interference_events else []
            
        except Exception as e:
            logger.warning(f"Could not get recent interference events: {e}")
            return []
    
    def _classify_current_pattern(self) -> Dict:
        """Classify current wind pattern"""
        today = datetime.now().strftime('%Y-%m-%d')
        df = self.db.get_wind_data(today, today)
        
        if df.empty:
            return {'pattern_type': 'unknown', 'confidence': 0.0}
        
        # Use synoptic detector's classification
        try:
            daily_classification = self.synoptic_detector._classify_daily_pattern(df)
            return {
                'pattern_type': daily_classification['dominant_pattern'],
                'confidence': daily_classification['confidence'],
                'katabatic_score': daily_classification['katabatic_score'],
                'synoptic_score': daily_classification['synoptic_score']
            }
        except Exception as e:
            logger.warning(f"Could not classify current pattern: {e}")
            return {'pattern_type': 'unknown', 'confidence': 0.0}
    
    def _calculate_interference_strength(self) -> float:
        """Calculate strength of current synoptic interference"""
        synoptic_risk = self._assess_current_synoptic_risk()
        
        risk_levels = {'low': 0.2, 'moderate': 0.5, 'high': 0.8, 'unknown': 0.3}
        return risk_levels.get(synoptic_risk.get('risk_level'), 0.3)
    
    def _predict_interference_timing(self) -> Dict:
        """Predict when synoptic interference might occur"""
        current_hour = datetime.now().hour
        
        # Simple timing predictions based on current conditions
        if 4 <= current_hour <= 8:
            return {
                'immediate_risk': True,
                'peak_interference_time': 'Currently in high-risk period',
                'duration_estimate': f'{8 - current_hour} hours remaining in morning window'
            }
        else:
            return {
                'immediate_risk': False,
                'peak_interference_time': 'Morning transition period (6-8am)',
                'duration_estimate': 'Monitor overnight development'
            }
    
    def _calculate_override_probability(self) -> float:
        """Calculate probability of synoptic override of katabatic patterns"""
        interference_strength = self._calculate_interference_strength()
        pattern_classification = self._classify_current_pattern()
        
        # Base probability on pattern type and interference strength
        if pattern_classification['pattern_type'] == 'synoptic':
            return min(0.9, 0.7 + interference_strength * 0.3)
        elif pattern_classification['pattern_type'] == 'mixed':
            return 0.5 + interference_strength * 0.3
        else:  # katabatic
            return interference_strength * 0.4
    
    def _calculate_synoptic_penalty(self) -> float:
        """Calculate penalty to katabatic score due to synoptic interference"""
        interference_strength = self._calculate_interference_strength()
        override_probability = self._calculate_override_probability()
        
        # Penalty ranges from 0 to -3 points
        penalty = -(interference_strength * override_probability * 3)
        return penalty
    
    def _calculate_pattern_adjustments(self) -> float:
        """Calculate adjustments based on pattern mixing"""
        pattern_classification = self._classify_current_pattern()
        
        pattern_type = pattern_classification.get('pattern_type', 'unknown')
        confidence = pattern_classification.get('confidence', 0.5)
        
        if pattern_type == 'katabatic' and confidence > 0.8:
            return 1.0  # Bonus for strong katabatic pattern
        elif pattern_type == 'mixed':
            return -0.5  # Small penalty for mixed patterns
        elif pattern_type == 'synoptic':
            return -1.5  # Larger penalty for synoptic dominance
        else:
            return 0.0
    
    def _calculate_stability_adjustment(self) -> float:
        """Calculate adjustment based on pattern stability"""
        stability = self._assess_pattern_stability()
        
        if stability.get('stability') == 'stable':
            return 0.5  # Bonus for stable patterns
        elif stability.get('stability') == 'unstable':
            return -1.0  # Penalty for unstable patterns
        else:
            return 0.0
    
    def _assess_pattern_stability(self) -> Dict:
        """Assess current pattern stability"""
        today = datetime.now().strftime('%Y-%m-%d')
        df = self.db.get_wind_data(today, today)
        
        if df.empty:
            return {'stability': 'unknown', 'reason': 'No data'}
        
        # Get recent data for stability assessment
        df['datetime_obj'] = pd.to_datetime(df['datetime_local'])
        recent_df = df[df['datetime_obj'] >= (datetime.now() - timedelta(hours=2))]
        
        if len(recent_df) < 6:
            return {'stability': 'unknown', 'reason': 'Insufficient recent data'}
        
        # Calculate stability metrics
        direction_std = recent_df['wind_direction'].std()
        speed_cv = recent_df['wind_speed'].std() / recent_df['wind_speed'].mean() if recent_df['wind_speed'].mean() > 0 else 0
        
        if direction_std < 30 and speed_cv < 0.3:
            return {'stability': 'stable', 'reason': 'Low variability in direction and speed'}
        elif direction_std > 60 or speed_cv > 0.6:
            return {'stability': 'unstable', 'reason': 'High variability in wind patterns'}
        else:
            return {'stability': 'moderate', 'reason': 'Some variability but not extreme'}
    
    def _get_enhanced_score_breakdown(self, base_score: float, synoptic_penalty: float, pattern_adjustments: float, stability_adjustment: float) -> Dict:
        """Get detailed breakdown of enhanced score"""
        return {
            'base_katabatic_score': base_score,
            'synoptic_interference_penalty': synoptic_penalty,
            'pattern_mixing_adjustment': pattern_adjustments,
            'stability_adjustment': stability_adjustment,
            'total_adjustments': synoptic_penalty + pattern_adjustments + stability_adjustment,
            'explanation': f"Base score {base_score:.1f} adjusted by {(synoptic_penalty + pattern_adjustments + stability_adjustment):+.1f} for synoptic/pattern factors"
        }
    
    def _calculate_enhanced_confidence(self, enhanced_score: float) -> str:
        """Calculate confidence level for enhanced score"""
        if enhanced_score >= 8:
            return 'VERY HIGH'
        elif enhanced_score >= 6:
            return 'HIGH'
        elif enhanced_score >= 4:
            return 'MODERATE'
        elif enhanced_score >= 2:
            return 'LOW'
        else:
            return 'VERY LOW'
    
    def _explain_enhanced_score(self, base_score: float, enhanced_score: float, synoptic_penalty: float) -> str:
        """Explain the enhanced score calculation"""
        if abs(enhanced_score - base_score) < 0.1:
            return "Score unchanged - no significant synoptic interference detected"
        elif enhanced_score < base_score:
            return f"Score reduced by {base_score - enhanced_score:.1f} due to synoptic interference and pattern instability"
        else:
            return f"Score increased by {enhanced_score - base_score:.1f} due to stable katabatic patterns"
    
    def _calculate_sustainability_score(self) -> float:
        """Calculate morning session sustainability score"""
        # Combine multiple factors for sustainability
        pattern_stability = self._assess_pattern_stability()
        synoptic_risk = self._assess_current_synoptic_risk()
        
        # Base sustainability score
        sustainability = 0.5
        
        # Adjust for pattern stability
        if pattern_stability.get('stability') == 'stable':
            sustainability += 0.3
        elif pattern_stability.get('stability') == 'unstable':
            sustainability -= 0.3
        
        # Adjust for synoptic risk
        risk_level = synoptic_risk.get('risk_level')
        if risk_level == 'low':
            sustainability += 0.2
        elif risk_level == 'high':
            sustainability -= 0.4
        
        # Clamp to valid range
        return max(0.0, min(1.0, sustainability))
    
    def _estimate_session_duration(self) -> str:
        """Estimate expected session duration"""
        sustainability_score = self._calculate_sustainability_score()
        
        if sustainability_score >= 0.8:
            return "3-4 hours (sustained conditions expected)"
        elif sustainability_score >= 0.6:
            return "2-3 hours (generally stable)"
        elif sustainability_score >= 0.4:
            return "1-2 hours (monitor for changes)"
        else:
            return "< 1 hour (high degradation risk)"
    
    def _predict_degradation_timeline(self) -> Dict:
        """Predict when conditions might start degrading"""
        current_hour = datetime.now().hour
        
        if 4 <= current_hour <= 6:
            return {
                'degradation_start_time': '7:00-8:00 AM',
                'reason': 'Morning heating effects typically begin',
                'confidence': 'moderate'
            }
        elif 6 <= current_hour <= 8:
            return {
                'degradation_start_time': 'Immediate risk',
                'reason': 'Currently in high-risk degradation period',
                'confidence': 'high'
            }
        else:
            return {
                'degradation_start_time': 'Unknown',
                'reason': 'Outside typical monitoring window',
                'confidence': 'low'
            }
    
    def _identify_critical_times(self) -> List[str]:
        """Identify critical times for monitoring"""
        return [
            '6:15 AM - Historical failure time mentioned by user',
            '7:00 AM - Typical morning heating onset',
            '8:00 AM - End of prime katabatic window'
        ]
    
    def _forecast_session_quality(self) -> Dict:
        """Forecast session quality over time"""
        current_hour = datetime.now().hour
        
        if 4 <= current_hour <= 8:
            return {
                'current_quality': 'Monitor real-time',
                'quality_trend': 'Likely declining due to morning heating',
                'peak_quality_time': 'Early morning hours (4-6 AM)'
            }
        else:
            return {
                'current_quality': 'Outside prime window',
                'quality_trend': 'Variable based on synoptic patterns',
                'peak_quality_time': 'Early morning hours (4-6 AM tomorrow)'
            }
    
    def _setup_early_warning_triggers(self) -> List[str]:
        """Setup early warning triggers for monitoring"""
        return [
            'Direction change > 30° in 30 minutes',
            'Wind speed drop > 20% in 30 minutes',
            'Non-katabatic wind dominance > 70%',
            'Pattern consistency score < 0.6'
        ]
    
    def _assess_immediate_failure_risk(self) -> float:
        """Assess immediate (next hour) failure risk"""
        today = datetime.now().strftime('%Y-%m-%d')
        df = self.db.get_wind_data(today, today)
        
        if df.empty:
            return 0.5  # Unknown risk
        
        # Get very recent data (last 30 minutes)
        df['datetime_obj'] = pd.to_datetime(df['datetime_local'])
        recent_df = df[df['datetime_obj'] >= (datetime.now() - timedelta(minutes=30))]
        
        if recent_df.empty:
            return 0.5  # Unknown risk
        
        # Calculate immediate risk factors
        direction_instability = recent_df['wind_direction'].std() / 180  # Normalize to 0-1
        
        # Speed trend (negative slope indicates declining winds)
        if len(recent_df) > 3:
            speed_trend = np.polyfit(range(len(recent_df)), recent_df['wind_speed'], 1)[0]
            speed_decline_risk = max(0, -speed_trend / 5)  # Normalize declining trend
        else:
            speed_decline_risk = 0
        
        # Synoptic interference
        synoptic_risk_level = self._assess_current_synoptic_risk().get('risk_level', 'low')
        synoptic_risk_score = {'low': 0.2, 'moderate': 0.5, 'high': 0.8}.get(synoptic_risk_level, 0.3)
        
        # Combine risk factors (weighted average)
        immediate_risk = (direction_instability * 0.4 + speed_decline_risk * 0.4 + synoptic_risk_score * 0.2)
        
        return min(1.0, immediate_risk)
    
    def _calculate_failure_risk_factors(self, recent_df: pd.DataFrame) -> Dict:
        """Calculate specific failure risk factors"""
        risk_factors = {}
        
        # Direction instability
        risk_factors['direction_instability'] = recent_df['wind_direction'].std() / 180
        
        # Speed decline trend
        if len(recent_df) > 3:
            speed_trend = np.polyfit(range(len(recent_df)), recent_df['wind_speed'], 1)[0]
            risk_factors['speed_decline'] = max(0, -speed_trend / 5)
        else:
            risk_factors['speed_decline'] = 0
        
        # Non-katabatic dominance
        non_katabatic_count = len(recent_df[
            ~((recent_df['wind_direction'] >= 225) & (recent_df['wind_direction'] <= 315))
        ])
        risk_factors['synoptic_dominance'] = non_katabatic_count / len(recent_df)
        
        # Time-based risk (later in morning = higher risk)
        current_hour = datetime.now().hour
        if current_hour >= 6:
            risk_factors['timing_risk'] = min(1.0, (current_hour - 6) / 3)  # Increase risk after 6am
        else:
            risk_factors['timing_risk'] = 0
        
        return risk_factors
    
    def _combine_failure_risk_factors(self, risk_factors: Dict) -> float:
        """Combine risk factors into overall failure risk"""
        if not risk_factors:
            return 0.5
        
        # Weighted combination
        weights = {
            'direction_instability': 0.25,
            'speed_decline': 0.3,
            'synoptic_dominance': 0.3,
            'timing_risk': 0.15
        }
        
        total_risk = 0.0
        total_weight = 0.0
        
        for factor, weight in weights.items():
            if factor in risk_factors:
                total_risk += risk_factors[factor] * weight
                total_weight += weight
        
        return total_risk / total_weight if total_weight > 0 else 0.5
    
    def _estimate_time_to_failure(self, risk_score: float) -> str:
        """Estimate time until potential session failure"""
        if risk_score >= 0.8:
            return "< 30 minutes"
        elif risk_score >= 0.6:
            return "30-60 minutes"
        elif risk_score >= 0.4:
            return "1-2 hours"
        else:
            return "> 2 hours"
    
    def _suggest_mitigation_strategies(self, risk_factors: Dict) -> List[str]:
        """Suggest strategies to mitigate identified risks"""
        strategies = []
        
        if risk_factors.get('direction_instability', 0) > 0.5:
            strategies.append("Monitor wind direction closely - prepare for rapid changes")
        
        if risk_factors.get('speed_decline', 0) > 0.5:
            strategies.append("Winds are declining - consider shorter session or move to windier area")
        
        if risk_factors.get('synoptic_dominance', 0) > 0.6:
            strategies.append("Synoptic patterns dominating - expect variable and potentially gusty conditions")
        
        if risk_factors.get('timing_risk', 0) > 0.5:
            strategies.append("Morning heating effects increasing - session quality likely to degrade")
        
        return strategies if strategies else ["Continue monitoring - no immediate mitigation needed"]

def main():
    """Main function to test enhanced weather analysis"""
    enhanced_analysis = EnhancedWeatherAnalysis()
    
    print("🌟 Enhanced Weather Analysis with Synoptic Detection")
    print("=" * 60)
    
    results = enhanced_analysis.get_enhanced_katabatic_analysis()
    
    # Print enhanced scoring
    if 'enhanced_scoring' in results and 'error' not in results['enhanced_scoring']:
        scoring = results['enhanced_scoring']
        print(f"\n📊 ENHANCED KATABATIC SCORING:")
        print(f"Base score: {scoring['base_score']:.1f}/10")
        print(f"Enhanced score: {scoring['enhanced_score']:.1f}/10")
        print(f"Confidence: {scoring['confidence_level']}")
        print(f"Explanation: {scoring['score_explanation']}")
        
        breakdown = scoring.get('score_breakdown', {})
        print(f"  Synoptic penalty: {breakdown.get('synoptic_interference_penalty', 0):+.1f}")
        print(f"  Pattern adjustment: {breakdown.get('pattern_mixing_adjustment', 0):+.1f}")
        print(f"  Stability adjustment: {breakdown.get('stability_adjustment', 0):+.1f}")
    
    # Print synoptic interference analysis
    if 'synoptic_interference' in results and 'error' not in results['synoptic_interference']:
        synoptic = results['synoptic_interference']
        print(f"\n🌀 SYNOPTIC INTERFERENCE ANALYSIS:")
        
        current_risk = synoptic.get('current_synoptic_risk', {})
        print(f"Risk level: {current_risk.get('risk_level', 'unknown').upper()}")
        print(f"Override probability: {synoptic.get('override_probability', 0):.1%}")
        
        pattern = synoptic.get('pattern_classification', {})
        print(f"Current pattern: {pattern.get('pattern_type', 'unknown')} (confidence: {pattern.get('confidence', 0):.1%})")
    
    # Print sustainability analysis
    if 'morning_sustainability' in results and 'error' not in results['morning_sustainability']:
        sustainability = results['morning_sustainability']
        print(f"\n⏱️ MORNING SUSTAINABILITY:")
        print(f"Sustainability score: {sustainability.get('sustainability_score', 0):.2f}")
        print(f"Expected duration: {sustainability.get('expected_duration', 'unknown')}")
        
        degradation = sustainability.get('degradation_timeline', {})
        print(f"Degradation start: {degradation.get('degradation_start_time', 'unknown')}")
    
    # Print failure risk assessment
    if 'failure_risk_assessment' in results and 'error' not in results['failure_risk_assessment']:
        risk_assessment = results['failure_risk_assessment']
        print(f"\n⚠️ FAILURE RISK ASSESSMENT:")
        print(f"Risk level: {risk_assessment.get('risk_level', 'unknown').upper()}")
        print(f"Risk score: {risk_assessment.get('risk_score', 0):.2f}")
        print(f"Time to failure: {risk_assessment.get('time_to_failure_estimate', 'unknown')}")
        
        mitigation = risk_assessment.get('mitigation_strategies', [])
        if mitigation:
            print(f"Mitigation strategies:")
            for strategy in mitigation[:3]:
                print(f"  • {strategy}")
    
    # Print recommendations
    if 'session_recommendations' in results:
        recommendations = results['session_recommendations']
        print(f"\n💡 SESSION RECOMMENDATIONS:")
        
        session_advice = recommendations.get('session_advice', [])
        for advice in session_advice[:2]:
            print(f"  • {advice}")
        
        safety = recommendations.get('safety_considerations', [])
        if safety:
            print(f"\nSafety considerations:")
            for consideration in safety:
                print(f"  ⚠️ {consideration}")
    
    return results

if __name__ == "__main__":
    main()
