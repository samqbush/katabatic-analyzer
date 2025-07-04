#!/usr/bin/env python3
"""
Weather analysis summary for dashboard integration
Provides current weather analysis, scoring, and historical insights
"""

import sqlite3
from datetime import datetime, timedelta
import json
from config import DATABASE_PATH
from weather_collector import WeatherDataCollector
import os

class WeatherAnalysisSummary:
    def __init__(self):
        self.db_path = DATABASE_PATH
        self.collector = WeatherDataCollector(os.getenv('VISUAL_CROSSING_API_KEY'))
    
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
        """Get key insights from historical analysis"""
        
        insights = [
            {
                'type': 'discovery',
                'title': 'Wind Pattern Analysis',
                'message': 'Your June 29 & July 2 "good wind days" were synoptic weather patterns (regional winds), not katabatic flows.',
                'severity': 'info'
            },
            {
                'type': 'technical',
                'title': 'Katabatic Signature',
                'message': 'True katabatic winds require westerly direction (225-315°) and temperature inversions. Your good days had southerly winds (164-174°).',
                'severity': 'info'
            }
        ]
        
        # Check data coverage
        cursor.execute("SELECT COUNT(DISTINCT date(datetime)) FROM weather_data")
        days_of_data = cursor.fetchone()[0]
        
        if days_of_data < 30:
            insights.append({
                'type': 'recommendation',
                'title': 'Data Collection',
                'message': f'Currently have {days_of_data} days of data. Collect 30+ days for better pattern analysis.',
                'severity': 'warning'
            })
        
        return insights
    
    def _get_recommendations(self, katabatic_score):
        """Get actionable recommendations based on current conditions"""
        
        recommendations = []
        
        score = katabatic_score['score']
        
        if score >= 7:
            recommendations.append({
                'title': 'High Katabatic Potential',
                'message': 'Excellent conditions for true downslope winds. Monitor for westerly wind direction.',
                'priority': 'high'
            })
        elif score >= 5:
            recommendations.append({
                'title': 'Moderate Conditions',
                'message': 'Some katabatic indicators present. Check wind direction trends.',
                'priority': 'medium'
            })
        else:
            recommendations.append({
                'title': 'Low Katabatic Potential',
                'message': 'Current conditions favor synoptic weather patterns over katabatic flow.',
                'priority': 'low'
            })
        
        # Always include data collection recommendation
        recommendations.append({
            'title': 'Continuous Monitoring',
            'message': 'Keep collecting weather data to improve pattern recognition and validation.',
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

def get_dashboard_summary():
    """Main function to get weather analysis summary for dashboard"""
    try:
        analyzer = WeatherAnalysisSummary()
        return analyzer.get_current_analysis_summary()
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
