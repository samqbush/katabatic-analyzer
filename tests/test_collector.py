"""
Unit tests for data collector module
"""
import pytest
from unittest.mock import Mock, patch
from datetime import datetime

from data_collector import EcowittCollector

class TestEcowittCollector:
    """Test cases for EcowittCollector class"""
    
    @pytest.fixture
    def mock_config(self):
        """Mock configuration for testing"""
        with patch('data_collector.validate_config'):
            with patch('data_collector.ECOWITT_CONFIG', {
                'application_key': 'test_app_key',
                'api_key': 'test_api_key',
                'device_mac': 'FF:FF:FF:FF:FF:FF',
                'base_url': 'https://api.ecowitt.net/api/v3',
                'timeout': 30,
                'cycle_type': '5min',
                'call_back': 'wind',
                'wind_speed_unitid': 9
            }):
                yield
    
    @pytest.fixture
    def collector(self, mock_config):
        """Create collector instance for testing"""
        return EcowittCollector()
    
    def test_collector_initialization(self, collector):
        """Test that collector initializes correctly"""
        assert collector.config is not None
        assert collector.session is not None
        assert collector.config['base_url'] == 'https://api.ecowitt.net/api/v3'
    
    def test_build_api_url(self, collector):
        """Test API URL building"""
        start_date = "2025-07-01 00:00:00"
        end_date = "2025-07-01 23:59:59"
        
        url = collector._build_api_url(start_date, end_date)
        
        assert 'device/history' in url
        assert 'application_key=test_app_key' in url
        assert 'api_key=test_api_key' in url
        assert 'start_date=2025-07-01 00:00:00' in url
        assert 'end_date=2025-07-01 23:59:59' in url
    
    def test_process_wind_data_empty(self, collector):
        """Test processing empty API response"""
        api_data = {'data': {}}
        result = collector._process_wind_data(api_data, "2025-07-01")
        
        assert isinstance(result, list)
        assert len(result) == 0
    
    @patch('data_collector.requests.Session.get')
    def test_api_request_success(self, mock_get, collector):
        """Test successful API request"""
        # Mock successful response
        mock_response = Mock()
        mock_response.json.return_value = {'code': 0, 'data': {'wind': {}}}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        result = collector._make_api_request("2025-07-01 00:00:00", "2025-07-01 23:59:59")
        
        assert result['code'] == 0
        mock_get.assert_called_once()
    
    @patch('data_collector.requests.Session.get')
    def test_api_request_error(self, mock_get, collector):
        """Test API request error handling"""
        # Mock error response
        mock_response = Mock()
        mock_response.json.return_value = {'code': 1, 'msg': 'API Error'}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        with pytest.raises(Exception) as exc_info:
            collector._make_api_request("2025-07-01 00:00:00", "2025-07-01 23:59:59")
        
        assert "API returned error code 1" in str(exc_info.value)