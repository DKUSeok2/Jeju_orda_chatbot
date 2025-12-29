from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://localhost/jeju_chatbot")
    
    # JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-here-change-in-production")
    ALGORITHM: str = "HS256" 
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30 * 24 * 60  # 30 days
    
    # CORS
    ALLOWED_ORIGINS: list = [
        "http://localhost:3000",
        "http://127.0.0.1:3000", 
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://192.168.219.106:3000",
        "http://192.168.219.106:8080",
        "*"  # 개발 환경에서 아이폰 접근 허용
    ]
    
    # Chatbot Integration
    CHATBOT_SERVICE_URL: str = "http://localhost:8001"
    
    # Email Settings
    EMAIL_HOST_USER: str = os.getenv("EMAIL_HOST_USER", "")  # Gmail 주소
    EMAIL_HOST_PASSWORD: str = os.getenv("EMAIL_HOST_PASSWORD", "")  # Gmail 앱 비밀번호
    
    # API Settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Jeju Travel Chatbot API"
    PROJECT_VERSION: str = "1.0.0"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

# Create global settings instance
settings = Settings()

# Database connection string for SQLAlchemy
SQLALCHEMY_DATABASE_URL = settings.DATABASE_URL 