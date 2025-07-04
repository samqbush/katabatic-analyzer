#!/usr/bin/env python3
"""
Analyze weather patterns for katabatic wind events on good wind days
Based on research: clear skies, pressure gradients, wind direction shifts, temperature inversions
"""

import sqlite3
import pandas as pd
from datetime import datetime
import os
from config import DATABASE_PATH

def analyze_katabatic_conditions():
    """Analyze weather conditions for katabatic wind patterns"""
    
    # Connect to database
    conn = sqlite3.connect(DATABASE_PATH)
    
    # Query weather data for our period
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
        cloudcover,
        solarradiation,
        conditions
    FROM weather_data 
    WHERE datetime BETWEEN '2025-06-25' AND '2025-07-05T23:59:59'
    ORDER BY datetime, location_key
    """
    
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    # Convert datetime
    df['datetime'] = pd.to_datetime(df['datetime'])
    df['date'] = df['datetime'].dt.date
    df['hour'] = df['datetime'].dt.hour
    
    print("🌪️ KATABATIC WIND ANALYSIS - Good Wind Days: June 29 & July 2")
    print("=" * 80)
    
    # Focus on the specific good wind days
    good_days = ['2025-06-29', '2025-07-02']
    
    for day in good_days:
        print(f"\n📅 {day} - DETAILED ANALYSIS")
        print("-" * 50)
        
        day_data = df[df['datetime'].dt.strftime('%Y-%m-%d') == day]
        
        if len(day_data) == 0:
            print(f"❌ No data available for {day}")
            continue
            
        # Analyze by location
        for location in ['morrison', 'evergreen']:
            loc_data = day_data[day_data['location_key'] == location]
            
            if len(loc_data) == 0:
                continue
                
            print(f"\n🏔️ {location.upper()} ({loc_data.iloc[0]['location_name']}):")
            
            # Key katabatic indicators
            min_temp = loc_data['temp_c'].min()
            max_temp = loc_data['temp_c'].max()
            avg_humidity = loc_data['humidity'].mean()
            avg_pressure = loc_data['pressure_mb'].mean()
            avg_wind_speed = loc_data['windspeed_kph'].mean()
            max_wind_speed = loc_data['windspeed_kph'].max()
            avg_wind_dir = loc_data['winddir'].mean()
            avg_cloud_cover = loc_data['cloudcover'].mean()
            
            print(f"  Temperature Range: {min_temp:.1f}°C - {max_temp:.1f}°C (ΔT: {max_temp-min_temp:.1f}°C)")
            print(f"  Humidity: {avg_humidity:.1f}% (lower = clearer skies)")
            print(f"  Pressure: {avg_pressure:.1f} mb")
            print(f"  Wind: {avg_wind_speed:.1f} km/h avg, {max_wind_speed:.1f} km/h max")
            print(f"  Wind Direction: {avg_wind_dir:.0f}° (270°=W, 360°/0°=N)")
            print(f"  Cloud Cover: {avg_cloud_cover:.1f}% (lower = clearer)")
            
            # Check for clear sky conditions (key for katabatic flow)
            if avg_cloud_cover < 20:
                print(f"  ✅ CLEAR SKY CONDITIONS: {avg_cloud_cover:.1f}% clouds")
            else:
                print(f"  ⚠️  Cloudy conditions: {avg_cloud_cover:.1f}% clouds")
                
            # Check for low humidity (indicates clear, dry air)
            if avg_humidity < 40:
                print(f"  ✅ DRY CONDITIONS: {avg_humidity:.1f}% humidity")
            elif avg_humidity < 60:
                print(f"  🟡 Moderate humidity: {avg_humidity:.1f}%")
            else:
                print(f"  ⚠️  High humidity: {avg_humidity:.1f}%")
                
            # Look at nighttime cooling (katabatic winds strongest at night/early morning)
            night_data = loc_data[(loc_data['hour'] >= 21) | (loc_data['hour'] <= 6)]
            if len(night_data) > 0:
                night_temp_drop = night_data['temp_c'].max() - night_data['temp_c'].min()
                print(f"  Nighttime cooling: {night_temp_drop:.1f}°C")
                if night_temp_drop > 5:
                    print(f"  ✅ STRONG RADIATIVE COOLING: {night_temp_drop:.1f}°C drop")
                
        # Compare pressure between locations (pressure gradient drives katabatic flow)
        morrison_data = day_data[day_data['location_key'] == 'morrison']
        evergreen_data = day_data[day_data['location_key'] == 'evergreen']
        
        if len(morrison_data) > 0 and len(evergreen_data) > 0:
            # Average pressure difference (Evergreen is 1,545 ft higher)
            pressure_diff = morrison_data['pressure_mb'].mean() - evergreen_data['pressure_mb'].mean()
            temp_diff = evergreen_data['temp_c'].mean() - morrison_data['temp_c'].mean()
            
            print(f"\n🏔️ ELEVATION GRADIENT ANALYSIS:")
            print(f"  Pressure difference (Morrison - Evergreen): {pressure_diff:.2f} mb")
            print(f"  Temperature difference (Evergreen - Morrison): {temp_diff:.1f}°C")
            
            if pressure_diff > 1.0:
                print(f"  ✅ STRONG PRESSURE GRADIENT: {pressure_diff:.2f} mb (drives downslope flow)")
            elif pressure_diff > 0.5:
                print(f"  🟡 Moderate pressure gradient: {pressure_diff:.2f} mb")
            else:
                print(f"  ⚠️  Weak pressure gradient: {pressure_diff:.2f} mb")
                
            if temp_diff < -2:
                print(f"  ✅ TEMPERATURE INVERSION: Evergreen {abs(temp_diff):.1f}°C cooler (promotes katabatic flow)")
            elif temp_diff < 0:
                print(f"  🟡 Slight inversion: Evergreen {abs(temp_diff):.1f}°C cooler")
            else:
                print(f"  ⚠️  No inversion: Evergreen {temp_diff:.1f}°C warmer")

    # Summary analysis
    print(f"\n🎯 KATABATIC WIND SUMMARY")
    print("=" * 50)
    print("Key indicators for strong katabatic winds:")
    print("✅ Clear skies (< 20% cloud cover)")
    print("✅ Low humidity (< 40%)")  
    print("✅ Strong radiative cooling (> 5°C nighttime drop)")
    print("✅ Pressure gradient (Morrison > Evergreen)")
    print("✅ Temperature inversion (Evergreen cooler)")
    print("✅ Wind direction shifts (westerly → northerly)")
    
    print(f"\nBased on ASCOT research, your good wind days likely had:")
    print("- Clear sky radiative cooling creating temperature inversions")
    print("- Pressure gradients driving air down from Evergreen (7,220 ft) to Morrison (5,675 ft)")  
    print("- This creates the katabatic (downslope) winds you experienced!")

if __name__ == "__main__":
    analyze_katabatic_conditions()
