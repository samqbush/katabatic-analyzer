#!/usr/bin/env python3
"""
Database reset script for testing and troubleshooting
Use this if you need to recreate the database with updated schema
"""
import os
import sys
from pathlib import Path

def reset_database():
    """Reset the database by removing it and letting it be recreated"""
    db_path = Path("./data/wind_data.db")
    
    if db_path.exists():
        print(f"🗑️  Removing existing database: {db_path}")
        os.remove(db_path)
        print("✅ Database removed")
    else:
        print("ℹ️  No existing database found")
    
    # Test database recreation
    try:
        from database import WindDatabase
        print("🔧 Creating new database with updated schema...")
        db = WindDatabase()
        summary = db.get_data_summary()
        print(f"✅ New database created successfully")
        print(f"📊 Records: {summary['total_records']}")
        return True
    except Exception as e:
        print(f"❌ Error creating database: {e}")
        return False

def main():
    """Main function"""
    print("🌪️ Katabatic Wind Analyzer - Database Reset")
    print("=" * 50)
    
    # Confirm with user
    response = input("This will delete all collected wind data. Continue? (y/N): ").lower()
    if response != 'y':
        print("Operation cancelled")
        return 0
    
    if reset_database():
        print("\n✅ Database reset complete!")
        print("You can now run the dashboard again: streamlit run app.py")
        return 0
    else:
        print("\n❌ Database reset failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())
