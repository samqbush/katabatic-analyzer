#!/usr/bin/env python3
"""
Test script to validate API connectivity with real credentials
Run this after setting up your .env file
"""
import sys
import os
from datetime import timedelta

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_api_credentials():
    """Test API credentials and connection"""
    print("🌐 Testing Ecowitt API Connection")
    print("=" * 40)
    
    try:
        from config import validate_config, ECOWITT_CONFIG
        from data_collector import EcowittCollector
        from timezone_utils import get_morrison_now, get_date_string
        
        # Validate configuration
        print("🔧 Validating configuration...")
        validate_config()
        print("✅ Configuration valid")
        
        # Show configuration (without sensitive data)
        print(f"📡 API URL: {ECOWITT_CONFIG['base_url']}")
        print(f"🔌 Device MAC: {ECOWITT_CONFIG['device_mac']}")
        print(f"⏱️  Cycle Type: {ECOWITT_CONFIG['cycle_type']}")
        
        # Test API URL building
        print("\n🔗 Testing API URL construction...")
        collector = EcowittCollector()
        test_url = collector._build_api_url("2025-07-04 00:00:00", "2025-07-04 01:00:00")
        print("✅ API URL construction successful")
        
        # Test actual API call
        print("\n📞 Testing actual API call...")
        yesterday = get_date_string(get_morrison_now() - timedelta(days=1))
        print(f"📅 Collecting data for: {yesterday}")
        
        records = collector.collect_single_date(yesterday)
        
        if records:
            print(f"✅ Successfully retrieved {len(records)} records")
            
            # Show sample data
            print("\n📊 Sample data:")
            sample = records[0]
            for key, value in sample.items():
                if key not in ['datetime_utc', 'datetime_local']:
                    print(f"   {key}: {value}")
            
            # Test database insertion
            print("\n💾 Testing database insertion...")
            from database import WindDatabase
            db = WindDatabase()
            inserted = db.insert_wind_data(records)
            print(f"✅ Inserted {inserted} records into database")
            
            # Verify katabatic detection
            summary = db.get_data_summary(days=1)
            if summary['katabatic_events'] > 0:
                print(f"🌪️  Detected {summary['katabatic_events']} katabatic events!")
            else:
                print("📈 No katabatic events detected (wind speed < 15mph during 6-8am)")
            
            return True
        else:
            print("⚠️  No records retrieved. Possible causes:")
            print("   - Device was offline yesterday")
            print("   - API returned no data for this device")
            print("   - Date range outside available data")
            return False
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        print("\n🔍 Troubleshooting:")
        print("   - Check your .env file exists and has correct credentials")
        print("   - Verify your device MAC address format (FF:FF:FF:FF:FF:FF)")
        print("   - Ensure your device was online and reporting yesterday")
        print("   - Check your internet connection")
        return False

def main():
    """Main test function"""
    print("🌪️ Katabatic Wind Analyzer - API Connection Test")
    print("=" * 50)
    
    # Check if .env file exists
    if not os.path.exists('.env'):
        print("❌ .env file not found")
        print("💡 Run 'python setup.py' to create it")
        return 1
    
    if test_api_credentials():
        print("\n" + "=" * 50)
        print("🎉 API connection test successful!")
        print("\n🚀 Ready to use the dashboard:")
        print("   streamlit run app.py")
        return 0
    else:
        print("\n" + "=" * 50)
        print("❌ API connection test failed")
        print("Please check the troubleshooting steps above")
        return 1

if __name__ == "__main__":
    sys.exit(main())
