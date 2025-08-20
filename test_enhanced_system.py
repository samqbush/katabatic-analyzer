#!/usr/bin/env python3
"""
Test script for enhanced weather analysis features
Validates that all new components work correctly
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from enhanced_weather_analysis import EnhancedWeatherAnalysis
from morning_transition_monitor import MorningTransitionMonitor
from synoptic_detector import SynopticDetector
from dashboard_alert_integration import DashboardAlertIntegration
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_enhanced_weather_analysis():
    """Test enhanced weather analysis"""
    print("\n" + "="*60)
    print("🌟 TESTING ENHANCED WEATHER ANALYSIS")
    print("="*60)
    
    try:
        enhanced = EnhancedWeatherAnalysis()
        results = enhanced.get_enhanced_katabatic_analysis()
        
        if 'error' in results:
            print(f"❌ Error: {results['error']}")
            return False
        
        print("✅ Enhanced Weather Analysis - SUCCESS")
        
        # Display key results
        enhanced_scoring = results.get('enhanced_scoring', {})
        if enhanced_scoring and 'error' not in enhanced_scoring:
            score = enhanced_scoring.get('enhanced_score', 0)
            confidence = enhanced_scoring.get('confidence_level', 'UNKNOWN')
            print(f"   📊 Enhanced Score: {score:.1f}/10 ({confidence} confidence)")
        
        failure_risk = results.get('failure_risk_assessment', {})
        if failure_risk and 'error' not in failure_risk:
            risk_level = failure_risk.get('risk_level', 'unknown')
            print(f"   ⚠️ Failure Risk: {risk_level.upper()}")
        
        return True
        
    except Exception as e:
        print(f"❌ Enhanced Weather Analysis FAILED: {e}")
        return False

def test_morning_monitoring():
    """Test morning transition monitoring"""
    print("\n" + "="*60)
    print("🌅 TESTING MORNING TRANSITION MONITORING")
    print("="*60)
    
    try:
        monitor = MorningTransitionMonitor()
        
        # Test current conditions assessment
        conditions = monitor.assess_current_conditions()
        print(f"✅ Current Conditions Assessment - {conditions.get('status', 'unknown').upper()}")
        
        # Test session outcome prediction
        prediction = monitor.predict_session_outcome()
        outcome = prediction.get('prediction', 'unknown')
        confidence = prediction.get('confidence', 0)
        print(f"✅ Session Prediction - {outcome.upper()} ({confidence:.1%} confidence)")
        
        # Test alert system
        alerts = monitor.get_current_alerts()
        print(f"✅ Alert System - {len(alerts)} current alerts")
        
        return True
        
    except Exception as e:
        print(f"❌ Morning Monitoring FAILED: {e}")
        return False

def test_synoptic_detection():
    """Test synoptic pattern detection""" 
    print("\n" + "="*60)
    print("🌀 TESTING SYNOPTIC PATTERN DETECTION")
    print("="*60)
    
    try:
        detector = SynopticDetector()
        
        # Test synoptic pattern detection
        results = detector.detect_synoptic_patterns(analysis_days=3)
        
        if 'error' in results:
            print(f"❌ Error: {results['error']}")
            return False
        
        print("✅ Synoptic Pattern Detection - SUCCESS")
        
        # Display key results
        patterns = results.get('synoptic_patterns', {})
        classification = patterns.get('pattern_classification', {})
        summary = classification.get('classification_summary', {})
        
        if summary:
            total_days = summary.get('total_days_analyzed', 0)
            katabatic_days = summary.get('katabatic_days', 0)
            synoptic_days = summary.get('synoptic_days', 0)
            print(f"   📊 Analysis: {total_days} days ({katabatic_days} katabatic, {synoptic_days} synoptic)")
        
        # Test current synoptic risk
        current_risk = detector.assess_current_synoptic_risk()
        if 'error' not in current_risk:
            risk_level = current_risk.get('risk_level', 'unknown')
            print(f"   🌀 Current Risk: {risk_level.upper()}")
        
        return True
        
    except Exception as e:
        print(f"❌ Synoptic Detection FAILED: {e}")
        return False

def test_dashboard_integration():
    """Test dashboard integration"""
    print("\n" + "="*60)
    print("📱 TESTING DASHBOARD INTEGRATION")
    print("="*60)
    
    try:
        integration = DashboardAlertIntegration()
        print("✅ Dashboard Integration Initialized")
        
        # Test that all components are accessible
        assert hasattr(integration, 'enhanced_analysis')
        assert hasattr(integration, 'synoptic_detector')
        print("✅ All Components Accessible")
        
        # Test that render methods exist
        render_methods = [
            'render_enhanced_weather_section',
            'render_morning_monitoring_section', 
            'render_pattern_classification_section'
        ]
        
        for method in render_methods:
            assert hasattr(integration, method)
        
        print("✅ All Render Methods Available")
        return True
        
    except Exception as e:
        print(f"❌ Dashboard Integration FAILED: {e}")
        return False

def run_all_tests():
    """Run all tests"""
    print("🚀 STARTING ENHANCED WEATHER ANALYSIS SYSTEM TESTS")
    print("="*60)
    
    test_results = []
    
    # Run individual tests
    test_results.append(("Enhanced Weather Analysis", test_enhanced_weather_analysis()))
    test_results.append(("Morning Monitoring", test_morning_monitoring()))
    test_results.append(("Synoptic Detection", test_synoptic_detection()))
    test_results.append(("Dashboard Integration", test_dashboard_integration()))
    
    # Summary
    print("\n" + "="*60)
    print("📊 TEST RESULTS SUMMARY")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for test_name, result in test_results:
        if result:
            print(f"✅ {test_name}: PASSED")
            passed += 1
        else:
            print(f"❌ {test_name}: FAILED")
            failed += 1
    
    print("\n" + "="*60)
    if failed == 0:
        print(f"🎉 ALL TESTS PASSED! ({passed}/{len(test_results)})")
        print("🌟 Enhanced Weather Analysis System is ready!")
    else:
        print(f"⚠️ {failed}/{len(test_results)} tests failed")
        print("🔧 System needs troubleshooting before deployment")
    
    print("="*60)
    
    return failed == 0

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
