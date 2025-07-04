#!/usr/bin/env python3
"""
Setup script for Katabatic Wind Analyzer
Helps configure API credentials and test the system
"""
import os
import sys
import shutil
from pathlib import Path

def setup_environment():
    """Set up the .env file with API credentials"""
    print("🌪️ Katabatic Wind Analyzer - Setup")
    print("=" * 50)
    
    env_file = Path(".env")
    env_example = Path(".env.example")
    
    if env_file.exists():
        print("✅ .env file already exists")
        response = input("Do you want to overwrite it? (y/N): ").lower()
        if response != 'y':
            print("Setup cancelled")
            return False
    
    if not env_example.exists():
        print("❌ .env.example file not found")
        return False
    
    # Copy the example file
    shutil.copy(env_example, env_file)
    print("✅ Created .env file from template")
    
    print("\n📝 You need to edit the .env file with your Ecowitt API credentials")
    print("Get your credentials from: https://www.ecowitt.net/")
    print("\nRequired values:")
    print("- ECOWITT_APPLICATION_KEY")
    print("- ECOWITT_API_KEY") 
    print("- ECOWITT_DEVICE_MAC")
    
    print(f"\nEdit the file: {env_file.absolute()}")
    
    return True

def test_configuration():
    """Test the configuration"""
    print("\n🔧 Testing configuration...")
    
    try:
        from config import validate_config
        validate_config()
        print("✅ Configuration valid")
        return True
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False

def test_database():
    """Test database initialization"""
    print("\n🗄️ Testing database...")
    
    try:
        from database import WindDatabase
        db = WindDatabase()
        summary = db.get_data_summary()
        print(f"✅ Database initialized with {summary['total_records']} records")
        return True
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False

def test_api_connection():
    """Test API connection (requires valid credentials)"""
    print("\n🌐 Testing API connection...")
    
    try:
        from data_collector import EcowittCollector
        collector = EcowittCollector()
        
        # Try to build a URL (this validates config but doesn't make a request)
        url = collector._build_api_url("2025-07-04 00:00:00", "2025-07-04 01:00:00")
        print("✅ API configuration valid")
        
        # Ask if user wants to test actual API call
        response = input("Do you want to test an actual API call? This will use your API quota (y/N): ").lower()
        if response == 'y':
            try:
                from timezone_utils import get_date_string, get_morrison_now
                from datetime import timedelta
                
                yesterday = get_date_string(get_morrison_now() - timedelta(days=1))
                records = collector.collect_single_date(yesterday)
                print(f"✅ API test successful! Retrieved {len(records)} records for {yesterday}")
                
                if records:
                    from database import WindDatabase
                    db = WindDatabase()
                    inserted = db.insert_wind_data(records)
                    print(f"✅ Inserted {inserted} records into database")
                
                return True
            except Exception as e:
                print(f"❌ API call failed: {e}")
                print("Check your API credentials and device MAC address")
                return False
        else:
            print("⏭️ Skipped API call test")
            return True
            
    except Exception as e:
        print(f"❌ API configuration error: {e}")
        return False

def main():
    """Main setup function"""
    print("Setting up Katabatic Wind Analyzer...\n")
    
    # Check if in correct directory
    if not Path("app.py").exists():
        print("❌ Please run this script from the katabatic-analyzer directory")
        return 1
    
    steps = [
        ("Environment Setup", setup_environment),
        ("Configuration Test", test_configuration),
        ("Database Test", test_database),
        ("API Connection Test", test_api_connection)
    ]
    
    for step_name, step_func in steps:
        print(f"\n📋 {step_name}")
        print("-" * 30)
        
        if not step_func():
            print(f"\n❌ Setup failed at: {step_name}")
            return 1
    
    print("\n" + "=" * 50)
    print("🎉 Setup completed successfully!")
    print("\nNext steps:")
    print("1. Run the dashboard: streamlit run app.py")
    print("2. Open http://localhost:8501 in your browser")
    print("3. Use the dashboard to collect and analyze wind data")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
