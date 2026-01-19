"""SAP Read-Only Integration Client."""
import requests
import structlog
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import json

from backend.shared.models import SAPDataRequest, SAPDataResponse
from backend.shared.config import settings
from backend.shared.exceptions import SAPReadOnlyException, SAPUnavailableException

logger = structlog.get_logger()


class SAPClient:
    """
    SAP Read-Only Client.
    
    CRITICAL: This client ONLY supports read operations.
    Any write attempt will raise SAPReadOnlyException.
    """
    
    def __init__(self):
        self.base_url = settings.SAP_BASE_URL
        self.client_id = settings.SAP_CLIENT_ID
        self.client_secret = settings.SAP_CLIENT_SECRET
        self.timeout = settings.SAP_TIMEOUT
        self.cache_ttl = settings.SAP_CACHE_TTL
        self._cache: Dict[str, tuple] = {}  # key -> (data, timestamp)
        self._access_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None
    
    def get_stock_availability(self, product_id: str, warehouse: Optional[str] = None) -> SAPDataResponse:
        """Get stock availability (READ-ONLY)."""
        logger.info("fetching_stock", product_id=product_id, warehouse=warehouse)
        
        cache_key = f"stock:{product_id}:{warehouse or 'all'}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        try:
            token = self._get_access_token()
            url = f"{self.base_url}/api/stock/availability"
            params = {"product_id": product_id}
            if warehouse:
                params["warehouse"] = warehouse
            
            response = requests.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            result = SAPDataResponse(
                data=data,
                is_stale=False,
                cached_at=datetime.utcnow()
            )
            
            self._save_to_cache(cache_key, result)
            return result
            
        except requests.exceptions.RequestException as e:
            logger.error("sap_request_failed", error=str(e))
            # Return cached data if available, marked as stale
            cached = self._get_from_cache(cache_key, allow_stale=True)
            if cached:
                cached.is_stale = True
                return cached
            raise SAPUnavailableException(f"SAP request failed: {str(e)}")
    
    def get_order_status(self, order_id: str) -> SAPDataResponse:
        """Get order status (READ-ONLY)."""
        logger.info("fetching_order_status", order_id=order_id)
        
        cache_key = f"order:{order_id}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        try:
            token = self._get_access_token()
            url = f"{self.base_url}/api/orders/{order_id}/status"
            
            response = requests.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            result = SAPDataResponse(
                data=data,
                is_stale=False,
                cached_at=datetime.utcnow()
            )
            
            self._save_to_cache(cache_key, result)
            return result
            
        except requests.exceptions.RequestException as e:
            logger.error("sap_request_failed", error=str(e))
            cached = self._get_from_cache(cache_key, allow_stale=True)
            if cached:
                cached.is_stale = True
                return cached
            raise SAPUnavailableException(f"SAP request failed: {str(e)}")
    
    def get_delivery_status(self, delivery_id: str) -> SAPDataResponse:
        """Get delivery status (READ-ONLY)."""
        logger.info("fetching_delivery_status", delivery_id=delivery_id)
        
        cache_key = f"delivery:{delivery_id}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        try:
            token = self._get_access_token()
            url = f"{self.base_url}/api/deliveries/{delivery_id}/status"
            
            response = requests.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            result = SAPDataResponse(
                data=data,
                is_stale=False,
                cached_at=datetime.utcnow()
            )
            
            self._save_to_cache(cache_key, result)
            return result
            
        except requests.exceptions.RequestException as e:
            logger.error("sap_request_failed", error=str(e))
            cached = self._get_from_cache(cache_key, allow_stale=True)
            if cached:
                cached.is_stale = True
                return cached
            raise SAPUnavailableException(f"SAP request failed: {str(e)}")
    
    def _get_access_token(self) -> str:
        """Get OAuth access token."""
        # Check if token is still valid
        if self._access_token and self._token_expires_at:
            if datetime.utcnow() < self._token_expires_at:
                return self._access_token
        
        # Request new token
        token_url = f"{self.base_url}/oauth/token"
        response = requests.post(
            token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret
            },
            timeout=self.timeout
        )
        response.raise_for_status()
        
        token_data = response.json()
        self._access_token = token_data["access_token"]
        expires_in = token_data.get("expires_in", 3600)
        self._token_expires_at = datetime.utcnow() + timedelta(seconds=expires_in - 60)
        
        return self._access_token
    
    def _get_from_cache(self, key: str, allow_stale: bool = False) -> Optional[SAPDataResponse]:
        """Get data from cache."""
        if key not in self._cache:
            return None
        
        data, timestamp = self._cache[key]
        age = (datetime.utcnow() - timestamp).total_seconds()
        
        if age < self.cache_ttl:
            return data
        elif allow_stale:
            data.is_stale = True
            return data
        
        return None
    
    def _save_to_cache(self, key: str, data: SAPDataResponse):
        """Save data to cache."""
        self._cache[key] = (data, datetime.utcnow())
    
    # Explicit prevention of write operations
    def _prevent_write(self, operation: str):
        """Raise exception for any write attempt."""
        raise SAPReadOnlyException(
            f"Write operation '{operation}' is not allowed. SAP integration is read-only."
        )
    
    # Override any potential write methods to prevent accidental use
    def create_order(self, *args, **kwargs):
        """Prevented: Create order."""
        self._prevent_write("create_order")
    
    def update_order(self, *args, **kwargs):
        """Prevented: Update order."""
        self._prevent_write("update_order")
    
    def cancel_order(self, *args, **kwargs):
        """Prevented: Cancel order."""
        self._prevent_write("cancel_order")
    
    def adjust_stock(self, *args, **kwargs):
        """Prevented: Adjust stock."""
        self._prevent_write("adjust_stock")
