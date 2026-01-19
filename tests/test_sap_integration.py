"""Tests for SAP read-only integration."""
import pytest
from unittest.mock import Mock, patch
from backend.sap_integration.sap_client import SAPClient
from backend.shared.exceptions import SAPReadOnlyException, SAPUnavailableException


@pytest.fixture
def sap_client():
    """Create SAP client instance."""
    client = SAPClient()
    client.base_url = "https://test-sap.com"
    client.client_id = "test_client"
    client.client_secret = "test_secret"
    return client


def test_sap_read_only_enforcement(sap_client):
    """Test that write operations are prevented."""
    with pytest.raises(SAPReadOnlyException):
        sap_client.create_order()
    
    with pytest.raises(SAPReadOnlyException):
        sap_client.update_order("123")
    
    with pytest.raises(SAPReadOnlyException):
        sap_client.cancel_order("123")
    
    with pytest.raises(SAPReadOnlyException):
        sap_client.adjust_stock("prod_123", 10)


@patch('backend.sap_integration.sap_client.requests.get')
def test_get_order_status_success(mock_get, sap_client):
    """Test successful order status retrieval."""
    mock_response = Mock()
    mock_response.json.return_value = {
        "order_id": "123",
        "status": "shipped",
        "delivery_date": "2024-01-15"
    }
    mock_response.raise_for_status = Mock()
    mock_get.return_value = mock_response
    
    # Mock token
    with patch.object(sap_client, '_get_access_token', return_value='test_token'):
        result = sap_client.get_order_status("123")
        
        assert result.data["order_id"] == "123"
        assert result.data["status"] == "shipped"
        assert result.is_stale is False


@patch('backend.sap_integration.sap_client.requests.get')
def test_get_order_status_unavailable(mock_get, sap_client):
    """Test handling of SAP unavailability."""
    import requests
    mock_get.side_effect = requests.exceptions.RequestException("Connection failed")
    
    with patch.object(sap_client, '_get_access_token', return_value='test_token'):
        with pytest.raises(SAPUnavailableException):
            sap_client.get_order_status("123")
