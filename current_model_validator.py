"""
Current Model Validation
Analyzes recent prediction accuracy and identifies systematic failures
in the katabatic wind prediction system.
"""
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sqlite3

from database import WindDatabase
from prediction_tracker import PredictionTracker
from weather_analysis_summary import WeatherAnalysisSummary

# Configure logging  
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CurrentModelValidator:
    """Validates current prediction model performance and identifies failure modes"""
    
    def __init__(self):
        """Initialize the validator"""
        self.db = WindDatabase()
        try:
            self.tracker = PredictionTracker()
        except Exception as e:
            logger.warning(f"Could not initialize prediction tracker: {e}")
            self.tracker = None
        
        self.weather_summary = WeatherAnalysisSummary()
        logger.info("Current model validator initialized")
    
    def validate_current_model(self, days_back: int = 30) -> Dict:
        """
        Comprehensive validation of current prediction model
        
        Args:
            days_back: Number of days to analyze
            
        Returns:
            Dict: Complete validation results
        """
        logger.info(f"Validating current model performance over last {days_back} days")
        
        validation_results = {
            'analysis_period': f"Last {days_back} days",
            'analysis_timestamp': datetime.now().isoformat(),
            'prediction_accuracy': {},
            'failure_modes': {},
            'score_calibration': {},
            'systematic_issues': {},
            'recommendations': {}
        }
        
        # Analyze prediction accuracy
        validation_results['prediction_accuracy'] = self._analyze_prediction_accuracy(days_back)
        
        # Identify failure modes
        validation_results['failure_modes'] = self._identify_failure_modes(days_back)
        
        # Analyze score calibration
        validation_results['score_calibration'] = self._analyze_score_calibration(days_back)
        
        # Identify systematic issues
        validation_results['systematic_issues'] = self._identify_systematic_issues(days_back)
        
        # Generate recommendations
        validation_results['recommendations'] = self._generate_recommendations(validation_results)
        
        return validation_results
    
    def _analyze_prediction_accuracy(self, days_back: int) -> Dict:
        """Analyze overall prediction accuracy"""
        if not self.tracker:
            return {'error': 'Prediction tracker not available'}
        
        try:
            # Get recent predictions
            recent_predictions = self.tracker.db.get_predictions_needing_verification(days_old=days_back)
            
            if not recent_predictions:
                return {'error': 'No recent predictions found'}
            
            accuracy_analysis = {
                'total_predictions': len(recent_predictions),
                'verified_predictions': 0,
                'pending_verification': 0,
                'overall_accuracy': 0.0,
                'accuracy_by_confidence': {},
                'accuracy_by_score_range': {},
                'prediction_details': []
            }
            
            verified_count = 0
            total_accuracy = 0.0
            confidence_stats = {'HIGH': [], 'MEDIUM': [], 'LOW': [], 'VERY LOW': []}
            score_range_stats = {'7-10': [], '5-6': [], '3-4': [], '0-2': []}
            
            for pred in recent_predictions:
                pred_detail = {
                    'date': pred['target_date'],
                    'confidence': pred['confidence_level'],
                    'score': pred['katabatic_score'],
                    'prediction': pred['prediction_text']
                }
                
                # Try to verify prediction
                try:
                    accuracy = self.tracker.verify_prediction(pred['id'])
                    if accuracy is not None:
                        verified_count += 1
                        total_accuracy += accuracy
                        pred_detail['accuracy'] = accuracy
                        pred_detail['status'] = 'verified'
                        
                        # Group by confidence
                        if pred['confidence_level'] in confidence_stats:
                            confidence_stats[pred['confidence_level']].append(accuracy)
                        
                        # Group by score range
                        score = pred['katabatic_score']
                        if score >= 7:
                            score_range_stats['7-10'].append(accuracy)
                        elif score >= 5:
                            score_range_stats['5-6'].append(accuracy)
                        elif score >= 3:
                            score_range_stats['3-4'].append(accuracy)
                        else:
                            score_range_stats['0-2'].append(accuracy)
                    else:
                        pred_detail['status'] = 'pending'
                        accuracy_analysis['pending_verification'] += 1
                except Exception as e:
                    pred_detail['status'] = f'error: {str(e)}'
                
                accuracy_analysis['prediction_details'].append(pred_detail)
            
            # Calculate overall metrics
            if verified_count > 0:
                accuracy_analysis['verified_predictions'] = verified_count
                accuracy_analysis['overall_accuracy'] = total_accuracy / verified_count
                
                # Calculate accuracy by confidence
                for confidence, accuracies in confidence_stats.items():
                    if accuracies:
                        accuracy_analysis['accuracy_by_confidence'][confidence] = {
                            'count': len(accuracies),
                            'avg_accuracy': np.mean(accuracies),
                            'std_accuracy': np.std(accuracies)
                        }
                
                # Calculate accuracy by score range
                for score_range, accuracies in score_range_stats.items():
                    if accuracies:
                        accuracy_analysis['accuracy_by_score_range'][score_range] = {
                            'count': len(accuracies),
                            'avg_accuracy': np.mean(accuracies),
                            'std_accuracy': np.std(accuracies)
                        }
            
            return accuracy_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing prediction accuracy: {e}")
            return {'error': f'Analysis failed: {str(e)}'}
    
    def _identify_failure_modes(self, days_back: int) -> Dict:
        """Identify common failure modes in predictions"""
        failure_modes = {
            'direction_change_failures': [],
            'speed_drop_failures': [],
            'timing_failures': [],
            'synoptic_override_failures': [],
            'false_positive_patterns': []
        }
        
        # Get recent days with poor outcomes
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=days_back)).strftime('%Y-%m-%d')
        
        # Analyze each day for failure patterns
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        end_date_obj = datetime.strptime(end_date, '%Y-%m-%d')
        
        while current_date <= end_date_obj:
            date_str = current_date.strftime('%Y-%m-%d')
            failure_analysis = self._analyze_day_for_failures(date_str)
            
            if failure_analysis and failure_analysis.get('failure_detected'):
                failure_type = failure_analysis.get('failure_type', 'unknown')
                failure_modes[f"{failure_type}_failures"].append({
                    'date': date_str,
                    'details': failure_analysis
                })
            
            current_date += timedelta(days=1)
        
        # Summarize failure patterns
        failure_summary = {}
        for failure_type, failures in failure_modes.items():
            if failures:
                failure_summary[failure_type] = {
                    'count': len(failures),
                    'percentage': len(failures) / days_back * 100,
                    'recent_examples': failures[-3:],  # Last 3 examples
                    'common_characteristics': self._extract_failure_characteristics(failures)
                }
        
        return {
            'failure_modes': failure_modes,
            'failure_summary': failure_summary,
            'total_failure_days': sum(len(failures) for failures in failure_modes.values()),
            'most_common_failure': max(failure_summary.items(), key=lambda x: x[1]['count'])[0] if failure_summary else None
        }
    
    def _analyze_score_calibration(self, days_back: int) -> Dict:
        """Analyze if katabatic scores correlate with actual outcomes"""
        calibration_analysis = {
            'score_vs_outcome': {},
            'overconfidence_issues': [],
            'underconfidence_issues': [],
            'calibration_recommendations': []
        }
        
        # Get recent wind data to compare scores with outcomes
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=days_back)).strftime('%Y-%m-%d')
        
        score_outcome_data = []
        
        # For each day, get the prediction score and actual outcome
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        end_date_obj = datetime.strptime(end_date, '%Y-%m-%d')
        
        while current_date <= end_date_obj:
            date_str = current_date.strftime('%Y-%m-%d')
            
            # Get prediction score for this date (if available)
            prediction_score = self._get_prediction_score_for_date(date_str)
            
            # Get actual wind outcome
            actual_outcome = self._get_actual_outcome_for_date(date_str)
            
            if prediction_score is not None and actual_outcome is not None:
                score_outcome_data.append({
                    'date': date_str,
                    'predicted_score': prediction_score,
                    'actual_outcome': actual_outcome,
                    'outcome_score': self._convert_outcome_to_score(actual_outcome)
                })
            
            current_date += timedelta(days=1)
        
        if score_outcome_data:
            # Analyze correlation
            predicted_scores = [d['predicted_score'] for d in score_outcome_data]
            outcome_scores = [d['outcome_score'] for d in score_outcome_data]
            
            if len(predicted_scores) > 1:
                correlation = np.corrcoef(predicted_scores, outcome_scores)[0, 1]
                calibration_analysis['score_vs_outcome'] = {
                    'correlation': correlation,
                    'data_points': len(score_outcome_data),
                    'avg_predicted_score': np.mean(predicted_scores),
                    'avg_outcome_score': np.mean(outcome_scores),
                    'score_bias': np.mean(predicted_scores) - np.mean(outcome_scores)
                }
                
                # Identify over/under confidence
                for data_point in score_outcome_data:
                    diff = data_point['predicted_score'] - data_point['outcome_score']
                    if diff > 3:  # Significantly overconfident
                        calibration_analysis['overconfidence_issues'].append(data_point)
                    elif diff < -3:  # Significantly underconfident
                        calibration_analysis['underconfidence_issues'].append(data_point)
        
        return calibration_analysis
    
    def _identify_systematic_issues(self, days_back: int) -> Dict:
        """Identify systematic issues in the prediction model"""
        systematic_issues = {
            'consistent_biases': [],
            'missing_factors': [],
            'timing_issues': [],
            'pattern_recognition_gaps': []
        }
        
        # Analyze for consistent biases
        systematic_issues['consistent_biases'] = self._detect_consistent_biases(days_back)
        
        # Identify missing factors
        systematic_issues['missing_factors'] = self._identify_missing_factors(days_back)
        
        # Analyze timing issues
        systematic_issues['timing_issues'] = self._analyze_timing_issues(days_back)
        
        # Identify pattern recognition gaps
        systematic_issues['pattern_recognition_gaps'] = self._identify_pattern_gaps(days_back)
        
        return systematic_issues
    
    def _generate_recommendations(self, validation_results: Dict) -> Dict:
        """Generate recommendations for model improvement"""
        recommendations = {
            'immediate_fixes': [],
            'model_improvements': [],
            'data_collection_needs': [],
            'validation_processes': []
        }
        
        # Based on accuracy analysis
        accuracy = validation_results.get('prediction_accuracy', {})
        if accuracy.get('overall_accuracy', 0) < 0.7:
            recommendations['immediate_fixes'].append(
                "Overall accuracy is below 70% - model needs significant recalibration"
            )
        
        # Based on failure modes
        failure_modes = validation_results.get('failure_modes', {})
        if failure_modes.get('most_common_failure'):
            most_common = failure_modes['most_common_failure']
            recommendations['model_improvements'].append(
                f"Address most common failure mode: {most_common}"
            )
        
        # Based on score calibration
        calibration = validation_results.get('score_calibration', {})
        score_vs_outcome = calibration.get('score_vs_outcome', {})
        if score_vs_outcome.get('correlation', 0) < 0.5:
            recommendations['immediate_fixes'].append(
                "Katabatic scores poorly correlate with outcomes - scoring algorithm needs revision"
            )
        
        # Based on systematic issues
        systematic = validation_results.get('systematic_issues', {})
        if systematic.get('missing_factors'):
            for factor in systematic['missing_factors'][:3]:  # Top 3
                recommendations['data_collection_needs'].append(
                    f"Add missing factor: {factor}"
                )
        
        return recommendations
    
    # Helper methods
    def _analyze_day_for_failures(self, date: str) -> Optional[Dict]:
        """Analyze a specific day for failure patterns"""
        # Get wind data for the day
        df = self.db.get_wind_data(date, date)
        
        if df.empty:
            return None
        
        # Convert datetime for analysis
        df['datetime_obj'] = pd.to_datetime(df['datetime_local'])
        df['hour'] = df['datetime_obj'].dt.hour
        
        # Focus on morning period (4am-8am)
        morning_df = df[df['hour'].between(4, 8)]
        
        if morning_df.empty:
            return None
        
        failure_analysis = {
            'failure_detected': False,
            'failure_type': None,
            'details': {}
        }
        
        # Check for direction change failure
        if len(morning_df) > 10:
            direction_std = morning_df['wind_direction'].std()
            if direction_std > 45:  # High direction variability
                direction_changes = self._detect_direction_changes(morning_df)
                if direction_changes['major_shifts'] > 2:
                    failure_analysis['failure_detected'] = True
                    failure_analysis['failure_type'] = 'direction_change'
                    failure_analysis['details'] = direction_changes
        
        # Check for speed drop failure
        if len(morning_df) > 5:
            speed_trend = self._analyze_speed_degradation(morning_df)
            if speed_trend['degradation_rate'] < -2:  # Significant speed drop
                failure_analysis['failure_detected'] = True
                failure_analysis['failure_type'] = 'speed_drop'
                failure_analysis['details'] = speed_trend
        
        # Check for timing failure (good winds at wrong time)
        peak_analysis = self._analyze_peak_timing(morning_df)
        if peak_analysis['peak_too_early'] or peak_analysis['peak_too_late']:
            failure_analysis['failure_detected'] = True
            failure_analysis['failure_type'] = 'timing'
            failure_analysis['details'] = peak_analysis
        
        return failure_analysis
    
    def _extract_failure_characteristics(self, failures: List[Dict]) -> List[str]:
        """Extract common characteristics from failure examples"""
        characteristics = []
        
        if len(failures) > 2:
            characteristics.append(f"Occurs frequently ({len(failures)} times)")
            
            # Look for common patterns in the details
            dates = [f['date'] for f in failures]
            if len(set(dates)) < len(dates):
                characteristics.append("Some dates show multiple failure modes")
        
        return characteristics
    
    def _get_prediction_score_for_date(self, date: str) -> Optional[float]:
        """Get prediction score for a specific date"""
        if not self.tracker:
            return None
        
        try:
            # Look for predictions made for this target date
            with self.tracker.db._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT katabatic_score FROM katabatic_predictions 
                    WHERE target_date = ? 
                    ORDER BY prediction_timestamp DESC 
                    LIMIT 1
                ''', (date,))
                result = cursor.fetchone()
                return result[0] if result else None
        except:
            return None
    
    def _get_actual_outcome_for_date(self, date: str) -> Optional[Dict]:
        """Get actual wind outcome for a specific date"""
        df = self.db.get_wind_data(date, date)
        
        if df.empty:
            return None
        
        # Focus on morning hours
        df['hour'] = pd.to_datetime(df['datetime_local']).dt.hour
        morning_df = df[df['hour'].between(6, 8)]
        
        if morning_df.empty:
            return None
        
        return {
            'avg_speed': morning_df['wind_speed'].mean(),
            'max_speed': morning_df['wind_speed'].max(),
            'strong_wind_percentage': len(morning_df[morning_df['wind_speed'] >= 15]) / len(morning_df) * 100,
            'avg_direction': morning_df['wind_direction'].mean(),
            'direction_consistency': 1 - (morning_df['wind_direction'].std() / 180)
        }
    
    def _convert_outcome_to_score(self, outcome: Dict) -> float:
        """Convert actual outcome to a comparable score (0-10)"""
        # Simple scoring based on morning performance
        speed_score = min(10, outcome['avg_speed'] * 0.5)  # Speed component
        consistency_score = outcome['direction_consistency'] * 3  # Consistency component
        strong_wind_score = outcome['strong_wind_percentage'] * 0.07  # Strong wind component
        
        return min(10, speed_score + consistency_score + strong_wind_score)
    
    def _detect_consistent_biases(self, days_back: int) -> List[str]:
        """Detect consistent biases in predictions"""
        biases = []
        
        # Analyze if model consistently over/under predicts
        # This would need actual prediction vs outcome data
        biases.append("Analysis requires more prediction-outcome pairs")
        
        return biases
    
    def _identify_missing_factors(self, days_back: int) -> List[str]:
        """Identify factors that might be missing from the model"""
        missing_factors = [
            "Synoptic weather system strength/proximity",
            "Regional pressure gradient trends",
            "Morning heating rate prediction",
            "Multi-day weather pattern context",
            "Seasonal adjustment factors"
        ]
        
        return missing_factors
    
    def _analyze_timing_issues(self, days_back: int) -> List[Dict]:
        """Analyze timing-related prediction issues"""
        timing_issues = []
        
        # Placeholder for timing analysis
        timing_issues.append({
            'issue': 'Morning transition prediction',
            'description': 'Model may not account for morning heating effects',
            'frequency': 'Common'
        })
        
        return timing_issues
    
    def _identify_pattern_gaps(self, days_back: int) -> List[str]:
        """Identify gaps in pattern recognition"""
        pattern_gaps = [
            "Synoptic vs katabatic pattern discrimination",
            "Mixed pattern recognition (katabatic + synoptic)",
            "Failed katabatic onset detection",
            "Regional weather system override prediction"
        ]
        
        return pattern_gaps
    
    def _detect_direction_changes(self, df: pd.DataFrame) -> Dict:
        """Detect major direction changes in wind data"""
        changes = {
            'major_shifts': 0,
            'max_shift': 0,
            'shift_details': []
        }
        
        if len(df) < 2:
            return changes
        
        # Simple analysis of direction changes
        directions = df['wind_direction'].values
        for i in range(1, len(directions)):
            diff = abs(directions[i] - directions[i-1])
            # Handle circular nature of directions
            if diff > 180:
                diff = 360 - diff
            
            if diff > 30:  # Significant change
                changes['major_shifts'] += 1
                changes['max_shift'] = max(changes['max_shift'], diff)
        
        return changes
    
    def _analyze_speed_degradation(self, df: pd.DataFrame) -> Dict:
        """Analyze speed degradation rate"""
        if len(df) < 2:
            return {'degradation_rate': 0}
        
        # Calculate linear trend
        x = range(len(df))
        y = df['wind_speed'].values
        slope = np.polyfit(x, y, 1)[0]
        
        return {
            'degradation_rate': slope * 12,  # Per hour (assuming 5-min intervals)
            'initial_speed': df['wind_speed'].iloc[0],
            'final_speed': df['wind_speed'].iloc[-1],
            'total_drop': df['wind_speed'].iloc[0] - df['wind_speed'].iloc[-1]
        }
    
    def _analyze_peak_timing(self, df: pd.DataFrame) -> Dict:
        """Analyze if peak winds occurred at appropriate times"""
        if df.empty:
            return {'peak_too_early': False, 'peak_too_late': False}
        
        max_speed_idx = df['wind_speed'].idxmax()
        peak_hour = df.loc[max_speed_idx, 'hour']
        
        return {
            'peak_hour': peak_hour,
            'peak_too_early': peak_hour < 5,  # Before 5am
            'peak_too_late': peak_hour > 7,   # After 7am
            'optimal_timing': 5 <= peak_hour <= 7
        }

def main():
    """Main function to run model validation"""
    validator = CurrentModelValidator()
    
    print("🔍 Validating Current Prediction Model...")
    print("=" * 50)
    
    results = validator.validate_current_model(days_back=14)
    
    # Print key findings
    print("\n📊 PREDICTION ACCURACY:")
    print("-" * 25)
    accuracy = results.get('prediction_accuracy', {})
    if 'error' in accuracy:
        print(f"❌ {accuracy['error']}")
    else:
        print(f"Total predictions: {accuracy.get('total_predictions', 0)}")
        print(f"Verified predictions: {accuracy.get('verified_predictions', 0)}")
        print(f"Overall accuracy: {accuracy.get('overall_accuracy', 0):.2%}")
        
        # Show accuracy by confidence
        by_confidence = accuracy.get('accuracy_by_confidence', {})
        for confidence, stats in by_confidence.items():
            print(f"  {confidence}: {stats['avg_accuracy']:.2%} ({stats['count']} predictions)")
    
    print(f"\n🚨 FAILURE MODES:")
    print("-" * 15)
    failure_summary = results.get('failure_modes', {}).get('failure_summary', {})
    for failure_type, info in failure_summary.items():
        print(f"  {failure_type}: {info['count']} occurrences ({info['percentage']:.1f}%)")
    
    print(f"\n📈 SCORE CALIBRATION:")
    print("-" * 20)
    calibration = results.get('score_calibration', {}).get('score_vs_outcome', {})
    if calibration:
        print(f"  Correlation: {calibration.get('correlation', 0):.3f}")
        print(f"  Score bias: {calibration.get('score_bias', 0):+.1f}")
        print(f"  Data points: {calibration.get('data_points', 0)}")
    
    print(f"\n💡 TOP RECOMMENDATIONS:")
    print("-" * 22)
    recommendations = results.get('recommendations', {})
    for fix in recommendations.get('immediate_fixes', [])[:3]:
        print(f"  🔧 {fix}")
    for improvement in recommendations.get('model_improvements', [])[:3]:
        print(f"  ⚡ {improvement}")
    
    return results

if __name__ == "__main__":
    main()
