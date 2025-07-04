#!/usr/bin/env python3
"""
Enhanced katabatic wind analysis with hourly patterns and validation metrics
"""

import sqlite3
import pandas as pd
from datetime import datetime
import os
from config import DATABASE_PATH
import matplotlib.pyplot as plt
import numpy as np

def analyze_hourly_katabatic_patterns():
    """Analyze hourly patterns to identify katabatic wind signatures"""
    
    conn = sqlite3.connect(DATABASE_PATH)
    
    # Get all weather data with hourly breakdown
    query = """
    SELECT 
        location_key,
        location_name,
        datetime,
        temp_c,
        humidity,
        pressure_mb,
        windspeed_kph,
        winddir,
        windgust_kph,
        cloudcover,
        solarradiation,
        conditions,
        dewpoint_c,
        feelslike_c
    FROM weather_data 
    WHERE datetime BETWEEN '2025-06-25' AND '2025-07-05T23:59:59'
    ORDER BY datetime, location_key
    """
    
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    # Convert datetime and add time components
    df['datetime'] = pd.to_datetime(df['datetime'])
    df['date'] = df['datetime'].dt.date
    df['hour'] = df['datetime'].dt.hour
    df['date_str'] = df['datetime'].dt.strftime('%Y-%m-%d')
    
    print("🌪️ ENHANCED KATABATIC WIND ANALYSIS")
    print("=" * 80)
    print("Analyzing hourly patterns, temperature gradients, and wind signatures")
    
    # Focus on good wind days
    good_days = ['2025-06-29', '2025-07-02']
    
    for day in good_days:
        print(f"\n📅 {day} - HOURLY PATTERN ANALYSIS")
        print("-" * 60)
        
        day_data = df[df['date_str'] == day].copy()
        
        if len(day_data) == 0:
            print(f"❌ No data for {day}")
            continue
        
        # Separate locations
        morrison_data = day_data[day_data['location_key'] == 'morrison'].sort_values('hour')
        evergreen_data = day_data[day_data['location_key'] == 'evergreen'].sort_values('hour')
        
        if len(morrison_data) == 0 or len(evergreen_data) == 0:
            print("❌ Missing data for one or both locations")
            continue
        
        print(f"\n🕐 HOURLY BREAKDOWN:")
        print("Hour | Morrison T°C | Evergreen T°C | ΔT(E-M) | Press Δ | Wind M | Wind E | Cloud%")
        print("-" * 85)
        
        katabatic_hours = []
        strong_signals = []
        
        for hour in range(24):
            m_hour = morrison_data[morrison_data['hour'] == hour]
            e_hour = evergreen_data[evergreen_data['hour'] == hour]
            
            if len(m_hour) > 0 and len(e_hour) > 0:
                m_temp = m_hour['temp_c'].iloc[0]
                e_temp = e_hour['temp_c'].iloc[0]
                temp_diff = e_temp - m_temp
                press_diff = m_hour['pressure_mb'].iloc[0] - e_hour['pressure_mb'].iloc[0]
                m_wind = m_hour['windspeed_kph'].iloc[0]
                e_wind = e_hour['windspeed_kph'].iloc[0]
                cloud_avg = (m_hour['cloudcover'].iloc[0] + e_hour['cloudcover'].iloc[0]) / 2
                
                # Katabatic signature detection
                is_katabatic_hour = False
                signal_strength = 0
                
                # Check for katabatic conditions (typically strongest 9PM-6AM)
                if 21 <= hour or hour <= 6:  # Night/early morning
                    if temp_diff < -1.0:  # Evergreen cooler (temperature inversion)
                        signal_strength += 2
                        is_katabatic_hour = True
                    if press_diff > 0.5:  # Morrison higher pressure
                        signal_strength += 2
                    if cloud_avg < 20:  # Clear skies
                        signal_strength += 1
                    if m_wind > 8 or e_wind > 8:  # Wind activity
                        signal_strength += 1
                
                status = ""
                if signal_strength >= 4:
                    status = "🌪️ STRONG"
                    strong_signals.append(hour)
                elif signal_strength >= 2:
                    status = "🟡 MODERATE"
                elif is_katabatic_hour:
                    status = "🔍 WEAK"
                    
                if is_katabatic_hour:
                    katabatic_hours.append(hour)
                
                print(f"{hour:2d}:00| {m_temp:8.1f} | {e_temp:9.1f} | {temp_diff:7.1f} | {press_diff:7.2f} | {m_wind:6.1f} | {e_wind:6.1f} | {cloud_avg:6.1f} {status}")
        
        # Daily summary
        print(f"\n📊 DAILY KATABATIC ANALYSIS:")
        
        # Overall conditions
        daily_cloud_avg = day_data['cloudcover'].mean()
        daily_humidity_avg = day_data['humidity'].mean()
        nighttime_data = day_data[(day_data['hour'] >= 21) | (day_data['hour'] <= 6)]
        
        if len(nighttime_data) > 0:
            night_temp_range = nighttime_data['temp_c'].max() - nighttime_data['temp_c'].min()
            
        # Calculate katabatic strength score
        katabatic_score = 0
        max_score = 6
        
        # Clear skies (0-2 points)
        if daily_cloud_avg < 10:
            katabatic_score += 2
            print(f"  ✅ Excellent clear skies: {daily_cloud_avg:.1f}% clouds (+2 pts)")
        elif daily_cloud_avg < 25:
            katabatic_score += 1
            print(f"  🟡 Good clear skies: {daily_cloud_avg:.1f}% clouds (+1 pt)")
        else:
            print(f"  ❌ Too cloudy: {daily_cloud_avg:.1f}% clouds (0 pts)")
        
        # Low humidity (0-1 points)
        if daily_humidity_avg < 35:
            katabatic_score += 1
            print(f"  ✅ Dry conditions: {daily_humidity_avg:.1f}% humidity (+1 pt)")
        else:
            print(f"  🟡 Moderate humidity: {daily_humidity_avg:.1f}% humidity (0 pts)")
        
        # Strong cooling (0-2 points)
        if len(nighttime_data) > 0:
            if night_temp_range > 8:
                katabatic_score += 2
                print(f"  ✅ Strong cooling: {night_temp_range:.1f}°C range (+2 pts)")
            elif night_temp_range > 5:
                katabatic_score += 1
                print(f"  🟡 Moderate cooling: {night_temp_range:.1f}°C range (+1 pt)")
            else:
                print(f"  ❌ Weak cooling: {night_temp_range:.1f}°C range (0 pts)")
        
        # Katabatic activity (0-1 points)
        if len(strong_signals) >= 3:
            katabatic_score += 1
            print(f"  ✅ Strong katabatic activity: {len(strong_signals)} hours (+1 pt)")
        elif len(katabatic_hours) >= 4:
            print(f"  🟡 Moderate katabatic activity: {len(katabatic_hours)} hours (0 pts)")
        else:
            print(f"  ❌ Weak katabatic activity: {len(katabatic_hours)} hours (0 pts)")
        
        # Final score
        percentage = (katabatic_score / max_score) * 100
        print(f"\n🎯 KATABATIC STRENGTH SCORE: {katabatic_score}/{max_score} ({percentage:.0f}%)")
        
        if percentage >= 80:
            print(f"   🌪️ EXCELLENT katabatic conditions!")
        elif percentage >= 60:
            print(f"   🟡 GOOD katabatic conditions")
        elif percentage >= 40:
            print(f"   ⚠️  MODERATE katabatic conditions")
        else:
            print(f"   ❌ POOR katabatic conditions")
        
        print(f"   Active katabatic hours: {len(katabatic_hours)} ({', '.join([f'{h}:00' for h in sorted(katabatic_hours)])})")
        print(f"   Strong signal hours: {len(strong_signals)} ({', '.join([f'{h}:00' for h in sorted(strong_signals)])})")

