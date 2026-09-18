# app/core/config.py
import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Zyncro API"
    BASE_DOMAIN: str = os.getenv("BASE_DOMAIN", "usezyncro.com")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/zyncro_db")

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()