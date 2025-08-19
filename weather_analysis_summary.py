#!/usr/bin/env python3
"""
Weather analysis summary for dashboard integration
Provides current weather analysis, scoring, and historical insights
"""

import sqlite3
from datetime import datetime, timedelta
import json
import pandas as pd
from config import DATABASE_PATH
from typing import Dict, List
import logging
import os

# Set up logging
logger = logging.getLogger(__name__)

class WeatherAnalysisSummary:
    def __init__(self):
        self.db_path = DATABASE_PATH
    
    def get_current_analysis_summary(self):
        """Get comprehensive weather analysis summary for dashboard"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get latest data availability
        cursor.execute("""
            SELECT 
                location_key,
                MAX(datetime) as latest_data,
                COUNT(*) as total_records
            FROM weather_data 
            GROUP BY location_key
        """)
        
        data_status = {}
        for row in cursor.fetchall():
            location_key, latest_data, total_records = row
            data_status[location_key] = {
                'latest_data': latest_data,
                'total_records': total_records
            }
        
        # Get recent conditions (last 24 hours)
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute("""
            SELECT 
                location_key,
                AVG(temp_c) as avg_temp,
                AVG(windspeed_kph) as avg_wind,
                AVG(winddir) as avg_wind_dir,
                AVG(pressure_mb) as avg_pressure,
                AVG(humidity) as avg_humidity,
                AVG(cloudcover) as avg_cloud
            FROM weather_data 
            WHERE datetime >= ?
            GROUP BY location_key
        """, (yesterday,))
        
        recent_conditions = {}
        for row in cursor.fetchall():
            location_key, avg_temp, avg_wind, avg_wind_dir, avg_pressure, avg_humidity, avg_cloud = row
            recent_conditions[location_key] = {
                'avg_temp_c': round(avg_temp, 1) if avg_temp else None,
                'avg_wind_kph': round(avg_wind, 1) if avg_wind else None,
                'avg_wind_dir': round(avg_wind_dir, 0) if avg_wind_dir else None,
                'avg_pressure_mb': round(avg_pressure, 1) if avg_pressure else None,
                'avg_humidity': round(avg_humidity, 1) if avg_humidity else None,
                'avg_cloud_cover': round(avg_cloud, 1) if avg_cloud else None
            }
        
        # Calculate current katabatic score
        current_score = self._calculate_current_katabatic_score(cursor)
        
        # Get analysis insights
        insights = self._get_analysis_insights(cursor)
        
        conn.close()
        
        return {
            'timestamp': datetime.now().isoformat(),
            'data_status': data_status,
            'recent_conditions': recent_conditions,
            'katabatic_analysis': current_score,
            'katabatic_prediction': self.get_katabatic_prediction(),
            'insights': insights,
            'recommendations': self._get_recommendations(current_score)
        }
    
    def _calculate_current_katabatic_score(self, cursor):
        """Calculate katabatic potential for recent conditions"""
        
        # Get most recent hour of data for both locations
        cursor.execute("""
            SELECT 
                location_key,
                temp_c,
                pressure_mb,
                windspeed_kph,
                winddir,
                cloudcover,
                strftime('%H', datetime) as hour
            FROM weather_data 
            WHERE datetime = (
                SELECT MAX(datetime) FROM weather_data 
                WHERE location_key = weather_data.location_key
            )
        """)
        
        data = cursor.fetchall()
        
        if len(data) < 2:
            return {
                'score': 0,
                'status': 'Insufficient data',
                'factors': []
            }
        
        # Organize by location
        locations = {}
        for row in data:
            location_key, temp, pressure, wind_speed, wind_dir, cloud, hour = row
            locations[location_key] = {
                'temp': temp,
                'pressure': pressure,
                'wind_speed': wind_speed,
                'wind_dir': wind_dir,
                'cloud': cloud,
                'hour': int(hour)
            }
        
        if 'morrison' not in locations or 'evergreen' not in locations:
            return {
                'score': 0,
                'status': 'Missing location data',
                'factors': []
            }
        
        m_data = locations['morrison']
        e_data = locations['evergreen']
        
        # Calculate katabatic score
        score = 0
        factors = []
        
        # Temperature inversion
        temp_diff = e_data['temp'] - m_data['temp']
        if temp_diff < -2.0:
            score += 3
            factors.append(f"Strong temperature inversion ({temp_diff:.1f}°C)")
        elif temp_diff < -0.5:
            score += 2
            factors.append(f"Moderate temperature inversion ({temp_diff:.1f}°C)")
        elif temp_diff < 0:
            score += 1
            factors.append(f"Weak temperature inversion ({temp_diff:.1f}°C)")
        
        # Pressure gradient
        press_diff = m_data['pressure'] - e_data['pressure']
        if press_diff > 1.0:
            score += 2
            factors.append(f"Strong pressure gradient ({press_diff:.1f} mb)")
        elif press_diff > 0.3:
            score += 1
            factors.append(f"Moderate pressure gradient ({press_diff:.1f} mb)")
        
        # Clear skies
        avg_cloud = (m_data['cloud'] + e_data['cloud']) / 2
        if avg_cloud < 15:
            score += 2
            factors.append(f"Clear skies ({avg_cloud:.0f}% clouds)")
        elif avg_cloud < 30:
            score += 1
            factors.append(f"Mostly clear ({avg_cloud:.0f}% clouds)")
        
        # Nighttime hours
        current_hour = m_data['hour']
        if 21 <= current_hour or current_hour <= 5:
            score += 2
            factors.append("Nighttime (peak katabatic hours)")
        elif 6 <= current_hour <= 8 or 18 <= current_hour <= 20:
            score += 1
            factors.append("Transition hours")
        
        # Wind activity
        if m_data['wind_speed'] > 8:
            score += 1
            factors.append(f"Active winds ({m_data['wind_speed']:.1f} km/h)")
        
        # Determine status
        if score >= 7:
            status = "Strong katabatic potential"
        elif score >= 5:
            status = "Moderate katabatic potential"
        elif score >= 3:
            status = "Weak katabatic potential"
        else:
            status = "Poor katabatic conditions"
        
        return {
            'score': score,
            'max_score': 10,
            'percentage': round((score / 10) * 100),
            'status': status,
            'factors': factors,
            'wind_direction': m_data['wind_dir'],
            'is_katabatic_direction': 225 <= m_data['wind_dir'] <= 315
        }
    
    def _get_analysis_insights(self, cursor):
        """Get dynamic insights from recent data and predictions"""
        
        insights = []
        
        # Check recent prediction accuracy
        try:
            from prediction_tracker import PredictionTracker
            tracker = PredictionTracker()
            recent_stats = tracker.get_accuracy_summary(days=7)
            
            if recent_stats['total_predictions'] > 0:
                accuracy = recent_stats['overall_accuracy']
                if accuracy > 0.7:
                    insights.append({
                        'type': 'success',
                        'title': 'Prediction Performance',
                        'message': f'Recent predictions are performing well ({accuracy:.1%} accuracy). The katabatic model is learning!',
                        'severity': 'info'
                    })
                elif accuracy > 0.4:
                    insights.append({
                        'type': 'warning',
                        'title': 'Prediction Calibration',
                        'message': f'Recent predictions need refinement ({accuracy:.1%} accuracy). Consider adjusting confidence thresholds.',
                        'severity': 'warning'
                    })
                else:
                    insights.append({
                        'type': 'alert',
                        'title': 'Model Adjustment Needed',
                        'message': f'Recent predictions are underperforming ({accuracy:.1%} accuracy). Model factors may need recalibration.',
                        'severity': 'error'
                    })
        except:
            pass  # Prediction tracking not available
        
        # Analyze recent katabatic activity using actual wind measurements
        try:
            from database import WindDatabase
            from datetime import datetime, timedelta
            
            db = WindDatabase()
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d')
            
            recent_wind_data = db.get_wind_data(start_date, end_date)
            
            if not recent_wind_data.empty and len(recent_wind_data) > 50:  # Need reasonable sample
                # Analyze katabatic conditions
                katabatic_conditions = recent_wind_data[
                    (recent_wind_data['wind_direction'] >= 225) & 
                    (recent_wind_data['wind_direction'] <= 315) &
                    (recent_wind_data['wind_speed'] >= 10)  # Minimum meaningful wind
                ]
                
                katabatic_percentage = (len(katabatic_conditions) / len(recent_wind_data)) * 100
                
                if katabatic_percentage > 20:
                    avg_speed = katabatic_conditions['wind_speed'].mean()
                    insights.append({
                        'type': 'discovery',
                        'title': 'Active Katabatic Period',
                        'message': f'Recent 3 days: {katabatic_percentage:.1f}% katabatic conditions with {avg_speed:.1f} mph average. Excellent validation period!',
                        'severity': 'info'
                    })
                elif katabatic_percentage > 10:
                    insights.append({
                        'type': 'observation',
                        'title': 'Moderate Katabatic Activity',
                        'message': f'Recent activity: {katabatic_percentage:.1f}% katabatic-favorable conditions. Good baseline for model tuning.',
                        'severity': 'info'
                    })
                elif katabatic_percentage < 5:
                    # Check for strong synoptic patterns
                    strong_winds = recent_wind_data[recent_wind_data['wind_speed'] >= 15]
                    if len(strong_winds) > len(recent_wind_data) * 0.1:  # 10% strong winds
                        avg_dir = strong_winds['wind_direction'].mean()
                        insights.append({
                            'type': 'observation',
                            'title': 'Synoptic Weather Dominance',
                            'message': f'{katabatic_percentage:.1f}% katabatic vs {len(strong_winds)/len(recent_wind_data)*100:.1f}% strong winds from {avg_dir:.0f}°. Regional patterns active.',
                            'severity': 'info'
                        })
                
                # Morning wind analysis (6-8 AM specific)
                if 'datetime_local' in recent_wind_data.columns:
                    recent_wind_data['hour'] = pd.to_datetime(recent_wind_data['datetime_local']).dt.hour
                    morning_data = recent_wind_data[recent_wind_data['hour'].between(6, 8)]
                    
                    if len(morning_data) > 10:  # Enough morning data
                        morning_katabatic = morning_data[
                            (morning_data['wind_direction'] >= 225) & 
                            (morning_data['wind_direction'] <= 315) &
                            (morning_data['wind_speed'] >= 10)
                        ]
                        
                        if len(morning_katabatic) > len(morning_data) * 0.3:  # 30% morning katabatic
                            insights.append({
                                'type': 'opportunity',
                                'title': 'Morning Katabatic Activity Detected',
                                'message': f'Recent mornings (6-8 AM): {len(morning_katabatic)/len(morning_data)*100:.1f}% katabatic conditions. Peak activity confirmed!',
                                'severity': 'info'
                            })
        except Exception as e:
            # Fallback to weather data if wind data unavailable
            cursor.execute("""
                SELECT COUNT(*) FROM weather_data 
                WHERE datetime >= datetime('now', '-7 days') 
                AND winddir BETWEEN 225 AND 315 
                AND windspeed_kph > 15
            """)
            recent_katabatic_hours = cursor.fetchone()[0]
            
            if recent_katabatic_hours > 0:
                insights.append({
                    'type': 'observation',
                    'title': 'Weather Data Analysis',
                    'message': f'Found {recent_katabatic_hours} hours of potential katabatic conditions in weather data.',
                    'severity': 'info'
                })
        
        # Check data coverage and quality
        cursor.execute("SELECT COUNT(DISTINCT date(datetime)) FROM weather_data")
        days_of_data = cursor.fetchone()[0]
        
        if days_of_data < 14:
            insights.append({
                'type': 'recommendation',
                'title': 'Data Collection Priority',
                'message': f'Currently have {days_of_data} days of data. Need 14+ days for reliable pattern analysis.',
                'severity': 'warning'
            })
        elif days_of_data >= 30:
            insights.append({
                'type': 'success',
                'title': 'Sufficient Data Coverage',
                'message': f'Excellent! {days_of_data} days of data provides strong foundation for analysis.',
                'severity': 'info'
            })
        
        # Temperature inversion analysis
        cursor.execute("""
            SELECT 
                AVG(CASE WHEN location_key = 'morrison' THEN temp_c END) as m_temp,
                AVG(CASE WHEN location_key = 'evergreen' THEN temp_c END) as e_temp
            FROM weather_data 
            WHERE datetime >= datetime('now', '-3 days')
            AND datetime <= datetime('now')
        """)
        temps = cursor.fetchone()
        
        if temps and temps[0] and temps[1]:
            temp_diff = temps[1] - temps[0]  # Evergreen - Morrison
            if temp_diff < -2.0:
                insights.append({
                    'type': 'opportunity',
                    'title': 'Strong Temperature Inversions',
                    'message': f'Recent 3-day average shows {abs(temp_diff):.1f}°C inversion. Excellent for katabatic development!',
                    'severity': 'info'
                })
        
        return insights
    
    def _get_recommendations(self, katabatic_score):
        """Get dynamic, actionable recommendations based on current conditions and recent data"""
        
        recommendations = []
        
        score = katabatic_score['score']
        factors = katabatic_score.get('factors', [])
        
        # Current condition recommendations
        if score >= 7:
            recommendations.append({
                'title': 'High Katabatic Potential - Action Required',
                'message': 'Excellent conditions detected! Check wind direction hourly tonight 11PM-3AM and tomorrow 6-8AM for westerly flow (225-315°).',
                'priority': 'high'
            })
            
            # Specific factor-based advice
            if any('Strong temperature inversion' in factor for factor in factors):
                recommendations.append({
                    'title': 'Strong Inversion Detected',
                    'message': 'Temperature inversion is strong - expect sustained katabatic flow. Best conditions likely 11PM-3AM tonight.',
                    'priority': 'high'
                })
        elif score >= 5:
            recommendations.append({
                'title': 'Moderate Katabatic Potential',
                'message': 'Some katabatic indicators present. Monitor wind direction shifts after 10PM. Conditions may strengthen overnight.',
                'priority': 'medium'
            })
        else:
            recommendations.append({
                'title': 'Low Katabatic Conditions',
                'message': 'Current conditions favor regional weather patterns. Focus on synoptic forecasts for wind activities.',
                'priority': 'low'
            })
        
        # Data-driven recommendations
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check recent verification performance
            try:
                from prediction_tracker import PredictionTracker
                tracker = PredictionTracker()
                pending_verifications = tracker.db.get_predictions_needing_verification(days_old=2)
                
                if len(pending_verifications) > 0:
                    recommendations.append({
                        'title': 'Prediction Verification Available',
                        'message': f'{len(pending_verifications)} predictions ready for verification. Run verification to improve model accuracy.',
                        'priority': 'medium'
                    })
            except:
                pass
            
            # Check data freshness
            cursor.execute("SELECT MAX(datetime) FROM weather_data")
            last_data = cursor.fetchone()[0]
            if last_data:
                from datetime import datetime, timedelta
                last_dt = datetime.fromisoformat(last_data.replace('Z', '+00:00'))
                hours_old = (datetime.now() - last_dt.replace(tzinfo=None)).total_seconds() / 3600
                
                if hours_old > 6:
                    recommendations.append({
                        'title': 'Weather Data Update Needed',
                        'message': f'Weather data is {hours_old:.1f} hours old. Collect recent data for current analysis.',
                        'priority': 'medium'
                    })
            
            # Check prediction consistency
            cursor.execute("""
                SELECT COUNT(*) FROM katabatic_predictions 
                WHERE target_date >= date('now', '-7 days')
            """)
            recent_predictions = cursor.fetchone()[0]
            
            if recent_predictions == 0:
                recommendations.append({
                    'title': 'Start Prediction Tracking',
                    'message': 'No recent predictions found. Daily predictions help validate and improve the katabatic model.',
                    'priority': 'medium'
                })
            
            # Morning wind timing recommendation
            current_hour = datetime.now().hour
            if 5 <= current_hour <= 9 and score >= 5:
                recommendations.append({
                    'title': 'Morning Wind Check',
                    'message': 'Good katabatic conditions yesterday - check current wind direction for residual morning flow (6-8AM peak).',
                    'priority': 'high'
                })
            elif 20 <= current_hour <= 23 and score >= 6:
                recommendations.append({
                    'title': 'Tonight\'s Wind Watch',
                    'message': 'High katabatic potential - set alarm for 6AM tomorrow to check morning wind conditions.',
                    'priority': 'high'
                })
            
            conn.close()
            
        except Exception as e:
            # Fallback generic recommendation
            recommendations.append({
                'title': 'System Monitoring',
                'message': 'Continue collecting data and monitoring predictions to improve katabatic analysis accuracy.',
                'priority': 'medium'
            })
        
        return recommendations
    
    def get_katabatic_prediction(self):
        """Get katabatic prediction for tonight/tomorrow for verification tracking"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get current conditions
        current_score = self._calculate_current_katabatic_score(cursor)
        
        # Generate prediction
        score = current_score.get('score', 0)
        wind_dir = current_score.get('wind_direction', 0)
        is_katabatic_dir = current_score.get('is_katabatic_direction', False)
        
        # Determine prediction confidence and timing
        now = datetime.now()
        current_hour = now.hour
        
        prediction = {
            'prediction_time': now.isoformat(),
            'date_predicted_for': (now + timedelta(days=1)).strftime('%Y-%m-%d'),
            'katabatic_score': score,
            'max_score': 10,
            'percentage': round((score / 10) * 100),
            'current_wind_direction': wind_dir,
            'is_katabatic_direction': is_katabatic_dir,
            'status': current_score.get('status', 'Unknown'),
            'factors': current_score.get('factors', [])
        }
        
        # Prediction confidence and timing
        if score >= 7:
            prediction.update({
                'confidence': 'HIGH',
                'prediction': 'Strong katabatic winds expected',
                'peak_timing': '11 PM - 3 AM',
                'expected_direction': '225-315° (Westerly downslope)',
                'expected_strength': 'Strong sustained winds',
                'verification_note': 'Monitor for westerly winds tonight 11PM-3AM'
            })
        elif score >= 5:
            prediction.update({
                'confidence': 'MODERATE', 
                'prediction': 'Moderate katabatic potential',
                'peak_timing': '12 AM - 4 AM',
                'expected_direction': '200-330° (SW to NW)',
                'expected_strength': 'Moderate downslope flow',
                'verification_note': 'Check for some westerly component tonight'
            })
        elif score >= 3:
            prediction.update({
                'confidence': 'LOW',
                'prediction': 'Weak katabatic potential',
                'peak_timing': 'Variable',
                'expected_direction': 'Variable',
                'expected_strength': 'Minimal downslope effects',
                'verification_note': 'Synoptic patterns likely dominant'
            })
        else:
            prediction.update({
                'confidence': 'VERY LOW',
                'prediction': 'Poor katabatic conditions',
                'peak_timing': 'None expected',
                'expected_direction': 'Non-katabatic patterns',
                'expected_strength': 'Regional weather patterns only',
                'verification_note': 'No katabatic flow expected'
            })
        
        conn.close()
        return prediction
    
    def get_weather_data_age(self) -> Dict:
        """
        Get the age of weather data in hours for current wind data
        
        Returns:
            Dict: Weather data age information
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Check wind_data table which contains current Ecowitt data
        cursor.execute("""
            SELECT 
                'wind_data' as source,
                MAX(datetime_local) as latest_data,
                COUNT(*) as total_records
            FROM wind_data 
        """)
        
        data_age = {}
        now = datetime.now()
        
        row = cursor.fetchone()
        if row:
            source, latest_data, total_records = row
            if latest_data:
                try:
                    # Parse the datetime string (Ecowitt format: 2025-08-19T08:25:00-06:00)
                    latest_dt = datetime.fromisoformat(latest_data[:19])  # Remove timezone for comparison
                    # Calculate age in hours
                    age_hours = (now - latest_dt).total_seconds() / 3600
                    
                    data_age['current_weather'] = {
                        'latest_data': latest_data,
                        'age_hours': round(age_hours, 1),
                        'total_records': total_records,
                        'is_stale': age_hours > 2,  # Consider stale if >2 hours old
                        'is_very_stale': age_hours > 6  # Very stale if >6 hours old
                    }
                except Exception as e:
                    logger.warning(f"Could not parse datetime {latest_data}: {e}")
                    data_age['current_weather'] = {
                        'latest_data': latest_data,
                        'age_hours': float('inf'),
                        'total_records': total_records,
                        'is_stale': True,
                        'is_very_stale': True
                    }
            else:
                data_age['current_weather'] = {
                    'latest_data': None,
                    'age_hours': float('inf'),
                    'total_records': total_records,
                    'is_stale': True,
                    'is_very_stale': True
                }
        
        conn.close()
        return data_age
    
    def is_weather_data_stale(self, max_age_hours: float = 2.0) -> bool:
        """
        Check if weather data is considered stale
        
        Args:
            max_age_hours (float): Maximum age in hours before data is considered stale
            
        Returns:
            bool: True if weather data is stale
        """
        data_age = self.get_weather_data_age()
        
        # Check if current weather data is stale
        current_weather = data_age.get('current_weather', {})
        return current_weather.get('age_hours', float('inf')) > max_age_hours
    
    def should_update_prediction(self, current_prediction: Dict = None) -> Dict:
        """
        Determine if a prediction should be updated based on various factors
        
        Args:
            current_prediction (Dict): Current prediction data
            
        Returns:
            Dict: Update recommendation with reasoning
        """
        reasons = []
        should_update = False
        priority = 'low'
        
        # Check weather data age
        data_age = self.get_weather_data_age()
        current_age = data_age.get('current_weather', {}).get('age_hours', 0)
        
        if current_age > 6:
            reasons.append(f"Weather data is {current_age:.1f} hours old")
            should_update = True
            priority = 'high'
        elif current_age > 2:
            reasons.append(f"Weather data is {current_age:.1f} hours old (getting stale)")
            should_update = True
            priority = 'medium'
        elif current_age > 1:
            reasons.append(f"Weather data is {current_age:.1f} hours old")
            
        # Check if we have a current prediction
        if current_prediction:
            pred_time = current_prediction.get('prediction_time', '')
            try:
                pred_dt = datetime.fromisoformat(pred_time[:19])  # Remove timezone if present
                pred_age_hours = (datetime.now() - pred_dt).total_seconds() / 3600
                
                if pred_age_hours > 8:
                    reasons.append(f"Prediction is {pred_age_hours:.1f} hours old")
                    should_update = True
                    priority = 'high'
                elif pred_age_hours > 4:
                    reasons.append(f"Prediction is {pred_age_hours:.1f} hours old")
                    should_update = True
                    if priority == 'low':
                        priority = 'medium'
            except Exception as e:
                logger.warning(f"Could not parse prediction time {pred_time}: {e}")
                reasons.append("Cannot determine prediction age")
        
        # Check for significant weather changes (if we can compare)
        if current_prediction:
            try:
                current_score = self._calculate_current_katabatic_score(sqlite3.connect(self.db_path).cursor())
                old_score = current_prediction.get('katabatic_score', 0)
                score_diff = abs(current_score.get('score', 0) - old_score)
                
                if score_diff >= 3:
                    reasons.append(f"Katabatic score changed significantly ({old_score} -> {current_score.get('score', 0)})")
                    should_update = True
                    priority = 'high'
                elif score_diff >= 1:
                    reasons.append(f"Katabatic score changed moderately ({old_score} -> {current_score.get('score', 0)})")
                    if priority == 'low':
                        priority = 'medium'
            except Exception as e:
                logger.warning(f"Could not compare prediction scores: {e}")
        
        return {
            'should_update': should_update,
            'priority': priority,
            'reasons': reasons,
            'weather_data_age': data_age,
            'recommendation': self._format_update_recommendation(should_update, priority, reasons)
        }
    
    def _format_update_recommendation(self, should_update: bool, priority: str, reasons: List[str]) -> str:
        """Format update recommendation message"""
        if not should_update:
            return "Prediction is current - no update needed"
        
        priority_emoji = {'low': '🔍', 'medium': '⚠️', 'high': '🚨'}
        emoji = priority_emoji.get(priority, '📋')
        
        reason_text = "; ".join(reasons)
        return f"{emoji} Update recommended ({priority} priority): {reason_text}"
    
    def compare_predictions(self, old_prediction: Dict, new_prediction: Dict) -> Dict:
        """
        Compare two predictions to determine if an update is meaningful
        
        Args:
            old_prediction (Dict): Previous prediction
            new_prediction (Dict): New prediction
            
        Returns:
            Dict: Comparison results with significance analysis
        """
        changes = {}
        is_significant = False
        significance_level = 'none'
        
        # Compare scores
        old_score = old_prediction.get('katabatic_score', 0)
        new_score = new_prediction.get('katabatic_score', 0)
        score_change = new_score - old_score
        
        changes['score_change'] = score_change
        changes['old_score'] = old_score
        changes['new_score'] = new_score
        
        if abs(score_change) >= 3:
            is_significant = True
            significance_level = 'high'
            changes['score_significance'] = 'Major change'
        elif abs(score_change) >= 2:
            is_significant = True
            significance_level = 'medium'
            changes['score_significance'] = 'Significant change'
        elif abs(score_change) >= 1:
            significance_level = 'low'
            changes['score_significance'] = 'Minor change'
        else:
            changes['score_significance'] = 'No meaningful change'
        
        # Compare confidence levels
        old_confidence = old_prediction.get('confidence', 'UNKNOWN')
        new_confidence = new_prediction.get('confidence', 'UNKNOWN')
        
        if old_confidence != new_confidence:
            is_significant = True
            if significance_level == 'none':
                significance_level = 'medium'
            changes['confidence_changed'] = True
            changes['old_confidence'] = old_confidence
            changes['new_confidence'] = new_confidence
        else:
            changes['confidence_changed'] = False
        
        # Compare factors (if available)
        old_factors = set(old_prediction.get('factors', []))
        new_factors = set(new_prediction.get('factors', []))
        
        added_factors = new_factors - old_factors
        removed_factors = old_factors - new_factors
        
        if added_factors or removed_factors:
            changes['factors_changed'] = True
            changes['added_factors'] = list(added_factors)
            changes['removed_factors'] = list(removed_factors)
            
            if len(added_factors) + len(removed_factors) >= 2:
                is_significant = True
                if significance_level == 'none':
                    significance_level = 'medium'
        else:
            changes['factors_changed'] = False
        
        # Generate summary
        summary_parts = []
        
        if score_change > 0:
            summary_parts.append(f"Score increased by {score_change} points")
        elif score_change < 0:
            summary_parts.append(f"Score decreased by {abs(score_change)} points")
        else:
            summary_parts.append("Score unchanged")
        
        if changes['confidence_changed']:
            summary_parts.append(f"Confidence changed from {old_confidence} to {new_confidence}")
        
        if changes.get('factors_changed'):
            if added_factors:
                summary_parts.append(f"New factors: {', '.join(added_factors)}")
            if removed_factors:
                summary_parts.append(f"Removed factors: {', '.join(removed_factors)}")
        
        changes.update({
            'is_significant': is_significant,
            'significance_level': significance_level,
            'summary': '; '.join(summary_parts),
            'worth_updating': is_significant or abs(score_change) >= 1
        })
        
        return changes

def get_dashboard_summary(force_fresh: bool = False):
    """
    Main function to get weather analysis summary for dashboard
    
    Args:
        force_fresh (bool): If True, collect fresh weather data before analysis
    """
    try:
        # If force_fresh is requested, collect latest weather data first
        if force_fresh:
            logger.info("Force fresh requested - collecting latest weather data")
            try:
                from data_collector import EcowittCollector
                from database import WindDatabase
                
                collector = EcowittCollector()
                db = WindDatabase()
                
                # Collect recent weather data (last 6 hours to ensure we have fresh data)
                fresh_records = collector.get_latest_weather_data(hours_back=6)
                
                if fresh_records:
                    # Insert the fresh data into database
                    inserted_count = db.insert_wind_data(fresh_records)
                    logger.info(f"Inserted {inserted_count} fresh weather records")
                else:
                    logger.warning("No fresh weather data retrieved")
                    
            except Exception as e:
                logger.error(f"Failed to collect fresh weather data: {e}")
                # Continue with existing data rather than failing completely
        
        analyzer = WeatherAnalysisSummary()
        summary = analyzer.get_current_analysis_summary()
        
        # Add data freshness information
        data_age = analyzer.get_weather_data_age()
        summary['weather_data_age'] = data_age
        summary['data_staleness'] = analyzer.should_update_prediction(summary.get('katabatic_prediction', {}))
        
        # Add smart update notifications
        prediction = summary.get('katabatic_prediction', {})
        if prediction:
            update_analysis = analyzer.should_update_prediction(prediction)
            if update_analysis['should_update'] and update_analysis['priority'] in ['high', 'medium']:
                # Add to recommendations if update is suggested
                recommendations = summary.get('recommendations', [])
                recommendations.insert(0, {
                    'title': 'Prediction Update Available',
                    'message': update_analysis['recommendation'],
                    'priority': update_analysis['priority']
                })
                summary['recommendations'] = recommendations
        
        # Auto-store prediction if it exists and hasn't been stored today
        if 'katabatic_prediction' in summary:
            try:
                from prediction_tracker import PredictionTracker
                tracker = PredictionTracker()
                
                prediction = summary['katabatic_prediction']
                target_date = prediction.get('date_predicted_for')
                prediction_time = prediction.get('prediction_time', '')
                
                # Check if we already stored a prediction for this target date today
                # (to avoid duplicate predictions on dashboard refreshes)
                today = datetime.now().strftime('%Y-%m-%d')
                prediction_date = prediction_time[:10] if len(prediction_time) >= 10 else today
                
                if prediction_date == today and target_date:
                    # Only store if we haven't stored a prediction for this target date from today
                    from database import WindDatabase
                    db = WindDatabase()
                    
                    with db._get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute('''
                            SELECT COUNT(*) FROM katabatic_predictions 
                            WHERE target_date = ? AND DATE(prediction_timestamp) = ?
                        ''', (target_date, today))
                        
                        existing_count = cursor.fetchone()[0]
                        
                        if existing_count == 0:
                            prediction_id = tracker.store_prediction(prediction)
                            print(f"Auto-stored prediction {prediction_id} for {target_date}")
            except Exception as e:
                print(f"Failed to auto-store prediction: {e}")
        
        return summary
    except Exception as e:
        return {
            'error': str(e),
            'timestamp': datetime.now().isoformat(),
            'status': 'error'
        }

if __name__ == "__main__":
    # Test the summary generation
    summary = get_dashboard_summary()
    print(json.dumps(summary, indent=2))
