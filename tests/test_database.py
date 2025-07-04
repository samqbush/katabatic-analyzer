"""
Unit tests for database module
"""
import pytest
import tempfile
import os
from datetime import datetime, timedelta

from database import WindDatabase
from timezone_utils import get_morrison_now, get_date_string

class TestWindDatabase:
    """Test cases for WindDatabase class"""
    
    @pytest.fixture
    def temp_db(self):
        """Create a temporary database for testing"""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        
        db = WindDatabase(db_path)
        yield db
        
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    def test_database_initialization(self, temp_db):
        """Test that database initializes correctly"""
        assert temp_db.db_path is not None
        
        # Test that tables exist
        summary = temp_db.get_data_summary()
        assert 'total_records' in summary
        assert summary['total_records'] == 0
    
    def test_insert_wind_data(self, temp_db):
        """Test inserting wind data records"""
        now = get_morrison_now()
        today = get_date_string(now)
        
        test_records = [
            {
                'datetime_utc': now.astimezone().isoformat(),
                'datetime_local': now.isoformat(),
                'date': today,
                'wind_speed': 18.5,
                'wind_gust': 22.1,
                'wind_direction': 270.0,
                'temperature': 65.0,
                'humidity': 45.0,
                'is_morning_hours': True
            }
        ]
        
        inserted = temp_db.insert_wind_data(test_records)
        assert inserted >= 1
        
        # Verify data was inserted
        summary = temp_db.get_data_summary()
        assert summary['total_records'] >= 1
    
    def test_get_missing_dates(self, temp_db):
        """Test missing date detection"""
        start_date = "2025-07-01"
        end_date = "2025-07-03"
        
        missing = temp_db.get_missing_dates(start_date, end_date)
        assert len(missing) == 3  # All dates should be missing initially
        assert "2025-07-01" in missing
        assert "2025-07-02" in missing
        assert "2025-07-03" in missing
    
    def test_get_wind_data(self, temp_db):
        """Test retrieving wind data"""
        # Should return empty DataFrame for empty database
        df = temp_db.get_wind_data()
        assert len(df) == 0
        
        # Test with date filters
        df = temp_db.get_wind_data(start_date="2025-07-01", end_date="2025-07-03")
        assert len(df) == 0
    
    def test_katabatic_event_detection(self, temp_db):
        """Test that katabatic events are properly flagged during insert"""
        now = get_morrison_now().replace(hour=7, minute=30)  # Morning hours
        today = get_date_string(now)
        
        # High wind speed during morning hours should be flagged as katabatic
        test_records = [
            {
                'datetime_utc': now.astimezone().isoformat(),
                'datetime_local': now.isoformat(),
                'date': today,
                'wind_speed': 20.0,  # Above threshold
                'temperature': 55.0,
                'is_morning_hours': True
            }
        ]
        
        temp_db.insert_wind_data(test_records)
        
        # Check that it was flagged as katabatic event
        df = temp_db.get_wind_data(katabatic_only=True)
        assert len(df) >= 1