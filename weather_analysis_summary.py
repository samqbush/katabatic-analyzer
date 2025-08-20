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
        
        # Get most recent hour of data for both locations with full context
        cursor.execute("""
            SELECT 
                location_key,
                temp_c,
                pressure_mb,
                windspeed_kph,
                winddir,
                cloudcover,
                datetime,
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
        
        # Organize by location with enhanced context
        locations = {}
        location_metadata = {
            'morrison': {
                'name': 'Morrison',
                'elevation_ft': 5675,
                'elevation_m': 1730,
                'coordinates': '39.6425°N, 105.1928°W',
                'description': 'Base station in valley'
            },
            'evergreen': {
                'name': 'Evergreen', 
                'elevation_ft': 7220,
                'elevation_m': 2200,
                'coordinates': '39.6383°N, 105.3131°W',
                'description': 'Mountain station'
            }
        }
        
        for row in data:
            location_key, temp, pressure, wind_speed, wind_dir, cloud, datetime_str, hour = row
            locations[location_key] = {
                'temp': temp,
                'pressure': pressure,
                'wind_speed': wind_speed,
                'wind_dir': wind_dir,
                'cloud': cloud,
                'hour': int(hour),
                'datetime': datetime_str,
                'metadata': location_metadata.get(location_key, {})
            }
        
        if 'morrison' not in locations or 'evergreen' not in locations:
            return {
                'score': 0,
                'status': 'Missing location data',
                'factors': []
            }
        
        m_data = locations['morrison']
        e_data = locations['evergreen']
        
        # Calculate katabatic score with detailed breakdown
        score = 0
        factors = []
        score_breakdown = {}
        
        # Temperature inversion (0-3 pts) with enhanced context
        temp_diff = e_data['temp'] - m_data['temp']
        temp_points = 0
        temp_description = f"Temperature difference: {temp_diff:.1f}°C"
        
        # Calculate data age in minutes
        from datetime import datetime
        try:
            measurement_time = datetime.strptime(m_data['datetime'], '%Y-%m-%d %H:%M:%S')
            data_age_minutes = int((datetime.now() - measurement_time).total_seconds() / 60)
        except:
            data_age_minutes = 0
        
        # Enhanced temperature context with overnight evolution awareness
        elevation_diff = e_data['metadata'].get('elevation_ft', 0) - m_data['metadata'].get('elevation_ft', 0)
        temp_context = {
            'morrison_temp': f"{m_data['temp']:.1f}°C",
            'evergreen_temp': f"{e_data['temp']:.1f}°C",
            'measurement_time': m_data['datetime'],
            'data_age_minutes': data_age_minutes,
            'elevation_difference': f"{elevation_diff:,} ft ({e_data['metadata'].get('name', 'Mountain')} higher)",
            'locations': f"{m_data['metadata'].get('name', 'Morrison')} ({m_data['metadata'].get('elevation_ft', 0):,} ft) vs {e_data['metadata'].get('name', 'Evergreen')} ({e_data['metadata'].get('elevation_ft', 0):,} ft)",
            'data_source': 'Visual Crossing Weather API - Overnight Evolution Analysis',
            'measurement_method': 'Current conditions for overnight cooling evolution prediction (11pm-6am)',
            'expected_inversion': 'Cooling strengthens throughout night - peak typically 2-6am',
            'actual_vs_expected': f"Current: {abs(temp_diff):.1f}°C differential (will evolve overnight)",
            'overnight_evolution': 'Katabatic strength increases as radiative cooling accumulates through the night'
        }
        
        if temp_diff < -2.0:
            temp_points = 3
            factors.append(f"Strong temperature inversion ({temp_diff:.1f}°C)")
            temp_description = f"Strong inversion ({temp_diff:.1f}°C)"
            temp_context['interpretation'] = 'Excellent for katabatic flow - cold air will drain downslope from mountains'
        elif temp_diff < -0.5:
            temp_points = 2
            factors.append(f"Moderate temperature inversion ({temp_diff:.1f}°C)")
            temp_description = f"Moderate inversion ({temp_diff:.1f}°C)"
            temp_context['interpretation'] = 'Good for katabatic flow - some cold air drainage expected'
        elif temp_diff < 0:
            temp_points = 1
            factors.append(f"Weak temperature inversion ({temp_diff:.1f}°C)")
            temp_description = f"Weak inversion ({temp_diff:.1f}°C)"
            temp_context['interpretation'] = 'Minimal katabatic potential - slight temperature difference'
        else:
            temp_description = f"No inversion ({temp_diff:.1f}°C)"
            temp_context['interpretation'] = 'Poor for katabatic flow - mountains not cooler than valley'
        
        score += temp_points
        score_breakdown['temperature_inversion'] = {
            'points': temp_points,
            'max': 3,
            'description': temp_description,
            'category': 'Temperature Inversion',
            'context': temp_context
        }
        
        # Pressure gradient (0-2 pts) with enhanced context
        press_diff = m_data['pressure'] - e_data['pressure']
        pressure_points = 0
        pressure_description = f"Pressure difference: {press_diff:.1f} mb"
        
        # Enhanced pressure context with overnight evolution awareness
        pressure_context = {
            'morrison_pressure': f"{m_data['pressure']:.1f} mb",
            'evergreen_pressure': f"{e_data['pressure']:.1f} mb",
            'measurement_time': m_data['datetime'],
            'data_age_minutes': data_age_minutes,
            'locations': f"{m_data['metadata'].get('name', 'Morrison')} vs {e_data['metadata'].get('name', 'Evergreen')}",
            'data_source': 'Visual Crossing Weather API - Overnight Evolution Analysis',
            'measurement_method': 'Current pressure gradient for overnight flow prediction',
            'elevation_context': f"Current gradient - overnight cooling will modify density-driven flow",
            'ideal_gradient': 'Morrison higher pressure supports downslope katabatic flow overnight',
            'overnight_evolution': 'Pressure gradient combines with thermal gradient to drive overnight flow'
        }
        
        if press_diff > 1.0:
            pressure_points = 2
            factors.append(f"Strong pressure gradient ({press_diff:.1f} mb)")
            pressure_description = f"Strong gradient ({press_diff:.1f} mb)"
            pressure_context['interpretation'] = 'Excellent pressure gradient drives strong katabatic flow from mountains'
        elif press_diff > 0.3:
            pressure_points = 1
            factors.append(f"Moderate pressure gradient ({press_diff:.1f} mb)")
            pressure_description = f"Moderate gradient ({press_diff:.1f} mb)"
            pressure_context['interpretation'] = 'Moderate pressure difference supports some katabatic flow'
        else:
            pressure_description = f"Weak gradient ({press_diff:.1f} mb)"
            if press_diff < 0:
                pressure_context['interpretation'] = 'Unfavorable pressure gradient - higher pressure in mountains opposes katabatic flow'
            else:
                pressure_context['interpretation'] = 'Minimal pressure difference - little pressure-driven flow'
        
        score += pressure_points
        score_breakdown['pressure_gradient'] = {
            'points': pressure_points,
            'max': 2,
            'description': pressure_description,
            'category': 'Pressure Gradient',
            'context': pressure_context
        }
        
        # Clear skies (0-2 pts) with enhanced context
        avg_cloud = (m_data['cloud'] + e_data['cloud']) / 2
        sky_points = 0
        sky_description = f"Cloud cover: {avg_cloud:.0f}%"
        
        # Enhanced sky context with overnight evolution awareness
        sky_context = {
            'morrison_clouds': f"{m_data['cloud']:.0f}%",
            'evergreen_clouds': f"{e_data['cloud']:.0f}%",
            'average_clouds': f"{avg_cloud:.0f}%",
            'measurement_time': m_data['datetime'],
            'data_age_minutes': data_age_minutes,
            'locations': f"Averaged between {m_data['metadata'].get('name', 'Morrison')} and {e_data['metadata'].get('name', 'Evergreen')}",
            'data_source': 'Visual Crossing Weather API - Overnight Evolution Analysis',
            'measurement_method': 'Current sky conditions for overnight radiative cooling prediction',
            'radiative_cooling_requirement': 'Clear skies enable rapid overnight cooling that drives katabatic flow',
            'overnight_evolution': 'Sky conditions determine cooling rate from 11pm through peak (typically 2-6am)'
        }
        
        if avg_cloud < 15:
            sky_points = 2
            factors.append(f"Clear skies ({avg_cloud:.0f}% clouds)")
            sky_description = f"Clear skies ({avg_cloud:.0f}% clouds)"
            sky_context['interpretation'] = 'Excellent for radiative cooling - clear skies allow rapid heat loss after sunset'
        elif avg_cloud < 30:
            sky_points = 1
            factors.append(f"Mostly clear ({avg_cloud:.0f}% clouds)")
            sky_description = f"Mostly clear ({avg_cloud:.0f}% clouds)"
            sky_context['interpretation'] = 'Good for radiative cooling - some clouds but still allows significant heat loss'
        else:
            sky_description = f"Cloudy ({avg_cloud:.0f}% clouds)"
            sky_context['interpretation'] = 'Poor for radiative cooling - clouds trap heat and prevent temperature inversion formation'
        
        score += sky_points
        score_breakdown['clear_skies'] = {
            'points': sky_points,
            'max': 2,
            'description': sky_description,
            'category': 'Clear Skies',
            'context': sky_context
        }
        
        # Timing (0-2 pts) with enhanced context
        current_hour = m_data['hour']
        timing_points = 0
        timing_description = f"Current time: {current_hour:02d}:00"
        
        # Enhanced timing context
        timing_context = {
            'current_hour': f"{current_hour:02d}:00 MT",
            'measurement_time': m_data['datetime'],
            'data_age_minutes': data_age_minutes,
            'timezone': 'Mountain Time (America/Denver)',
            'katabatic_physics': 'Katabatic winds form after sunset when radiative cooling creates temperature inversions',
            'peak_hours': '9 PM - 5 AM (strongest after midnight)',
            'transition_hours': '6-8 AM (morning residual), 6-8 PM (evening onset)'
        }
        
        if 21 <= current_hour or current_hour <= 5:
            timing_points = 2
            factors.append("Nighttime (peak katabatic hours)")
            timing_description = "Peak katabatic hours"
            timing_context['interpretation'] = 'Optimal timing - nighttime hours when katabatic winds are strongest due to maximum radiative cooling'
        elif 6 <= current_hour <= 8 or 18 <= current_hour <= 20:
            timing_points = 1
            factors.append("Transition hours")
            timing_description = "Transition hours"
            if 6 <= current_hour <= 8:
                timing_context['interpretation'] = 'Morning transition - residual katabatic effects may persist from overnight cooling'
            else:
                timing_context['interpretation'] = 'Evening transition - katabatic development may begin as surface cooling starts after sunset'
        else:
            timing_description = "Daytime hours"
            timing_context['interpretation'] = 'Poor timing - daytime heating prevents katabatic flow formation, expect upslope (anabatic) winds instead'
        
        score += timing_points
        score_breakdown['timing'] = {
            'points': timing_points,
            'max': 2,
            'description': timing_description,
            'category': 'Timing',
            'context': timing_context
        }
        
        # Wind activity (0-1 pt) with enhanced context
        wind_points = 0
        wind_description = f"Wind speed: {m_data['wind_speed']:.1f} km/h"
        
        # Enhanced wind context with overnight evolution awareness
        wind_context = {
            'current_speed': f"{m_data['wind_speed']:.1f} km/h ({m_data['wind_speed'] * 0.621371:.1f} mph)",
            'current_direction': f"{m_data['wind_dir']:.0f}° ({'N' if 337.5 <= m_data['wind_dir'] or m_data['wind_dir'] < 22.5 else 'NE' if m_data['wind_dir'] < 67.5 else 'E' if m_data['wind_dir'] < 112.5 else 'SE' if m_data['wind_dir'] < 157.5 else 'S' if m_data['wind_dir'] < 202.5 else 'SW' if m_data['wind_dir'] < 247.5 else 'W' if m_data['wind_dir'] < 292.5 else 'NW'})",
            'measurement_location': f"{m_data['metadata'].get('name', 'Morrison')} ({m_data['metadata'].get('elevation_ft', 0):,} ft)",
            'measurement_time': m_data['datetime'],
            'data_age_minutes': data_age_minutes,
            'data_source': 'Visual Crossing Weather API - Overnight Evolution Analysis',
            'katabatic_direction_range': '225-315° (SW to NW - downslope from mountains)',
            'is_katabatic_direction': 225 <= m_data['wind_dir'] <= 315,
            'minimum_threshold': '8 km/h (5 mph) for meaningful wind activity',
            'overnight_evolution': 'Katabatic winds typically strengthen from 11pm, peak 2-6am, then weaken by morning'
        }
        
        if m_data['wind_speed'] > 8:
            wind_points = 1
            factors.append(f"Active winds ({m_data['wind_speed']:.1f} km/h)")
            wind_description = f"Active winds ({m_data['wind_speed']:.1f} km/h)"
            if 225 <= m_data['wind_dir'] <= 315:
                wind_context['interpretation'] = 'Excellent - active winds from katabatic direction indicate downslope flow is occurring'
            else:
                wind_context['interpretation'] = 'Good wind activity but direction suggests synoptic (regional) rather than katabatic flow'
        else:
            wind_description = f"Light winds ({m_data['wind_speed']:.1f} km/h)"
            wind_context['interpretation'] = 'Light winds may indicate calm conditions suitable for katabatic development, or insufficient flow for detection'
        
        score += wind_points
        score_breakdown['wind_activity'] = {
            'points': wind_points,
            'max': 1,
            'description': wind_description,
            'category': 'Wind Activity',
            'context': wind_context
        }
        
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
            'is_katabatic_direction': 225 <= m_data['wind_dir'] <= 315,
            'score_breakdown': score_breakdown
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
        
        # Add pattern analysis insights
        pattern_insights = self._analyze_wind_patterns(cursor)
        insights.extend(pattern_insights)
        
        return insights
    
    def _analyze_wind_patterns(self, cursor):
        """Analyze wind patterns to classify synoptic vs katabatic patterns dynamically"""
        pattern_insights = []
        
        try:
            from database import WindDatabase
            
            db = WindDatabase()
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
            
            recent_wind_data = db.get_wind_data(start_date, end_date)
            
            if not recent_wind_data.empty and len(recent_wind_data) > 100:  # Need substantial sample
                # Analyze strong wind events (15+ mph)
                strong_winds = recent_wind_data[recent_wind_data['wind_speed'] >= 15]
                
                if len(strong_winds) > 0:
                    # Calculate predominant wind directions for strong winds
                    avg_strong_wind_dir = strong_winds['wind_direction'].mean()
                    
                    # Count katabatic vs non-katabatic strong winds
                    katabatic_strong = strong_winds[
                        (strong_winds['wind_direction'] >= 225) & 
                        (strong_winds['wind_direction'] <= 315)
                    ]
                    
                    katabatic_percentage = (len(katabatic_strong) / len(strong_winds)) * 100
                    
                    # Determine pattern type based on analysis
                    if katabatic_percentage > 70:
                        pattern_insights.append({
                            'type': 'discovery',
                            'title': 'Katabatic Wind Pattern Detected',
                            'message': f'Recent strong winds are predominantly katabatic ({katabatic_percentage:.1f}% westerly, avg direction: {avg_strong_wind_dir:.0f}°). True downslope flow pattern confirmed!',
                            'severity': 'info'
                        })
                    elif katabatic_percentage < 30:
                        # Analyze the actual direction pattern
                        if 120 <= avg_strong_wind_dir <= 200:  # Southerly winds
                            pattern_insights.append({
                                'type': 'observation',
                                'title': 'Synoptic Weather Pattern Dominance',
                                'message': f'Recent strong winds are primarily synoptic patterns ({katabatic_percentage:.1f}% katabatic vs {100-katabatic_percentage:.1f}% regional, avg direction: {avg_strong_wind_dir:.0f}°). These are regional weather systems, not mountain katabatic flows.',
                                'severity': 'info'
                            })
                        elif 30 <= avg_strong_wind_dir <= 90:  # Easterly winds
                            pattern_insights.append({
                                'type': 'observation',
                                'title': 'Upslope Flow Pattern',
                                'message': f'Recent strong winds show upslope patterns (avg direction: {avg_strong_wind_dir:.0f}°). These are opposite to katabatic downslope flows and indicate daytime heating effects or synoptic systems.',
                                'severity': 'info'
                            })
                        else:
                            pattern_insights.append({
                                'type': 'observation',
                                'title': 'Mixed Wind Pattern',
                                'message': f'Recent strong winds show varied directions (avg: {avg_strong_wind_dir:.0f}°, {katabatic_percentage:.1f}% katabatic). Pattern analysis suggests complex local effects.',
                                'severity': 'info'
                            })
                    else:
                        pattern_insights.append({
                            'type': 'observation',
                            'title': 'Transitional Wind Patterns',
                            'message': f'Recent winds show mixed katabatic/synoptic patterns ({katabatic_percentage:.1f}% katabatic). Both mountain drainage and regional systems are active.',
                            'severity': 'info'
                        })
                    
                    # Add timing analysis for strong winds
                    if 'datetime_local' in recent_wind_data.columns:
                        strong_winds = strong_winds.copy()  # Fix pandas warning
                        strong_winds['hour'] = pd.to_datetime(strong_winds['datetime_local']).dt.hour
                        night_strong = strong_winds[strong_winds['hour'].between(21, 23) | strong_winds['hour'].between(0, 5)]
                        morning_strong = strong_winds[strong_winds['hour'].between(6, 8)]
                        day_strong = strong_winds[strong_winds['hour'].between(9, 17)]
                        
                        if len(night_strong) > len(day_strong) * 1.5:  # Significantly more night activity
                            night_katabatic = night_strong[
                                (night_strong['wind_direction'] >= 225) & 
                                (night_strong['wind_direction'] <= 315)
                            ]
                            night_katabatic_pct = (len(night_katabatic) / len(night_strong)) * 100 if len(night_strong) > 0 else 0
                            
                            if night_katabatic_pct > 50:
                                pattern_insights.append({
                                    'type': 'discovery',
                                    'title': 'Nighttime Katabatic Activity Confirmed',
                                    'message': f'Strong winds are {len(night_strong)/len(strong_winds)*100:.0f}% nocturnal with {night_katabatic_pct:.0f}% westerly flow. Classic katabatic timing pattern detected!',
                                    'severity': 'info'
                                })
                        elif len(day_strong) > len(night_strong) * 1.5:  # More daytime activity
                            pattern_insights.append({
                                'type': 'observation',
                                'title': 'Daytime Wind Activity Dominance',
                                'message': f'Strong winds are {len(day_strong)/len(strong_winds)*100:.0f}% daytime. This suggests synoptic weather systems rather than nighttime katabatic patterns.',
                                'severity': 'info'
                            })
                
                # Historical context - analyze if we have data from significant past periods
                historical_start = (datetime.now() - timedelta(days=60)).strftime('%Y-%m-%d')
                historical_data = db.get_wind_data(historical_start, end_date)
                
                if len(historical_data) > 1000:  # Substantial historical data
                    hist_strong = historical_data[historical_data['wind_speed'] >= 15]
                    if len(hist_strong) > 50:
                        hist_katabatic = hist_strong[
                            (hist_strong['wind_direction'] >= 225) & 
                            (hist_strong['wind_direction'] <= 315)
                        ]
                        hist_katabatic_pct = (len(hist_katabatic) / len(hist_strong)) * 100
                        
                        # Compare recent vs historical patterns
                        pattern_change = katabatic_percentage - hist_katabatic_pct
                        if abs(pattern_change) > 20:
                            if pattern_change > 0:
                                pattern_insights.append({
                                    'type': 'discovery',
                                    'title': 'Increasing Katabatic Activity',
                                    'message': f'Recent winds show {pattern_change:+.1f}% more katabatic patterns vs historical average ({hist_katabatic_pct:.1f}%). Seasonal or weather pattern shift detected.',
                                    'severity': 'info'
                                })
                            else:
                                pattern_insights.append({
                                    'type': 'observation',
                                    'title': 'Synoptic Pattern Increase',
                                    'message': f'Recent winds show {abs(pattern_change):.1f}% fewer katabatic patterns vs historical ({hist_katabatic_pct:.1f}% typical). Regional weather systems more active lately.',
                                    'severity': 'info'
                                })
                        
        except Exception as e:
            logger.warning(f"Pattern analysis failed: {e}")
            # Fallback to simple wind direction analysis from weather data
            try:
                cursor.execute("""
                    SELECT winddir, windspeed_kph 
                    FROM weather_data 
                    WHERE datetime >= datetime('now', '-7 days')
                    AND windspeed_kph >= 24  -- 15 mph threshold
                """)
                
                strong_weather_data = cursor.fetchall()
                if len(strong_weather_data) > 5:
                    directions = [row[0] for row in strong_weather_data]
                    avg_dir = sum(directions) / len(directions)
                    katabatic_count = sum(1 for d in directions if 225 <= d <= 315)
                    katabatic_pct = (katabatic_count / len(directions)) * 100
                    
                    if katabatic_pct < 30 and 120 <= avg_dir <= 200:
                        pattern_insights.append({
                            'type': 'observation',
                            'title': 'Recent Pattern Analysis',
                            'message': f'Weather data shows {len(strong_weather_data)} strong wind events, primarily from {avg_dir:.0f}° (southerly). These appear to be synoptic weather patterns rather than katabatic flows.',
                            'severity': 'info'
                        })
            except Exception as e2:
                logger.warning(f"Fallback pattern analysis also failed: {e2}")
        
        return pattern_insights
    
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
        
        # Enhanced prediction with overnight evolution analysis
        overnight_prediction = self._analyze_overnight_evolution(score, current_hour)
        
        # Prediction confidence and timing
        if score >= 7:
            prediction.update({
                'confidence': 'HIGH',
                'prediction': 'Strong katabatic winds expected',
                'peak_timing': overnight_prediction.get('predicted_peak_time', '2 AM - 4 AM'),
                'expected_direction': '225-315° (Westerly downslope)',
                'expected_strength': 'Strong sustained winds',
                'verification_note': f"Monitor for westerly winds {overnight_prediction.get('monitoring_hours', 'tonight 11PM-6AM')}",
                'predicted_peak_time': overnight_prediction.get('predicted_peak_hour'),
                'predicted_max_differential': overnight_prediction.get('predicted_max_differential'),
                'overnight_confidence': overnight_prediction.get('confidence_score', 0.7)
            })
        elif score >= 5:
            prediction.update({
                'confidence': 'MODERATE', 
                'prediction': 'Moderate katabatic potential',
                'peak_timing': overnight_prediction.get('predicted_peak_time', '12 AM - 4 AM'),
                'expected_direction': '200-330° (SW to NW)',
                'expected_strength': 'Moderate downslope flow',
                'verification_note': f"Check for westerly flow {overnight_prediction.get('monitoring_hours', 'overnight')}",
                'predicted_peak_time': overnight_prediction.get('predicted_peak_hour'),
                'predicted_max_differential': overnight_prediction.get('predicted_max_differential'),
                'overnight_confidence': overnight_prediction.get('confidence_score', 0.5)
            })
        elif score >= 3:
            prediction.update({
                'confidence': 'LOW',
                'prediction': 'Weak katabatic potential',
                'peak_timing': overnight_prediction.get('predicted_peak_time', 'Variable'),
                'expected_direction': 'Variable',
                'expected_strength': 'Minimal downslope effects',
                'verification_note': f"Monitor {overnight_prediction.get('monitoring_hours', 'overnight')} - synoptic patterns likely dominant",
                'predicted_peak_time': overnight_prediction.get('predicted_peak_hour'),
                'predicted_max_differential': overnight_prediction.get('predicted_max_differential'),
                'overnight_confidence': overnight_prediction.get('confidence_score', 0.3)
            })
        else:
            prediction.update({
                'confidence': 'VERY LOW',
                'prediction': 'Poor katabatic conditions',
                'peak_timing': 'None expected',
                'expected_direction': 'Non-katabatic patterns',
                'expected_strength': 'Regional weather patterns only',
                'verification_note': 'No katabatic flow expected - regional patterns will dominate',
                'predicted_peak_time': None,
                'predicted_max_differential': None,
                'overnight_confidence': 0.1
            })
        
        conn.close()
        return prediction
    
    def get_enhanced_katabatic_analysis(self) -> Dict:
        """Enhanced katabatic analysis with synoptic interference detection"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Get base katabatic score
            base_analysis = self._calculate_current_katabatic_score(cursor)
            
            # Add synoptic interference assessment
            synoptic_analysis = self._assess_synoptic_interference(cursor)
            
            # Add morning sustainability prediction
            sustainability_analysis = self._predict_morning_sustainability(cursor)
            
            # Combine analyses
            enhanced_analysis = {
                'base_katabatic_score': base_analysis,
                'synoptic_interference': synoptic_analysis,
                'morning_sustainability': sustainability_analysis,
                'overall_assessment': self._generate_overall_assessment(
                    base_analysis, synoptic_analysis, sustainability_analysis
                ),
                'timestamp': datetime.now().isoformat()
            }
            
            conn.close()
            return enhanced_analysis
            
        except Exception as e:
            logger.error(f"Enhanced analysis failed: {e}")
            conn.close()
            return {'error': str(e)}
    
    def _assess_synoptic_interference(self, cursor) -> Dict:
        """Assess synoptic interference with katabatic patterns"""
        
        interference_analysis = {
            'risk_level': 'unknown',
            'risk_score': 0,
            'interference_indicators': [],
            'pattern_stability': 0,
            'disruption_timing': None
        }
        
        try:
            # Import here to avoid circular imports
            from synoptic_detector import SynopticPatternDetector
            
            detector = SynopticPatternDetector()
            today = datetime.now().strftime('%Y-%m-%d')
            
            # Get synoptic analysis
            synoptic_result = detector.analyze_synoptic_interference(today)
            
            interference_analysis.update({
                'risk_level': 'high' if synoptic_result['katabatic_disruption_risk'] >= 60 else 
                             'moderate' if synoptic_result['katabatic_disruption_risk'] >= 30 else 'low',
                'risk_score': synoptic_result['katabatic_disruption_risk'],
                'pattern_classification': synoptic_result['pattern_classification'],
                'early_warning_signals': synoptic_result['early_warning_signals'],
                'stability_assessment': synoptic_result['stability_assessment']
            })
            
        except Exception as e:
            logger.warning(f"Synoptic interference assessment failed: {e}")
            interference_analysis['error'] = str(e)
        
        return interference_analysis
    
    def _predict_morning_sustainability(self, cursor) -> Dict:
        """Predict sustainability of morning katabatic patterns"""
        
        sustainability = {
            'sustainability_score': 0,
            'expected_duration': 'unknown',
            'failure_risk': 'unknown',
            'critical_hours': [],
            'sustainability_factors': []
        }
        
        try:
            # Get recent wind patterns to assess sustainability
            from database import WindDatabase
            
            db = WindDatabase()
            
            # Analyze recent 3-day pattern for sustainability indicators
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d')
            
            recent_data = db.get_wind_data(start_date, end_date)
            
            if not recent_data.empty:
                # Analyze morning sustainability patterns
                recent_data['datetime_obj'] = pd.to_datetime(recent_data['datetime_local'])
                recent_data['hour'] = recent_data['datetime_obj'].dt.hour
                recent_data['date'] = recent_data['datetime_obj'].dt.date
                
                # Look at morning evolution patterns by day
                morning_sustainability_scores = []
                
                for date in recent_data['date'].unique():
                    day_data = recent_data[recent_data['date'] == date]
                    morning_data = day_data[day_data['hour'].between(4, 8)]
                    
                    if not morning_data.empty and len(morning_data) >= 12:  # At least 1 hour
                        # Calculate sustainability score for this day
                        scores = []
                        for hour in range(4, 8):
                            hour_data = morning_data[morning_data['hour'] == hour]
                            if not hour_data.empty:
                                avg_speed = hour_data['wind_speed'].mean()
                                scores.append(avg_speed)
                        
                        if len(scores) >= 3:
                            # Check for sustainability (not rapid decline)
                            import numpy as np
                            trend = np.polyfit(range(len(scores)), scores, 1)[0]
                            
                            if trend > -0.5:  # Stable or strengthening
                                morning_sustainability_scores.append(80)
                            elif trend > -1.5:  # Moderate decline
                                morning_sustainability_scores.append(60)
                            elif trend > -3.0:  # Rapid decline
                                morning_sustainability_scores.append(30)
                            else:  # Very rapid decline
                                morning_sustainability_scores.append(10)
                
                # Calculate overall sustainability prediction
                if morning_sustainability_scores:
                    avg_sustainability = sum(morning_sustainability_scores) / len(morning_sustainability_scores)
                    sustainability['sustainability_score'] = avg_sustainability
                    
                    if avg_sustainability >= 70:
                        sustainability['expected_duration'] = '4+ hours'
                        sustainability['failure_risk'] = 'low'
                    elif avg_sustainability >= 50:
                        sustainability['expected_duration'] = '2-3 hours'
                        sustainability['failure_risk'] = 'moderate'
                    elif avg_sustainability >= 30:
                        sustainability['expected_duration'] = '1-2 hours'
                        sustainability['failure_risk'] = 'high'
                    else:
                        sustainability['expected_duration'] = '<1 hour'
                        sustainability['failure_risk'] = 'very_high'
                    
                    # Identify critical hours based on patterns
                    if avg_sustainability < 50:
                        sustainability['critical_hours'] = ['06:00', '07:00', '08:00']
                    elif avg_sustainability < 70:
                        sustainability['critical_hours'] = ['07:00', '08:00']
        
        except Exception as e:
            logger.warning(f"Morning sustainability prediction failed: {e}")
            sustainability['error'] = str(e)
        
        return sustainability
    
    def _generate_overall_assessment(self, base_analysis: Dict, synoptic_analysis: Dict, 
                                   sustainability_analysis: Dict) -> Dict:
        """Generate overall assessment combining all analyses"""
        
        assessment = {
            'overall_confidence': 'unknown',
            'session_recommendation': 'unknown',
            'key_risks': [],
            'success_probability': 0,
            'recommended_actions': []
        }
        
        try:
            base_score = base_analysis.get('score', 0)
            synoptic_risk = synoptic_analysis.get('risk_score', 0)
            sustainability_score = sustainability_analysis.get('sustainability_score', 0)
            
            # Adjust base score based on synoptic interference
            adjusted_score = base_score
            
            if synoptic_risk >= 60:
                adjusted_score = min(adjusted_score * 0.5, 4)  # Major downgrade
                assessment['key_risks'].append('High synoptic interference risk')
            elif synoptic_risk >= 30:
                adjusted_score = min(adjusted_score * 0.7, 6)  # Moderate downgrade
                assessment['key_risks'].append('Moderate synoptic interference')
            
            # Further adjust based on sustainability
            if sustainability_score < 30:
                adjusted_score = min(adjusted_score * 0.6, 5)
                assessment['key_risks'].append('Poor morning sustainability expected')
            elif sustainability_score < 50:
                adjusted_score = min(adjusted_score * 0.8, 7)
                assessment['key_risks'].append('Moderate sustainability concerns')
            
            # Calculate success probability
            success_probability = min(100, max(0, (adjusted_score / 10) * 100))
            
            # Apply sustainability factor
            sustainability_factor = sustainability_score / 100
            success_probability *= sustainability_factor
            
            assessment['success_probability'] = success_probability
            
            # Generate recommendations
            if success_probability >= 80:
                assessment['overall_confidence'] = 'high'
                assessment['session_recommendation'] = 'full_session_recommended'
                assessment['recommended_actions'] = ['Plan normal session', 'Monitor for changes']
            elif success_probability >= 60:
                assessment['overall_confidence'] = 'moderate'
                assessment['session_recommendation'] = 'proceed_with_caution'
                assessment['recommended_actions'] = ['Shorter session recommended', 'Monitor closely', 'Have backup plans']
            elif success_probability >= 40:
                assessment['overall_confidence'] = 'low'
                assessment['session_recommendation'] = 'high_risk_session'
                assessment['recommended_actions'] = ['Very short session only', 'Monitor continuously', 'Expect early termination']
            else:
                assessment['overall_confidence'] = 'very_low'
                assessment['session_recommendation'] = 'not_recommended'
                assessment['recommended_actions'] = ['Avoid session', 'Conditions likely to fail', 'Wait for better patterns']
            
            # Add specific warnings based on analyses
            warnings = synoptic_analysis.get('early_warning_signals', [])
            if warnings:
                assessment['key_risks'].extend(warnings)
            
            failure_risk = sustainability_analysis.get('failure_risk', 'unknown')
            if failure_risk in ['high', 'very_high']:
                assessment['recommended_actions'].append(f'High failure risk - {failure_risk}')
            
        except Exception as e:
            logger.error(f"Overall assessment generation failed: {e}")
            assessment['error'] = str(e)
        
        return assessment
    
    def _analyze_overnight_evolution(self, base_score: int, current_hour: int) -> Dict:
        """
        Analyze overnight temperature evolution to predict peak katabatic timing
        
        Args:
            base_score (int): Current katabatic score
            current_hour (int): Current hour of day
            
        Returns:
            Dict: Overnight evolution analysis
        """
        try:
            from overnight_cooling_analyzer import OvernightCoolingAnalyzer
            
            # Get tomorrow's date for prediction
            from datetime import datetime, timedelta
            tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            
            analyzer = OvernightCoolingAnalyzer()
            
            # Try to get forecast-based analysis
            peak_info = analyzer.get_peak_timing_prediction(tomorrow)
            
            if peak_info.get('predicted_peak_hour') is not None:
                # Use forecast data
                predicted_hour = peak_info['predicted_peak_hour']
                confidence_score = 0.8 if peak_info.get('confidence') == 'high' else 0.6
                
                # Format monitoring hours
                if predicted_hour in [2, 3, 4]:
                    monitoring_hours = f"{predicted_hour-1}AM-{predicted_hour+1}AM peak window"
                else:
                    monitoring_hours = "11PM-6AM (full overnight period)"
                
                return {
                    'predicted_peak_hour': predicted_hour,
                    'predicted_peak_time': peak_info.get('predicted_peak_time', f"{predicted_hour}:00 AM"),
                    'predicted_max_differential': peak_info.get('predicted_max_differential'),
                    'confidence_score': confidence_score,
                    'monitoring_hours': monitoring_hours,
                    'analysis_source': 'forecast_data'
                }
            
        except Exception as e:
            logger.warning(f"Overnight evolution analysis failed: {e}")
        
        # Fallback to climatological predictions based on base score and time
        if base_score >= 7:
            # Strong conditions - peak likely 2-4 AM
            predicted_hour = 3
            predicted_time = "3:00 AM"
            confidence_score = 0.7
            monitoring_hours = "2AM-4AM peak window"
        elif base_score >= 5:
            # Moderate conditions - peak likely 1-5 AM  
            predicted_hour = 2
            predicted_time = "2:00 AM"
            confidence_score = 0.5
            monitoring_hours = "11PM-5AM monitoring period"
        else:
            # Low conditions - variable timing
            predicted_hour = None
            predicted_time = "Variable"
            confidence_score = 0.3
            monitoring_hours = "11PM-6AM (if any flow develops)"
        
        return {
            'predicted_peak_hour': predicted_hour,
            'predicted_peak_time': predicted_time,
            'predicted_max_differential': None,
            'confidence_score': confidence_score,
            'monitoring_hours': monitoring_hours,
            'analysis_source': 'climatological'
        }
    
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
