#!/usr/bin/env python3
"""
Test script to validate the score breakdown implementation
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from weather_analysis_summary import WeatherAnalysisSummary

def test_score_breakdown():
    """Test the score breakdown functionality"""
    print("🧪 Testing Score Breakdown Implementation")
    print("=" * 50)
    
    try:
        analyzer = WeatherAnalysisSummary()
        summary = analyzer.get_current_analysis_summary()
        
        if 'katabatic_analysis' in summary:
            katabatic = summary['katabatic_analysis']
            score = katabatic.get('score', 0)
            breakdown = katabatic.get('score_breakdown', {})
            
            print(f"📊 Current Score: {score}/10")
            print(f"🔍 Breakdown Available: {'✅ Yes' if breakdown else '❌ No'}")
            
            if breakdown:
                print("\n📋 Component Analysis:")
                total_calculated = 0
                
                for component_key, component_data in breakdown.items():
                    points = component_data.get('points', 0)
                    max_points = component_data.get('max', 1)
                    description = component_data.get('description', '')
                    category = component_data.get('category', component_key)
                    
                    total_calculated += points
                    
                    # Status indicator
                    if points == max_points and points > 0:
                        status = "✅ Full"
                    elif points > 0:
                        status = "🟡 Partial"
                    else:
                        status = "❌ None"
                    
                    print(f"  {status} {category}: {points}/{max_points} - {description}")
                
                print(f"\n🧮 Verification:")
                print(f"  Expected Total: {score}")
                print(f"  Calculated Total: {total_calculated}")
                print(f"  Match: {'✅ Yes' if score == total_calculated else '❌ No'}")
                
                if score == total_calculated:
                    print("\n🎯 Test PASSED: Score breakdown is accurate!")
                    return True
                else:
                    print("\n❌ Test FAILED: Score mismatch!")
                    return False
            else:
                print("❌ No breakdown data available")
                return False
                
        else:
            print("❌ No katabatic analysis available")
            return False
            
    except Exception as e:
        print(f"❌ Test FAILED with error: {e}")
        return False

def test_breakdown_completeness():
    """Test that all scoring components are present"""
    print("\n🔍 Testing Breakdown Completeness")
    print("=" * 35)
    
    expected_components = {
        'temperature_inversion': 3,
        'pressure_gradient': 2,
        'clear_skies': 2,
        'timing': 2,
        'wind_activity': 1
    }
    
    try:
        analyzer = WeatherAnalysisSummary()
        summary = analyzer.get_current_analysis_summary()
        breakdown = summary.get('katabatic_analysis', {}).get('score_breakdown', {})
        
        if not breakdown:
            print("❌ No breakdown available for completeness test")
            return False
        
        missing_components = []
        extra_components = []
        
        # Check for expected components
        for component, expected_max in expected_components.items():
            if component not in breakdown:
                missing_components.append(component)
            else:
                actual_max = breakdown[component].get('max', 0)
                if actual_max != expected_max:
                    print(f"⚠️ {component}: Expected max {expected_max}, got {actual_max}")
        
        # Check for unexpected components
        for component in breakdown.keys():
            if component not in expected_components:
                extra_components.append(component)
        
        # Report results
        if missing_components:
            print(f"❌ Missing components: {', '.join(missing_components)}")
        
        if extra_components:
            print(f"⚠️ Extra components: {', '.join(extra_components)}")
        
        if not missing_components and not extra_components:
            print("✅ All expected components present with correct max values!")
            return True
        else:
            return False
            
    except Exception as e:
        print(f"❌ Completeness test FAILED with error: {e}")
        return False

if __name__ == "__main__":
    print("🔬 Score Breakdown Validation Tests")
    print("===================================")
    
    test1_passed = test_score_breakdown()
    test2_passed = test_breakdown_completeness()
    
    print(f"\n📋 Test Summary:")
    print(f"  Accuracy Test: {'✅ PASSED' if test1_passed else '❌ FAILED'}")
    print(f"  Completeness Test: {'✅ PASSED' if test2_passed else '❌ FAILED'}")
    
    if test1_passed and test2_passed:
        print(f"\n🎉 All tests PASSED! Score breakdown implementation is working correctly.")
        sys.exit(0)
    else:
        print(f"\n❌ Some tests FAILED. Please check the implementation.")
        sys.exit(1)
