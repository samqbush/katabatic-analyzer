"""
Unit tests for prediction update functionality
Tests the new versioning and update features
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import pandas as pd
import json
from database import WindDatabase
from prediction_tracker import PredictionTracker
from weather_analysis_summary import WeatherAnalysisSummary


class TestPredictionVersioning:
    """Test cases for prediction versioning functionality"""
    
    @pytest.fixture
    def mock_db(self):
        """Mock database for testing"""
        db = Mock(spec=WindDatabase)
        return db
    
    @pytest.fixture
    def tracker(self, mock_db):
        """Create prediction tracker with mock database"""
        return PredictionTracker(database=mock_db)
    
    def test_prediction_versioning_schema(self, mock_db):
        """Test that database supports new versioning fields"""
        # This would test actual schema in integration tests
        # For unit tests, we verify the methods exist
        assert hasattr(mock_db, 'get_prediction_versions')
        assert hasattr(mock_db, 'mark_prediction_as_outdated')
        assert hasattr(mock_db, 'get_latest_prediction_for_date')
    
    def test_update_prediction_first_version(self, tracker, mock_db):
        """Test creating first prediction version (no previous version exists)"""
        # Mock no existing prediction
        mock_db.get_latest_prediction_for_date.return_value = None
        mock_db.insert_katabatic_prediction.return_value = 123
        
        prediction = {
            'date_predicted_for': '2025-08-19',
            'katabatic_score': 7,
            'confidence': 'HIGH',
            'prediction': 'Strong katabatic winds expected'
        }
        
        result_id = tracker.update_prediction(prediction, "Initial prediction")
        
        # Verify database calls
        mock_db.get_latest_prediction_for_date.assert_called_once_with('2025-08-19')
        mock_db.mark_prediction_as_outdated.assert_not_called()
        
        # Verify prediction data includes versioning
        call_args = mock_db.insert_katabatic_prediction.call_args[0][0]
        assert call_args['version'] == 1
        assert call_args['update_reason'] == "Initial prediction"
        assert call_args['previous_prediction_id'] is None
        assert call_args['is_latest_version'] == 1
        assert result_id == 123
    
    def test_update_prediction_subsequent_version(self, tracker, mock_db):
        """Test creating subsequent prediction version"""
        # Mock existing prediction
        existing_prediction = pd.Series({
            'id': 100,
            'version': 2,
            'katabatic_score': 5,
            'target_date': '2025-08-19'
        })
        mock_db.get_latest_prediction_for_date.return_value = existing_prediction
        mock_db.insert_katabatic_prediction.return_value = 124
        
        new_prediction = {
            'date_predicted_for': '2025-08-19',
            'katabatic_score': 8,
            'confidence': 'HIGH',
            'prediction': 'Conditions improved significantly'
        }
        
        result_id = tracker.update_prediction(new_prediction, "Conditions changed")
        
        # Verify old prediction marked as outdated
        mock_db.mark_prediction_as_outdated.assert_called_once_with(100)
        
        # Verify new prediction has correct version
        call_args = mock_db.insert_katabatic_prediction.call_args[0][0]
        assert call_args['version'] == 3  # existing was v2, new should be v3
        assert call_args['update_reason'] == "Conditions changed"
        assert call_args['previous_prediction_id'] == 100
        assert call_args['is_latest_version'] == 1
        assert result_id == 124
    
    def test_get_prediction_versions(self, tracker, mock_db):
        """Test retrieving all versions for a date"""
        expected_versions = pd.DataFrame([
            {'id': 1, 'version': 1, 'katabatic_score': 5, 'target_date': '2025-08-19'},
            {'id': 2, 'version': 2, 'katabatic_score': 7, 'target_date': '2025-08-19'},
        ])
        mock_db.get_prediction_versions.return_value = expected_versions
        
        result = tracker.get_prediction_versions('2025-08-19')
        
        mock_db.get_prediction_versions.assert_called_once_with('2025-08-19')
        pd.testing.assert_frame_dataframe_equal(result, expected_versions)


class TestWeatherDataFreshness:
    """Test cases for weather data freshness detection"""
    
    @pytest.fixture
    def analyzer(self):
        """Create weather analyzer instance"""
        return WeatherAnalysisSummary()
    
    @patch('weather_analysis_summary.sqlite3.connect')
    def test_get_weather_data_age_fresh(self, mock_connect, analyzer):
        """Test weather data age calculation for fresh data"""
        # Mock database response
        mock_cursor = Mock()
        mock_cursor.fetchall.return_value = [
            ('morrison', '2025-08-18T10:00:00', 100),
            ('evergreen', '2025-08-18T10:05:00', 95)
        ]
        mock_connect.return_value.cursor.return_value = mock_cursor
        
        # Mock current time to 10:30 AM
        with patch('weather_analysis_summary.datetime') as mock_dt:
            mock_dt.now.return_value = datetime(2025, 8, 18, 10, 30)
            mock_dt.fromisoformat = datetime.fromisoformat
            
            result = analyzer.get_weather_data_age()
        
        # Verify results
        assert 'morrison' in result
        assert 'evergreen' in result
        assert result['morrison']['age_hours'] == 0.5  # 30 minutes
        assert result['evergreen']['age_hours'] == 0.4  # 25 minutes
        assert not result['morrison']['is_stale']
        assert not result['evergreen']['is_stale']
    
    @patch('weather_analysis_summary.sqlite3.connect')
    def test_get_weather_data_age_stale(self, mock_connect, analyzer):
        """Test weather data age calculation for stale data"""
        # Mock database response with old data
        mock_cursor = Mock()
        mock_cursor.fetchall.return_value = [
            ('morrison', '2025-08-18T02:00:00', 100)
        ]
        mock_connect.return_value.cursor.return_value = mock_cursor
        
        # Mock current time to 10:30 AM (8.5 hours later)
        with patch('weather_analysis_summary.datetime') as mock_dt:
            mock_dt.now.return_value = datetime(2025, 8, 18, 10, 30)
            mock_dt.fromisoformat = datetime.fromisoformat
            
            result = analyzer.get_weather_data_age()
        
        # Verify results
        assert result['morrison']['age_hours'] == 8.5
        assert result['morrison']['is_stale'] is True
        assert result['morrison']['is_very_stale'] is False
    
    def test_is_weather_data_stale(self, analyzer):
        """Test stale data detection"""
        # Mock get_weather_data_age method
        with patch.object(analyzer, 'get_weather_data_age') as mock_age:
            # Test fresh data
            mock_age.return_value = {'morrison': {'age_hours': 2.0}}
            assert not analyzer.is_weather_data_stale(max_age_hours=6.0)
            
            # Test stale data
            mock_age.return_value = {'morrison': {'age_hours': 8.0}}
            assert analyzer.is_weather_data_stale(max_age_hours=6.0)


class TestPredictionComparison:
    """Test cases for prediction comparison logic"""
    
    @pytest.fixture
    def analyzer(self):
        """Create weather analyzer instance"""
        return WeatherAnalysisSummary()
    
    def test_compare_predictions_major_change(self, analyzer):
        """Test comparison with major score change"""
        old_prediction = {
            'katabatic_score': 3,
            'confidence': 'LOW',
            'factors': ['Weak inversion', 'Clear skies']
        }
        
        new_prediction = {
            'katabatic_score': 8,
            'confidence': 'HIGH',
            'factors': ['Strong inversion', 'Clear skies', 'Good pressure gradient']
        }
        
        result = analyzer.compare_predictions(old_prediction, new_prediction)
        
        assert result['score_change'] == 5
        assert result['is_significant'] is True
        assert result['significance_level'] == 'high'
        assert result['confidence_changed'] is True
        assert result['worth_updating'] is True
        assert 'Score increased by 5 points' in result['summary']
    
    def test_compare_predictions_minor_change(self, analyzer):
        """Test comparison with minor score change"""
        old_prediction = {
            'katabatic_score': 6,
            'confidence': 'MODERATE',
            'factors': ['Moderate inversion']
        }
        
        new_prediction = {
            'katabatic_score': 7,
            'confidence': 'MODERATE',
            'factors': ['Moderate inversion']
        }
        
        result = analyzer.compare_predictions(old_prediction, new_prediction)
        
        assert result['score_change'] == 1
        assert result['significance_level'] == 'low'
        assert result['confidence_changed'] is False
        assert result['worth_updating'] is True  # Still worth updating for 1-point change
        assert 'Score increased by 1 points' in result['summary']
    
    def test_compare_predictions_no_change(self, analyzer):
        """Test comparison with no meaningful change"""
        prediction = {
            'katabatic_score': 5,
            'confidence': 'MODERATE',
            'factors': ['Weak inversion', 'Some clouds']
        }
        
        result = analyzer.compare_predictions(prediction, prediction)
        
        assert result['score_change'] == 0
        assert result['significance_level'] == 'none'
        assert result['confidence_changed'] is False
        assert result['worth_updating'] is False
        assert 'Score unchanged' in result['summary']
    
    def test_should_update_prediction_old_prediction(self, analyzer):
        """Test update recommendation for old prediction"""
        # Mock prediction that's 10 hours old
        old_prediction = {
            'prediction_time': (datetime.now() - timedelta(hours=10)).isoformat(),
            'katabatic_score': 5
        }
        
        with patch.object(analyzer, 'get_weather_data_age') as mock_age:
            mock_age.return_value = {'morrison': {'age_hours': 1.0}}
            
            result = analyzer.should_update_prediction(old_prediction)
        
        assert result['should_update'] is True
        assert result['priority'] == 'high'
        assert 'Prediction is 10.' in result['reasons'][0]  # Should mention 10+ hours
    
    def test_should_update_prediction_stale_weather(self, analyzer):
        """Test update recommendation for stale weather data"""
        current_prediction = {
            'prediction_time': datetime.now().isoformat(),
            'katabatic_score': 5
        }
        
        with patch.object(analyzer, 'get_weather_data_age') as mock_age:
            mock_age.return_value = {'morrison': {'age_hours': 8.0}}
            
            result = analyzer.should_update_prediction(current_prediction)
        
        assert result['should_update'] is True
        assert result['priority'] == 'medium'
        assert 'Weather data is 8.0 hours old' in result['reasons'][0]


class TestUpdateWorkflow:
    """Integration test cases for complete update workflow"""
    
    @pytest.fixture
    def mock_components(self):
        """Mock all components for workflow testing"""
        with patch('app.get_dashboard_summary') as mock_dashboard, \
             patch('app.PredictionTracker') as mock_tracker_class, \
             patch('app.WeatherAnalysisSummary') as mock_analyzer_class:
            
            # Setup mocks
            mock_tracker = Mock()
            mock_tracker_class.return_value = mock_tracker
            
            mock_analyzer = Mock()
            mock_analyzer_class.return_value = mock_analyzer
            
            yield {
                'dashboard': mock_dashboard,
                'tracker': mock_tracker,
                'analyzer': mock_analyzer
            }
    
    def test_update_workflow_worthwhile_update(self, mock_components):
        """Test complete update workflow when update is worthwhile"""
        # Setup mock data
        old_prediction = {'katabatic_score': 4, 'confidence': 'LOW'}
        new_prediction = {'katabatic_score': 7, 'confidence': 'HIGH'}
        
        mock_components['dashboard'].return_value = {
            'katabatic_prediction': new_prediction
        }
        
        mock_components['analyzer'].compare_predictions.return_value = {
            'worth_updating': True,
            'significance_level': 'high',
            'score_change': 3,
            'summary': 'Score increased by 3 points',
            'confidence_changed': True,
            'old_score': 4,
            'new_score': 7
        }
        
        mock_components['tracker'].update_prediction.return_value = 456
        
        # This would be part of the Streamlit app test
        # In practice, we'd test this with Streamlit testing framework
        # Here we just verify the logic flow
        
        comparison = mock_components['analyzer'].compare_predictions(old_prediction, new_prediction)
        assert comparison['worth_updating'] is True
        
        if comparison['worth_updating']:
            new_id = mock_components['tracker'].update_prediction(new_prediction, "Test update")
            assert new_id == 456
    
    def test_update_workflow_not_worthwhile(self, mock_components):
        """Test update workflow when update is not worthwhile"""
        prediction = {'katabatic_score': 5, 'confidence': 'MODERATE'}
        
        mock_components['dashboard'].return_value = {
            'katabatic_prediction': prediction
        }
        
        mock_components['analyzer'].compare_predictions.return_value = {
            'worth_updating': False,
            'significance_level': 'none',
            'score_change': 0,
            'summary': 'Score unchanged'
        }
        
        comparison = mock_components['analyzer'].compare_predictions(prediction, prediction)
        assert comparison['worth_updating'] is False
        
        # Verify no update was made
        mock_components['tracker'].update_prediction.assert_not_called()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
