#!/usr/bin/env python3
"""
Enhanced katabatic analysis with scoring system for validation
"""

import sqlite3
from config import DATABASE_PATH

def analyze_katabatic_with_scoring():
    """Analyze katabatic conditions with a scoring system for validation"""
    
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    print("🌪️ ENHANCED KATABATIC ANALYSIS WITH SCORING")
    print("=" * 80)
    
    good_days = ['2025-06-29', '2025-07-02']
    
    for day in good_days:
        print(f"\n📅 {day} - DETAILED HOURLY ANALYSIS")
        print("-" * 60)
        
        # Get hourly data for both locations
        cursor.execute("""
            SELECT 
                location_key, 
                strftime('%H', datetime) as hour,
                temp_c, 
                humidity, 
                pressure_mb, 
                windspeed_kph, 
                winddir, 
                cloudcover,
                solarradiation
            FROM weather_data 
            WHERE date(datetime) = ?
            ORDER BY datetime
        """, (day,))
        
        data = cursor.fetchall()
        
        if not data:
            print(f"❌ No data for {day}")
            continue
        
        # Organize data by hour and location
        hourly_data = {}
        for row in data:
            location, hour, temp, humidity, pressure, wind_speed, wind_dir, cloud, solar = row
            hour = int(hour)
            
            if hour not in hourly_data:
                hourly_data[hour] = {}
            
            hourly_data[hour][location] = {
                'temp': temp,
                'humidity': humidity, 
                'pressure': pressure,
                'wind_speed': wind_speed,
                'wind_dir': wind_dir,
                'cloud': cloud,
                'solar': solar
            }
        
        # Analyze each hour for katabatic conditions
        print("\n🕐 HOURLY KATABATIC INDICATORS:")
        print("Hour | M_Temp | E_Temp | Temp_Δ | Press_Δ | M_Wind | Cloud% | Score | Status")
        print("-" * 85)
        
        daily_scores = []
        katabatic_hours = []
        
        for hour in sorted(hourly_data.keys()):
            if 'morrison' not in hourly_data[hour] or 'evergreen' not in hourly_data[hour]:
                continue
                
            m_data = hourly_data[hour]['morrison']
            e_data = hourly_data[hour]['evergreen']
            
            # Calculate key metrics
            temp_diff = e_data['temp'] - m_data['temp']  # Negative = inversion
            press_diff = m_data['pressure'] - e_data['pressure']  # Positive = gradient from high to low
            avg_cloud = (m_data['cloud'] + e_data['cloud']) / 2
            m_wind = m_data['wind_speed']
            
            # Katabatic scoring (0-10 scale)
            score = 0
            reasons = []
            
            # 1. Temperature inversion (0-3 points)
            if temp_diff < -2.0:
                score += 3
                reasons.append("Strong inversion")
            elif temp_diff < -0.5:
                score += 2
                reasons.append("Moderate inversion") 
            elif temp_diff < 0:
                score += 1
                reasons.append("Weak inversion")
            
            # 2. Pressure gradient (0-2 points)
            if press_diff > 1.0:
                score += 2
                reasons.append("Strong pressure gradient")
            elif press_diff > 0.3:
                score += 1
                reasons.append("Moderate pressure gradient")
            
            # 3. Clear skies (0-2 points)
            if avg_cloud < 15:
                score += 2
                reasons.append("Clear skies")
            elif avg_cloud < 30:
                score += 1
                reasons.append("Mostly clear")
            
            # 4. Nighttime hours (0-2 points) - katabatic strongest at night
            if 21 <= hour or hour <= 5:
                score += 2
                reasons.append("Nighttime")
            elif 6 <= hour <= 8 or 18 <= hour <= 20:
                score += 1
                reasons.append("Transition hours")
            
            # 5. Wind activity (0-1 point)
            if m_wind > 8:
                score += 1
                reasons.append("Active winds")
            
            daily_scores.append(score)
            
            # Determine status
            if score >= 7:
                status = "🌪️ STRONG"
                katabatic_hours.append(hour)
            elif score >= 5:
                status = "🟡 MODERATE" 
                katabatic_hours.append(hour)
            elif score >= 3:
                status = "🔍 WEAK"
            else:
                status = "❌ NONE"
            
            print(f"{hour:2d}:00 | {m_data['temp']:6.1f} | {e_data['temp']:6.1f} | {temp_diff:6.1f} | {press_diff:7.2f} | {m_wind:6.1f} | {avg_cloud:6.1f} | {score:5.0f} | {status}")
        
        # Daily summary
        if daily_scores:
            avg_score = sum(daily_scores) / len(daily_scores)
            max_score = max(daily_scores)
            
            print(f"\n📊 DAILY KATABATIC SUMMARY:")
            print(f"  Average hourly score: {avg_score:.1f}/10")
            print(f"  Peak score: {max_score}/10")
            print(f"  Katabatic hours detected: {len(katabatic_hours)}")
            print(f"  Active hours: {', '.join([f'{h}:00' for h in sorted(katabatic_hours)])}")
            
            # Overall daily rating
            if avg_score >= 6:
                rating = "🌪️ EXCELLENT"
            elif avg_score >= 4:
                rating = "🟡 GOOD"
            elif avg_score >= 2:
                rating = "⚠️ MODERATE"
            else:
                rating = "❌ POOR"
            
            print(f"  Overall katabatic potential: {rating}")
            
            # Wind direction analysis for this day
            print(f"\n🧭 WIND DIRECTION ANALYSIS:")
            
            # Get wind directions for key periods
            cursor.execute("""
                SELECT strftime('%H', datetime) as hour, winddir, windspeed_kph
                FROM weather_data 
                WHERE date(datetime) = ? AND location_key = 'morrison'
                AND cast(strftime('%H', datetime) as integer) IN (20, 21, 22, 23, 0, 1, 2, 3, 4, 5)
                ORDER BY datetime
            """, (day,))
            
            night_winds = cursor.fetchall()
            
            if night_winds:
                directions = [float(row[1]) for row in night_winds if row[1] is not None]
                speeds = [float(row[2]) for row in night_winds if row[2] is not None]
                
                if directions:
                    avg_direction = sum(directions) / len(directions)
                    avg_speed = sum(speeds) / len(speeds) if speeds else 0
                    
                    def direction_name(deg):
                        if 337.5 <= deg or deg < 22.5:
                            return "North"
                        elif 22.5 <= deg < 67.5:
                            return "Northeast" 
                        elif 67.5 <= deg < 112.5:
                            return "East"
                        elif 112.5 <= deg < 157.5:
                            return "Southeast"
                        elif 157.5 <= deg < 202.5:
                            return "South"
                        elif 202.5 <= deg < 247.5:
                            return "Southwest"
                        elif 247.5 <= deg < 292.5:
                            return "West"
                        else:
                            return "Northwest"
                    
                    print(f"  Nighttime average direction: {avg_direction:.0f}° ({direction_name(avg_direction)})")
                    print(f"  Nighttime average speed: {avg_speed:.1f} km/h")
                    
                    # Katabatic winds from Morrison should be westerly (from mountains)
                    if 225 <= avg_direction <= 315:
                        print(f"  ✅ KATABATIC SIGNATURE: {direction_name(avg_direction)}erly flow from mountains")
                    elif 180 <= avg_direction <= 225 or 315 <= avg_direction <= 360:
                        print(f"  🟡 Possible katabatic influence: {direction_name(avg_direction)}erly")
                    else:
                        print(f"  ❌ Non-katabatic pattern: {direction_name(avg_direction)}erly flow")
    
    conn.close()
    
    print(f"\n🎯 VALIDATION FRAMEWORK")
    print("=" * 50)
    print("Use this scoring system to validate future days:")
    print("• Score 7-10: Strong katabatic conditions expected")
    print("• Score 5-6: Moderate katabatic conditions")  
    print("• Score 3-4: Weak katabatic potential")
    print("• Score 0-2: Poor katabatic conditions")
    print("\nKey factors:")
    print("1. Temperature inversion (Evergreen cooler than Morrison)")
    print("2. Pressure gradient (Morrison higher pressure)")
    print("3. Clear skies (< 15% cloud cover)")
    print("4. Nighttime hours (9PM - 5AM strongest)")
    print("5. Westerly wind direction at Morrison")

if __name__ == "__main__":
    analyze_katabatic_with_scoring()
