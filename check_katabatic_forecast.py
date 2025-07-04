#!/usr/bin/env python3
"""
Check current katabatic conditions and timing predictions
"""

from weather_analysis_summary import get_dashboard_summary
from datetime import datetime
import json

def check_current_katabatic_forecast():
    # Get current analysis
    summary = get_dashboard_summary()
    katabatic = summary.get('katabatic_analysis', {})

    print('🌪️ CURRENT KATABATIC WIND ANALYSIS')
    print('=' * 50)
    print(f'Time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    print(f'Score: {katabatic.get("score", 0)}/10 ({katabatic.get("percentage", 0)}%)')
    print(f'Status: {katabatic.get("status", "Unknown")}')
    print(f'Wind Direction: {katabatic.get("wind_direction", 0):.0f}°')
    print(f'Katabatic Direction?: {"✅ YES" if katabatic.get("is_katabatic_direction") else "❌ NO"}')

    print('\nActive Factors:')
    for factor in katabatic.get('factors', []):
        print(f'  ✅ {factor}')

    print('\n🕐 TIMING PREDICTION:')
    current_hour = datetime.now().hour
    
    if current_hour >= 18:  # After 6 PM
        print('Tonight (July 4-5):')
        print('  • 9PM-11PM: Katabatic flow building')
        print('  • 11PM-3AM: PEAK katabatic winds expected')
        print('  • 3AM-6AM: Strong continued flow')
        print('  • 6AM-8AM: Gradual weakening')
    else:
        print('Today/Tonight:')
        print('  • Evening: Katabatic flow will build after sunset')
        print('  • Tonight 11PM-3AM: PEAK expected')
        print('  • Tomorrow 3AM-6AM: Strong continued flow')

    recent = summary.get('recent_conditions', {})
    morrison = recent.get('morrison', {})
    evergreen = recent.get('evergreen', {})

    if morrison and evergreen:
        temp_diff = evergreen.get('avg_temp_c', 0) - morrison.get('avg_temp_c', 0)
        press_diff = morrison.get('avg_pressure_mb', 0) - evergreen.get('avg_pressure_mb', 0)
        
        print('\n🌡️ CURRENT CONDITIONS:')
        print(f'Temperature inversion: {temp_diff:.1f}°C (Evergreen cooler)')
        print(f'Pressure gradient: {press_diff:.1f} mb (Morrison higher)')
        print(f'Morrison wind: {morrison.get("avg_wind_kph", 0):.1f} km/h')
        print(f'Cloud cover: {morrison.get("avg_cloud_cover", 0):.0f}%')
        
        print('\n🎯 PREDICTION CONFIDENCE:')
        score = katabatic.get("score", 0)
        if score >= 7:
            print('✅ HIGH CONFIDENCE: Excellent katabatic conditions!')
            print('   Expect strong downslope winds tonight and tomorrow morning')
        elif score >= 5:
            print('🟡 MODERATE CONFIDENCE: Good katabatic potential')
            print('   Some downslope winds likely')
        else:
            print('❌ LOW CONFIDENCE: Poor katabatic conditions')
            
        # Wind direction analysis
        wind_dir = katabatic.get("wind_direction", 0)
        if 225 <= wind_dir <= 315:
            print(f'✅ Perfect wind direction: {wind_dir:.0f}° (Westerly downslope)')
        elif 180 <= wind_dir <= 225 or 315 <= wind_dir <= 360:
            print(f'🟡 Partial katabatic: {wind_dir:.0f}° (Some downslope component)')
        else:
            print(f'❌ Non-katabatic direction: {wind_dir:.0f}°')

if __name__ == "__main__":
    check_current_katabatic_forecast()
