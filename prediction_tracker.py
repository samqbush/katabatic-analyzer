"""
Prediction tracking system for katabatic wind forecasts
Handles storing predictions, verifying them against actual data, and calculating accuracy metrics
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np

from database import WindDatabase
from timezone_utils import get_morrison_now, get_date_string, parse_iso8601_to_morrison

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PredictionTracker:
    """Handles prediction storage, verification, and accuracy analysis"""
    
    def __init__(self, database: WindDatabase = None):
        """
        Initialize the prediction tracker
        
        Args:
            database (WindDatabase): Database instance for data access
        """
        self.db = database or WindDatabase()
        logger.info("Prediction tracker initialized")
    
    def store_prediction(self, prediction: Dict) -> int:
        """
        Store a katabatic wind prediction in the database (with duplicate prevention)
        
        Args:
            prediction (Dict): Prediction data from weather analysis
            
        Returns:
            int: ID of stored prediction, or existing prediction ID if duplicate
        """
        target_date = prediction.get('date_predicted_for')
        
        # Check for existing prediction for this target date from today
        existing_id = self._check_existing_prediction(target_date)
        if existing_id:
            logger.info(f"Duplicate prediction prevented - using existing prediction ID {existing_id} for {target_date}")
            return existing_id
        # Prepare prediction data for storage
        prediction_data = self._prepare_prediction_data(prediction)
        
        return self.db.insert_katabatic_prediction(prediction_data)
    
    def update_prediction(self, prediction: Dict, update_reason: str = "Manual update") -> int:
        """
        Create an updated version of a prediction for the same target date
        
        Args:
            prediction (Dict): New prediction data
            update_reason (str): Reason for the update
            
        Returns:
            int: ID of the new prediction version
        """
        target_date = prediction.get('date_predicted_for')
        
        # Get the current latest prediction for this target date
        current_prediction = self.db.get_latest_prediction_for_date(target_date)
        
        if current_prediction is not None:
            # Mark current prediction as no longer latest
            self.db.mark_prediction_as_outdated(current_prediction['id'])
            
            # Create new version
            new_version = current_prediction['version'] + 1
            previous_id = current_prediction['id']
            
            logger.info(f"Updating prediction for {target_date}: v{current_prediction['version']} -> v{new_version}")
        else:
            # This is the first prediction for this date
            new_version = 1
            previous_id = None
            logger.info(f"Creating first prediction for {target_date}")
        
        # Prepare prediction data with versioning info
        prediction_data = self._prepare_prediction_data(prediction)
        prediction_data.update({
            'version': new_version,
            'update_reason': update_reason,
            'previous_prediction_id': previous_id,
            'is_latest_version': 1
        })
        
        return self.db.insert_katabatic_prediction(prediction_data)
    
    def _prepare_prediction_data(self, prediction: Dict) -> Dict:
        """
        Prepare prediction data for storage (extracted from store_prediction for reuse)
        
        Args:
            prediction (Dict): Raw prediction data
            
        Returns:
            Dict: Prepared prediction data
        """
        # Extract timing information from prediction
        expected_peak_start = None
        expected_peak_end = None
        expected_dir_min = None
        expected_dir_max = None
        
        # Parse peak timing (e.g., "11 PM - 3 AM")
        peak_timing = prediction.get('peak_timing', '')
        if ' - ' in peak_timing:
            try:
                start_str, end_str = peak_timing.split(' - ')
                expected_peak_start = self._parse_time_to_24h(start_str.strip())
                expected_peak_end = self._parse_time_to_24h(end_str.strip())
            except Exception as e:
                logger.warning(f"Could not parse peak timing '{peak_timing}': {e}")
        
        # Parse expected direction range
        expected_direction = prediction.get('expected_direction', '')
        if '°' in expected_direction and '-' in expected_direction:
            try:
                direction_str = expected_direction.replace('°', '').replace('(', '').replace(')', '')
                if '-' in direction_str:
                    parts = direction_str.split('-')
                    if len(parts) == 2:
                        expected_dir_min = int(parts[0].strip())
                        expected_dir_max = int(parts[1].split()[0].strip())
            except Exception as e:
                logger.warning(f"Could not parse direction range '{direction_str}': {e}")
        
        return {
            'prediction_timestamp': prediction.get('prediction_time', datetime.now().isoformat()),
            'target_date': prediction.get('date_predicted_for', get_date_string(get_morrison_now() + timedelta(days=1))),
            'confidence_level': prediction.get('confidence', 'UNKNOWN'),
            'katabatic_score': prediction.get('katabatic_score', 0),
            'prediction_text': prediction.get('prediction', 'Unknown prediction'),
            'expected_peak_start': expected_peak_start,
            'expected_peak_end': expected_peak_end,
            'expected_direction_min': expected_dir_min,
            'expected_direction_max': expected_dir_max,
            'expected_strength': prediction.get('expected_strength'),
            'weather_conditions': json.dumps({
                'current_wind_direction': prediction.get('current_wind_direction'),
                'is_katabatic_direction': prediction.get('is_katabatic_direction'),
                'percentage': prediction.get('percentage'),
                'factors': prediction.get('factors', [])
            })
        }
    
    def get_prediction_versions(self, target_date: str) -> pd.DataFrame:
        """
        Get all versions of predictions for a target date
        
        Args:
            target_date (str): Target date in YYYY-MM-DD format
            
        Returns:
            pd.DataFrame: All prediction versions
        """
        return self.db.get_prediction_versions(target_date)
    
    def _check_existing_prediction(self, target_date: str) -> Optional[int]:
        """
        Check if a prediction already exists for the target date from today
        
        Args:
            target_date (str): Target date in YYYY-MM-DD format
            
        Returns:
            Optional[int]: Existing prediction ID if found, None otherwise
        """
        if not target_date:
            return None
            
        today = datetime.now().strftime('%Y-%m-%d')
        
        with self.db._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id FROM katabatic_predictions 
                WHERE target_date = ? AND DATE(prediction_timestamp) = ?
                ORDER BY prediction_timestamp DESC
                LIMIT 1
            ''', (target_date, today))
            
            result = cursor.fetchone()
            return result[0] if result else None
    
    def _parse_time_to_24h(self, time_str: str) -> str:
        """
        Parse time string to 24-hour format
        
        Args:
            time_str (str): Time string like "11 PM" or "3 AM"
            
        Returns:
            str: Time in HH:MM:SS format
        """
        time_str = time_str.strip().upper()
        
        if 'PM' in time_str:
            hour = int(time_str.replace('PM', '').strip())
            if hour != 12:
                hour += 12
        elif 'AM' in time_str:
            hour = int(time_str.replace('AM', '').strip())
            if hour == 12:
                hour = 0
        else:
            # Assume it's already in 24-hour format
            hour = int(time_str.split(':')[0])
        
        return f"{hour:02d}:00:00"
    
    def verify_predictions(self, days_back: int = 1) -> List[Dict]:
        """
        Verify predictions that are ready for verification
        
        Args:
            days_back (int): How many days back to check for predictions
            
        Returns:
            List[Dict]: Verification results
        """
        # Get predictions that need verification
        predictions_df = self.db.get_predictions_needing_verification(days_old=days_back)
        
        if predictions_df.empty:
            logger.info("No predictions need verification")
            return []
        
        verification_results = []
        
        for _, prediction in predictions_df.iterrows():
            try:
                verification = self._verify_single_prediction(prediction)
                if verification:
                    verification_id = self.db.insert_prediction_verification(verification)
                    verification_results.append({
                        'prediction_id': prediction['id'],
                        'verification_id': verification_id,
                        'accuracy_score': verification['accuracy_score'],
                        'peak_detected': verification['actual_peak_detected']
                    })
                    logger.info(f"Verified prediction {prediction['id']} with accuracy {verification['accuracy_score']:.3f}")
            except Exception as e:
                logger.error(f"Failed to verify prediction {prediction['id']}: {e}")
        
        return verification_results
    
    def _verify_single_prediction(self, prediction: pd.Series) -> Optional[Dict]:
        """
        Verify a single prediction against actual wind data
        
        Args:
            prediction (pd.Series): Prediction data from database
            
        Returns:
            Optional[Dict]: Verification data or None if verification failed
        """
        target_date = prediction['target_date']
        
        # Get actual wind data for the target date
        actual_data = self.db.get_wind_data(target_date, target_date)
        
        if actual_data.empty:
            logger.warning(f"No actual wind data available for {target_date}")
            return None
        
        # Convert datetime for analysis
        actual_data['datetime_local'] = pd.to_datetime(actual_data['datetime_local'])
        actual_data['hour'] = actual_data['datetime_local'].dt.hour
        actual_data['time'] = actual_data['datetime_local'].dt.strftime('%H:%M:%S')
        
        # Define analysis period (focus on nighttime/early morning for katabatic)
        if prediction['expected_peak_start'] and prediction['expected_peak_end']:
            peak_start_hour = int(prediction['expected_peak_start'].split(':')[0])
            peak_end_hour = int(prediction['expected_peak_end'].split(':')[0])
            
            # Handle overnight periods (e.g., 23:00 - 03:00)
            if peak_start_hour > peak_end_hour:
                analysis_data = actual_data[
                    (actual_data['hour'] >= peak_start_hour) | 
                    (actual_data['hour'] <= peak_end_hour)
                ]
            else:
                analysis_data = actual_data[
                    (actual_data['hour'] >= peak_start_hour) & 
                    (actual_data['hour'] <= peak_end_hour)
                ]
        else:
            # Default to nighttime/early morning analysis (10 PM - 6 AM)
            analysis_data = actual_data[
                (actual_data['hour'] >= 22) | (actual_data['hour'] <= 6)
            ]
        
        if analysis_data.empty:
            logger.warning(f"No wind data in expected time period for {target_date}")
            analysis_data = actual_data  # Use all available data as fallback
        
        # Analyze actual conditions
        verification = self._calculate_verification_metrics(prediction, analysis_data, actual_data)
        verification['prediction_id'] = prediction['id']
        verification['verification_timestamp'] = datetime.now().isoformat()
        
        return verification
    
    def _calculate_verification_metrics(self, prediction: pd.Series, analysis_data: pd.DataFrame, 
                                      full_data: pd.DataFrame) -> Dict:
        """
        Calculate verification metrics comparing prediction to actual data
        
        Args:
            prediction (pd.Series): Prediction data
            analysis_data (pd.DataFrame): Wind data for the predicted time period
            full_data (pd.DataFrame): All wind data for the day
            
        Returns:
            Dict: Verification metrics
        """
        # Find peak wind conditions
        max_wind_speed = analysis_data['wind_speed'].max()
        max_wind_idx = analysis_data['wind_speed'].idxmax()
        
        if pd.isna(max_wind_speed) or max_wind_speed < 5:  # Very low wind threshold
            # No significant wind detected
            return {
                'actual_peak_detected': False,
                'actual_peak_start': None,
                'actual_peak_end': None,
                'actual_max_wind_speed': max_wind_speed,
                'actual_avg_direction': None,
                'actual_direction_within_range': False,
                'accuracy_score': self._calculate_accuracy_score(prediction, False, None),
                'verification_notes': f'No significant wind detected (max: {max_wind_speed:.1f} mph)'
            }
        
        # Find peak period (sustained wind above threshold)
        wind_threshold = max(10, max_wind_speed * 0.7)  # Adaptive threshold
        peak_periods = analysis_data[analysis_data['wind_speed'] >= wind_threshold]
        
        if peak_periods.empty:
            peak_start = peak_end = analysis_data.loc[max_wind_idx, 'time']
            avg_direction = analysis_data.loc[max_wind_idx, 'wind_direction']
        else:
            peak_start = peak_periods['time'].min()
            peak_end = peak_periods['time'].max()
            avg_direction = peak_periods['wind_direction'].mean()
        
        # Check if direction is within predicted range
        direction_within_range = False
        if (prediction['expected_direction_min'] is not None and 
            prediction['expected_direction_max'] is not None and 
            not pd.isna(avg_direction)):
            
            min_dir = prediction['expected_direction_min']
            max_dir = prediction['expected_direction_max']
            
            # Handle wrap-around (e.g., 315-45 degrees)
            if min_dir > max_dir:
                direction_within_range = (avg_direction >= min_dir) or (avg_direction <= max_dir)
            else:
                direction_within_range = (min_dir <= avg_direction <= max_dir)
        
        # Calculate overall accuracy score
        accuracy_score = self._calculate_accuracy_score(
            prediction, True, avg_direction, max_wind_speed, direction_within_range
        )
        
        verification_notes = self._generate_verification_notes(
            prediction, max_wind_speed, avg_direction, direction_within_range, peak_start, peak_end
        )
        
        return {
            'actual_peak_detected': True,
            'actual_peak_start': peak_start,
            'actual_peak_end': peak_end,
            'actual_max_wind_speed': max_wind_speed,
            'actual_avg_direction': avg_direction,
            'actual_direction_within_range': direction_within_range,
            'accuracy_score': accuracy_score,
            'verification_notes': verification_notes
        }
    
    def _calculate_accuracy_score(self, prediction: pd.Series, peak_detected: bool, 
                                avg_direction: Optional[float] = None, 
                                max_wind_speed: Optional[float] = None,
                                direction_within_range: bool = False) -> float:
        """
        Calculate accuracy score (0.0 - 1.0) for a prediction
        
        Args:
            prediction (pd.Series): Prediction data
            peak_detected (bool): Whether a wind peak was detected
            avg_direction (Optional[float]): Average wind direction during peak
            max_wind_speed (Optional[float]): Maximum wind speed detected
            direction_within_range (bool): Whether direction was within predicted range
            
        Returns:
            float: Accuracy score between 0.0 and 1.0
        """
        confidence_level = prediction['confidence_level']
        katabatic_score = prediction['katabatic_score']
        
        # Base score depends on whether prediction matched outcome
        if confidence_level in ['HIGH', 'MODERATE'] and peak_detected:
            base_score = 0.7  # Correct positive prediction
        elif confidence_level in ['LOW', 'VERY LOW'] and not peak_detected:
            base_score = 0.6  # Correct negative prediction
        elif confidence_level in ['HIGH', 'MODERATE'] and not peak_detected:
            base_score = 0.2  # False positive (high confidence, no wind)
        elif confidence_level in ['LOW', 'VERY LOW'] and peak_detected:
            base_score = 0.4  # False negative (low confidence, but wind occurred)
        else:
            base_score = 0.3  # Uncertain cases
        
        # Bonus for direction accuracy
        direction_bonus = 0.2 if direction_within_range else 0.0
        
        # Bonus for wind strength correlation with katabatic score
        strength_bonus = 0.0
        if max_wind_speed is not None and peak_detected:
            # Higher katabatic scores should correlate with stronger winds
            expected_strength = katabatic_score / 10.0  # Normalize to 0-1
            actual_strength = min(max_wind_speed / 30.0, 1.0)  # Normalize to 0-1 (30mph = very strong)
            strength_correlation = 1.0 - abs(expected_strength - actual_strength)
            strength_bonus = strength_correlation * 0.1
        
        final_score = min(1.0, base_score + direction_bonus + strength_bonus)
        return round(final_score, 3)
    
    def _generate_verification_notes(self, prediction: pd.Series, max_wind_speed: float,
                                   avg_direction: Optional[float], direction_within_range: bool,
                                   peak_start: str, peak_end: str) -> str:
        """
        Generate human-readable verification notes
        
        Args:
            prediction (pd.Series): Prediction data
            max_wind_speed (float): Maximum wind speed detected
            avg_direction (Optional[float]): Average wind direction
            direction_within_range (bool): Whether direction was within range
            peak_start (str): Start time of peak
            peak_end (str): End time of peak
            
        Returns:
            str: Verification notes
        """
        notes = []
        
        confidence = prediction['confidence_level']
        score = prediction['katabatic_score']
        
        notes.append(f"Predicted: {confidence} confidence (score {score}/10)")
        notes.append(f"Actual: Max wind {max_wind_speed:.1f} mph from {peak_start} to {peak_end}")
        
        if avg_direction is not None:
            direction_desc = "within range" if direction_within_range else "outside range"
            notes.append(f"Wind direction: {avg_direction:.0f}° ({direction_desc})")
        
        # Assessment
        if confidence in ['HIGH', 'MODERATE'] and max_wind_speed >= 15:
            notes.append("✅ Strong wind correctly predicted")
        elif confidence in ['LOW', 'VERY LOW'] and max_wind_speed < 10:
            notes.append("✅ Low wind correctly predicted")
        elif confidence in ['HIGH', 'MODERATE'] and max_wind_speed < 10:
            notes.append("❌ Overpredicted - expected strong wind but got weak")
        elif confidence in ['LOW', 'VERY LOW'] and max_wind_speed >= 15:
            notes.append("❌ Underpredicted - expected weak wind but got strong")
        else:
            notes.append("🟡 Moderate prediction accuracy")
        
        return "; ".join(notes)
    
    def get_accuracy_summary(self, days: int = 30) -> Dict:
        """
        Get prediction accuracy summary for recent period
        
        Args:
            days (int): Number of days to analyze
            
        Returns:
            Dict: Accuracy summary statistics
        """
        return self.db.get_prediction_accuracy_stats(days)
    
    def get_recent_predictions(self, limit: int = 10) -> pd.DataFrame:
        """
        Get recent predictions with verification status
        
        Args:
            limit (int): Maximum number of predictions to return
            
        Returns:
            pd.DataFrame: Recent predictions with verification data
        """
        return self.db.get_recent_predictions_with_verification(limit)
    
    def auto_verify_ready_predictions(self) -> Dict:
        """
        Automatically verify all predictions that are ready for verification
        
        Returns:
            Dict: Summary of verification results
        """
        logger.info("Starting automatic prediction verification")
        
        # Verify predictions that target today or earlier (days_old=0 includes today)
        results = self.verify_predictions(days_back=0)
        
        summary = {
            'total_verified': len(results),
            'successful_verifications': len([r for r in results if r['accuracy_score'] > 0.5]),
            'average_accuracy': np.mean([r['accuracy_score'] for r in results]) if results else 0,
            'peak_detections': len([r for r in results if r['peak_detected']]),
            'verification_details': results
        }
        
        logger.info(f"Verified {summary['total_verified']} predictions with average accuracy {summary['average_accuracy']:.3f}")
        
        return summary
