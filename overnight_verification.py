#!/usr/bin/env python3
"""
Overnight Prediction Verification System
Validates overnight temperature evolution predictions against actual data
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd
import sqlite3
from config import DATABASE_PATH
from overnight_cooling_analyzer import OvernightCoolingAnalyzer
from weather_collector import WeatherDataCollector
from database import WindDatabase

# Set up logging
logger = logging.getLogger(__name__)

class OvernightVerificationSystem:
    """System for verifying overnight temperature evolution predictions"""
    
    def __init__(self):
        """Initialize the verification system"""
        self.db_path = DATABASE_PATH
        self.cooling_analyzer = OvernightCoolingAnalyzer()
        self.weather_collector = WeatherDataCollector()
        self.db = WindDatabase()
        
        logger.info("Overnight verification system initialized")
    
    def verify_prediction(self, prediction_date: str, prediction_id: int = None) -> Dict:
        """
        Verify an overnight prediction against actual temperature evolution
        
        Args:
            prediction_date (str): Date to verify in YYYY-MM-DD format
            prediction_id (int): Optional specific prediction ID to verify
            
        Returns:
            Dict: Verification results
        """
        logger.info(f"Verifying overnight prediction for {prediction_date}")
        
        try:
            # Step 1: Get the prediction to verify
            prediction = self._get_prediction_to_verify(prediction_date, prediction_id)
            if not prediction:
                return {
                    'verified': False,
                    'error': 'No prediction found for verification'
                }
            
            # Step 2: Ensure we have actual temperature data
            actual_data = self._ensure_actual_data(prediction_date)
            if not actual_data:
                return {
                    'verified': False,
                    'error': 'No actual temperature data available for verification'
                }
            
            # Step 3: Calculate actual overnight evolution
            actual_evolution = self.cooling_analyzer.calculate_cooling_evolution(prediction_date)
            if not actual_evolution:
                return {
                    'verified': False,
                    'error': 'Could not calculate actual overnight evolution'
                }
            
            # Step 4: Compare prediction vs actual
            verification_results = self._compare_prediction_vs_actual(prediction, actual_evolution)
            
            # Step 5: Store verification results
            verification_id = self._store_verification_results(
                prediction['id'], verification_results
            )
            
            verification_results.update({
                'verified': True,
                'verification_id': verification_id,
                'prediction_date': prediction_date,
                'prediction_id': prediction['id']
            })
            
            logger.info(f"Completed verification for prediction {prediction['id']}")
            return verification_results
            
        except Exception as e:
            logger.error(f"Failed to verify prediction for {prediction_date}: {e}")
            return {
                'verified': False,
                'error': f'Verification failed: {str(e)}'
            }
    
    def _get_prediction_to_verify(self, prediction_date: str, prediction_id: int = None) -> Optional[Dict]:
        """Get the prediction that needs verification"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if prediction_id:
            # Verify specific prediction
            cursor.execute('''
                SELECT * FROM katabatic_predictions 
                WHERE id = ? AND target_date = ?
            ''', (prediction_id, prediction_date))
        else:
            # Find latest prediction for this date
            cursor.execute('''
                SELECT * FROM katabatic_predictions 
                WHERE target_date = ? AND is_latest_version = 1
                ORDER BY prediction_timestamp DESC
                LIMIT 1
            ''', (prediction_date,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            # Convert to dictionary
            columns = [desc[0] for desc in cursor.description]
            return dict(zip(columns, result))
        
        return None
    
    def _ensure_actual_data(self, prediction_date: str) -> bool:
        """Ensure we have actual temperature data for the prediction date"""
        
        try:
            # Check if we already have the data
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check for overnight hours data (23, 0-6)
            cursor.execute('''
                SELECT COUNT(*) FROM weather_data 
                WHERE DATE(datetime) IN (?, ?) 
                AND location_key IN ('morrison', 'evergreen')
                AND (
                    (DATE(datetime) = ? AND strftime('%H', datetime) = '23') OR
                    (DATE(datetime) = ? AND strftime('%H', datetime) IN ('00', '01', '02', '03', '04', '05', '06'))
                )
            ''', (prediction_date, 
                  (datetime.strptime(prediction_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d'),
                  prediction_date,
                  (datetime.strptime(prediction_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')))
            
            count = cursor.fetchone()[0]
            conn.close()
            
            # We expect 8 hours × 2 locations = 16 records minimum
            if count >= 12:  # Allow some missing data
                logger.info(f"Sufficient actual data found for {prediction_date} ({count} records)")
                return True
            
            # Try to collect missing data
            logger.info(f"Insufficient data ({count} records), attempting to collect historical data")
            
            # Collect historical data for the prediction date and next day
            next_day = (datetime.strptime(prediction_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
            historical_records = self.weather_collector.collect_historical_weather(
                prediction_date, next_day
            )
            
            if historical_records:
                stored_count = self.weather_collector.store_weather_data(historical_records)
                logger.info(f"Collected and stored {stored_count} historical weather records")
                return stored_count > 0
            
            return False
            
        except Exception as e:
            logger.error(f"Error ensuring actual data: {e}")
            return False
    
    def _compare_prediction_vs_actual(self, prediction: Dict, actual_evolution: List[Dict]) -> Dict:
        """Compare predicted vs actual overnight evolution"""
        
        results = {
            'prediction_accuracy': {},
            'timing_accuracy': {},
            'temperature_accuracy': {},
            'overall_score': 0.0
        }
        
        # Extract prediction values
        predicted_peak_time = prediction.get('predicted_peak_time')
        predicted_max_differential = prediction.get('predicted_max_differential')
        overnight_confidence = prediction.get('overnight_confidence', 0.5)
        
        # Find actual peak
        actual_peak = None
        actual_max_differential = 0
        
        for data in actual_evolution:
            if data.get('is_peak_differential', False):
                actual_peak = data
                actual_max_differential = data['temp_differential']
                break
        
        if not actual_peak:
            # Find minimum differential as backup
            min_diff_data = min(actual_evolution, key=lambda x: x['temp_differential'])
            actual_peak = min_diff_data
            actual_max_differential = min_diff_data['temp_differential']
        
        # 1. Timing Accuracy
        timing_score = 0.0
        if predicted_peak_time and actual_peak:
            predicted_hour = self._parse_predicted_hour(predicted_peak_time)
            actual_hour = actual_peak['hour']
            
            if predicted_hour is not None:
                hour_diff = abs(predicted_hour - actual_hour)
                # Perfect timing = 1.0, 1 hour off = 0.8, 2 hours = 0.6, etc.
                timing_score = max(0.0, 1.0 - (hour_diff * 0.2))
        
        results['timing_accuracy'] = {
            'predicted_hour': self._parse_predicted_hour(predicted_peak_time) if predicted_peak_time else None,
            'actual_hour': actual_peak['hour'] if actual_peak else None,
            'hour_difference': abs(self._parse_predicted_hour(predicted_peak_time or "0") - (actual_peak['hour'] if actual_peak else 0)),
            'timing_score': timing_score
        }
        
        # 2. Temperature Differential Accuracy
        temp_score = 0.0
        if predicted_max_differential is not None and actual_max_differential is not None:
            temp_diff = abs(predicted_max_differential - actual_max_differential)
            # Perfect match = 1.0, 0.5°C off = 0.9, 1°C = 0.8, etc.
            temp_score = max(0.0, 1.0 - (temp_diff * 0.2))
        
        results['temperature_accuracy'] = {
            'predicted_differential': predicted_max_differential,
            'actual_differential': actual_max_differential,
            'temperature_difference': abs((predicted_max_differential or 0) - (actual_max_differential or 0)),
            'temperature_score': temp_score
        }
        
        # 3. Overall Prediction Quality
        katabatic_score = prediction.get('katabatic_score', 0)
        actual_inversion_strength = abs(actual_max_differential) if actual_max_differential else 0
        
        # Did we predict strong conditions when they occurred?
        if katabatic_score >= 7 and actual_inversion_strength >= 2.0:
            prediction_quality = 1.0  # Correctly predicted strong conditions
        elif katabatic_score >= 5 and actual_inversion_strength >= 1.0:
            prediction_quality = 0.8  # Correctly predicted moderate conditions
        elif katabatic_score <= 3 and actual_inversion_strength <= 0.5:
            prediction_quality = 0.9  # Correctly predicted weak conditions
        else:
            # Mismatch between prediction and reality
            prediction_quality = 0.3
        
        results['prediction_accuracy'] = {
            'predicted_score': katabatic_score,
            'actual_inversion_strength': actual_inversion_strength,
            'prediction_quality': prediction_quality,
            'confidence_used': overnight_confidence
        }
        
        # 4. Calculate overall accuracy score
        results['overall_score'] = (timing_score * 0.3 + temp_score * 0.4 + prediction_quality * 0.3)
        
        return results
    
    def _parse_predicted_hour(self, predicted_peak_time: str) -> Optional[int]:
        """Parse predicted peak time string to hour integer"""
        
        if not predicted_peak_time:
            return None
        
        try:
            # Handle formats like "3:00 AM", "12:00 AM", etc.
            if ':' in predicted_peak_time:
                hour_str = predicted_peak_time.split(':')[0]
                hour = int(hour_str)
                
                if 'AM' in predicted_peak_time.upper():
                    if hour == 12:
                        return 0  # 12:00 AM = 0 hours
                    return hour
                elif 'PM' in predicted_peak_time.upper():
                    if hour == 12:
                        return 12  # 12:00 PM = 12 hours
                    return hour + 12
                else:
                    return hour  # 24-hour format
            
            # Try direct integer parsing
            return int(predicted_peak_time)
            
        except (ValueError, AttributeError):
            logger.warning(f"Could not parse predicted peak time: {predicted_peak_time}")
            return None
    
    def _store_verification_results(self, prediction_id: int, results: Dict) -> Optional[int]:
        """Store verification results in database"""
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO prediction_verifications 
                (prediction_id, verification_timestamp, actual_peak_detected,
                 actual_peak_start, actual_peak_end, actual_max_wind_speed,
                 actual_avg_direction, actual_direction_within_range,
                 accuracy_score, verification_notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                prediction_id,
                datetime.now().isoformat(),
                1 if results['timing_accuracy'].get('actual_hour') is not None else 0,
                None,  # Could be calculated from evolution data
                None,  # Could be calculated from evolution data
                None,  # Would need wind data
                None,  # Would need wind data
                None,  # Would need wind data
                results['overall_score'],
                f"Timing: {results['timing_accuracy']['timing_score']:.2f}, "
                f"Temp: {results['temperature_accuracy']['temperature_score']:.2f}, "
                f"Quality: {results['prediction_accuracy']['prediction_quality']:.2f}",
                datetime.now().isoformat()
            ))
            
            verification_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            logger.info(f"Stored verification results with ID {verification_id}")
            return verification_id
            
        except Exception as e:
            logger.error(f"Failed to store verification results: {e}")
            return None
    
    def get_verification_summary(self, days_back: int = 30) -> Dict:
        """Get summary of verification results for the last N days"""
        
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get verification statistics
            query = '''
                SELECT 
                    COUNT(*) as total_verifications,
                    AVG(accuracy_score) as avg_accuracy,
                    MIN(accuracy_score) as min_accuracy,
                    MAX(accuracy_score) as max_accuracy,
                    COUNT(CASE WHEN accuracy_score >= 0.8 THEN 1 END) as high_accuracy_count,
                    COUNT(CASE WHEN accuracy_score >= 0.6 THEN 1 END) as medium_accuracy_count
                FROM prediction_verifications 
                WHERE verification_timestamp >= date('now', '-{} days')
            '''.format(days_back)
            
            df = pd.read_sql_query(query, conn)
            conn.close()
            
            if df.empty or df.iloc[0]['total_verifications'] == 0:
                return {
                    'summary_available': False,
                    'total_verifications': 0
                }
            
            stats = df.iloc[0]
            
            return {
                'summary_available': True,
                'total_verifications': int(stats['total_verifications']),
                'average_accuracy': float(stats['avg_accuracy']),
                'min_accuracy': float(stats['min_accuracy']),
                'max_accuracy': float(stats['max_accuracy']),
                'high_accuracy_percentage': (stats['high_accuracy_count'] / stats['total_verifications']) * 100,
                'medium_accuracy_percentage': (stats['medium_accuracy_count'] / stats['total_verifications']) * 100,
                'days_analyzed': days_back
            }
            
        except Exception as e:
            logger.error(f"Error getting verification summary: {e}")
            return {
                'summary_available': False,
                'error': str(e)
            }
    
    def run_batch_verification(self, start_date: str, end_date: str) -> List[Dict]:
        """Run verification for a range of dates"""
        
        results = []
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        while current_date <= end_dt:
            date_str = current_date.strftime('%Y-%m-%d')
            
            try:
                result = self.verify_prediction(date_str)
                result['date'] = date_str
                results.append(result)
                
                logger.info(f"Verified {date_str}: {'Success' if result['verified'] else 'Failed'}")
                
            except Exception as e:
                logger.error(f"Failed to verify {date_str}: {e}")
                results.append({
                    'date': date_str,
                    'verified': False,
                    'error': str(e)
                })
            
            current_date += timedelta(days=1)
        
        return results


def test_verification_system():
    """Test the overnight verification system"""
    
    try:
        verifier = OvernightVerificationSystem()
        
        # Test verification for a recent date
        test_date = (datetime.now() - timedelta(days=2)).strftime('%Y-%m-%d')
        
        print(f"Testing overnight prediction verification for {test_date}")
        
        result = verifier.verify_prediction(test_date)
        
        print(f"\nVerification Results:")
        print(f"  Verified: {result.get('verified', False)}")
        
        if result.get('verified'):
            print(f"  Overall Score: {result.get('overall_score', 0):.2f}")
            print(f"  Timing Accuracy: {result.get('timing_accuracy', {}).get('timing_score', 0):.2f}")
            print(f"  Temperature Accuracy: {result.get('temperature_accuracy', {}).get('temperature_score', 0):.2f}")
            print(f"  Prediction Quality: {result.get('prediction_accuracy', {}).get('prediction_quality', 0):.2f}")
        else:
            print(f"  Error: {result.get('error', 'Unknown error')}")
        
        # Test verification summary
        print(f"\nTesting verification summary...")
        summary = verifier.get_verification_summary(30)
        
        if summary.get('summary_available'):
            print(f"  Total Verifications: {summary['total_verifications']}")
            print(f"  Average Accuracy: {summary['average_accuracy']:.2f}")
            print(f"  High Accuracy Rate: {summary['high_accuracy_percentage']:.1f}%")
        else:
            print(f"  No verification summary available")
            
    except Exception as e:
        print(f"Error testing verification system: {e}")
        logger.error(f"Verification system test failed: {e}")


if __name__ == "__main__":
    test_verification_system()
