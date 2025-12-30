"""Application settings and configuration."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    database_url: str
    app_env: str = "development"
    log_level: str = "INFO"
    secret_key: str = "dev-secret-key-change-in-production"
    ip_hash_salt: str = "default-salt-change-in-production"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


settings = Settings()

