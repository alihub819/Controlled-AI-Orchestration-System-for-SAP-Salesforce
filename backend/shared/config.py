"""Shared configuration management."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings."""
    
    # API Configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"
    DEBUG: bool = False
    
    # SAP Configuration (Read-Only)
    SAP_BASE_URL: str
    SAP_CLIENT_ID: str
    SAP_CLIENT_SECRET: str
    SAP_TIMEOUT: int = 30
    SAP_CACHE_TTL: int = 300  # 5 minutes
    
    # Salesforce Configuration
    SALESFORCE_INSTANCE_URL: str
    SALESFORCE_CLIENT_ID: str
    SALESFORCE_CLIENT_SECRET: str
    SALESFORCE_USERNAME: str
    SALESFORCE_PASSWORD: str
    SALESFORCE_SECURITY_TOKEN: Optional[str] = None
    
    # AI Configuration
    AI_MODEL_PROVIDER: str = "openai"  # openai, anthropic
    AI_API_KEY: str
    AI_MODEL: str = "gpt-4"
    AI_TEMPERATURE: float = 0.3
    AI_MAX_TOKENS: int = 2000
    
    # Confidence Thresholds
    CONFIDENCE_HIGH: float = 0.85
    CONFIDENCE_MEDIUM: float = 0.65
    CONFIDENCE_LOW: float = 0.0
    
    # Database
    DATABASE_URL: str = "postgresql://user:pass@localhost:5432/audit_db"
    DATABASE_ECHO: bool = False
    
    # Redis (for caching)
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Security
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Audit Logging
    AUDIT_LOG_ENCRYPTION_KEY: Optional[str] = None
    AUDIT_LOG_RETENTION_DAYS: int = 2555  # 7 years
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
