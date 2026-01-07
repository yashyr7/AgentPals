from typing import List
from pydantic import BaseSettings

class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_JWT_SECRET: str
    SUPABASE_JWT_ALGORITHM: str
    QDRANT_URL: str
    QDRANT_API_KEY: str
    COHERE_API_KEY: str
    LLAMA_CLOUD_API_KEY: str
    ALLOW_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"

settings = Settings()
