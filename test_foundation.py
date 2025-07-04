#!/usr/bin/env python3
"""
Quick test script to validate the foundation components
Tests configuration, database, and basic functionality
"""
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test that all modules can be imported"""
    print("Testing imports...")
    
    try:
        import config
        print("✅ Config module imported")
        
        from database import WindDatabase
        print("✅ Database module imported")
        
        from timezone_utils import get_morrison_now
        print("✅ Timezone utils imported")
        
        from analyzer import KatabticAnalyzer
        print("✅ Analyzer module imported")
        
        from data_collector import EcowittCollector
        print("✅ Data collector imported")
        
        return True
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False

def test_database():
    """Test database initialization"""
    print("\nTesting database...")
    
    try:
        from database import WindDatabase
        
        # Use a test database path
        test_db_path = "./data/test_wind_data.db"
        db = WindDatabase(test_db_path)
        
        # Test data summary (should work even with empty database)
        summary = db.get_data_summary()
        print(f"✅ Database initialized and summary generated: {summary['total_records']} records")
        
        # Clean up test database
        if os.path.exists(test_db_path):
            os.remove(test_db_path)
        
        return True
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False

def test_timezone_utils():
    """Test timezone utilities"""
    print("\nTesting timezone utilities...")
    
    try:
        from timezone_utils import get_morrison_now, get_date_string, is_morning_hours
        
        now = get_morrison_now()
        date_str = get_date_string(now)
        is_morning = is_morning_hours(now)
        
        print(f"✅ Morrison time: {now}")
        print(f"✅ Date string: {date_str}")
        print(f"✅ Is morning hours: {is_morning}")
        
        return True
    except Exception as e:
        print(f"❌ Timezone utils error: {e}")
        return False

def test_configuration():
    """Test configuration loading"""
    print("\nTesting configuration...")
    
    try:
        from config import ANALYSIS_CONFIG, DISPLAY_CONFIG, ECOWITT_CONFIG
        
        print(f"✅ Katabatic threshold: {ANALYSIS_CONFIG['katabatic_threshold_mph']} mph")
        print(f"✅ Morning hours: {ANALYSIS_CONFIG['morning_start_hour']}-{ANALYSIS_CONFIG['morning_end_hour']}")
        print(f"✅ Chart height: {DISPLAY_CONFIG['chart_height']}")
        
        # Check if API config is loaded (won't validate credentials)
        print(f"✅ API base URL: {ECOWITT_CONFIG['base_url']}")
        
        return True
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False

def main():
    """Run all tests"""
    print("🌪️ Katabatic Wind Analyzer - Foundation Test")
    print("=" * 50)
    
    tests = [
        test_imports,
        test_configuration,
        test_timezone_utils,
        test_database
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 50)
    print(f"Tests passed: {passed}/{total}")
    
    if passed == total:
        print("🎉 All foundation tests passed!")
        print("\nNext steps:")
        print("1. Copy .env.example to .env and add your API credentials")
        print("2. Run the dashboard: streamlit run app.py")
        print("3. Test data collection with your API credentials")
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