def analyze_wind_direction_patterns():
    """Analyze wind direction patterns for katabatic signatures"""
    
    conn = sqlite3.connect(DATABASE_PATH)
    
    query = """
    SELECT 
        location_key,
        datetime,
        winddir,
        windspeed_kph,
        temp_c
    FROM weather_data 
    WHERE datetime BETWEEN '2025-06-29' AND '2025-07-02T23:59:59'
    AND location_key = 'morrison'
    ORDER BY datetime
    """
    
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    df['datetime'] = pd.to_datetime(df['datetime'])
    df['hour'] = df['datetime'].dt.hour
    df['date_str'] = df['datetime'].dt.strftime('%Y-%m-%d')
    
    print(f"\n🧭 WIND DIRECTION ANALYSIS")
    print("=" * 50)
    print("Looking for katabatic wind direction signatures...")
    
    for day in ['2025-06-29', '2025-07-02']:
        day_data = df[df['date_str'] == day]
        
        if len(day_data) == 0:
            continue
            
        print(f"\n📅 {day} Wind Direction Pattern:")
        
        # Look for direction shifts typical of katabatic flow
        evening_wind = day_data[day_data['hour'].isin([18, 19, 20])]['winddir'].mean()
        night_wind = day_data[day_data['hour'].isin([21, 22, 23, 0, 1, 2])]['winddir'].mean()
        morning_wind = day_data[day_data['hour'].isin([3, 4, 5, 6])]['winddir'].mean()
        
        print(f"  Evening (6-8PM): {evening_wind:.0f}°")
        print(f"  Night (9PM-2AM): {night_wind:.0f}°") 
        print(f"  Early Morning (3-6AM): {morning_wind:.0f}°")
        
        # Interpret directions (Morrison is east of mountains)
        # Katabatic should be westerly (240-300°) flowing from mountains toward plains
        def interpret_direction(deg):
            if 315 <= deg or deg < 45:
                return "North"
            elif 45 <= deg < 135:
                return "East"
            elif 135 <= deg < 225:
                return "South"
            elif 225 <= deg < 315:
                return "West"
        
        print(f"  Night flow pattern: {interpret_direction(night_wind)} ({night_wind:.0f}°)")
        
        if 240 <= night_wind <= 300:
            print(f"  ✅ KATABATIC SIGNATURE: Westerly nighttime flow from mountains!")
        elif 200 <= night_wind <= 240 or 300 <= night_wind <= 360:
            print(f"  🟡 Possible katabatic: {interpret_direction(night_wind)}erly flow")
        else:
            print(f"  ❌ Non-katabatic: {interpret_direction(night_wind)}erly flow")

if __name__ == "__main__":
    analyze_hourly_katabatic_patterns()
    analyze_wind_direction_patterns()
