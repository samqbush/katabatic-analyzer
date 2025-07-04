"""
Unit tests for analyzer module
"""
import pytest
import pandas as pd
from datetime import datetime, timedelta

from analyzer import KatabticAnalyzer
from database import WindDatabase
from timezone_utils import get_morrison_now, get_date_string

class TestKatabticAnalyzer:
    """Test cases for KatabticAnalyzer class"""
    
    @pytest.fixture
    def mock_database(self):
        """Create a mock database for testing"""
        # This would typically use a mock or test database
        # For now, return None and handle in analyzer
        return None
    
    @pytest.fixture
    def analyzer(self, mock_database):
        """Create analyzer instance for testing"""
        return KatabticAnalyzer(mock_database)
    
    def test_analyzer_initialization(self, analyzer):
        """Test that analyzer initializes correctly"""
        assert analyzer.threshold_mph == 15
        assert analyzer.morning_start == 6
        assert analyzer.morning_end == 8
    
    def test_categorize_event_strength(self, analyzer):
        """Test event strength categorization"""
        wind_speeds = pd.Series([16, 25, 35, 45])
        strengths = analyzer._categorize_event_strength(wind_speeds)
        
        assert strengths.iloc[0] == 'Moderate'  # 16 mph
        assert strengths.iloc[1] == 'Strong'    # 25 mph
        assert strengths.iloc[2] == 'Very Strong'  # 35 mph
        assert strengths.iloc[3] == 'Extreme'   # 45 mph
    
    def test_event_summary_empty_data(self, analyzer):
        """Test event summary with no data"""
        # This would require mocking the database to return empty data
        summary = analyzer.get_event_summary(days=7)
        
        # Should handle empty data gracefully
        assert 'total_events' in summary
        assert 'analysis_period' in summary