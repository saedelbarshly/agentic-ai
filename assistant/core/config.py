from functools import lru_cache
from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )
    
    
    COHERE_API_KEY: SecretStr
    COHERE_GENERATE_MODEL: str
    COHERE_EMBEDDING_MODEL: str
    COHERE_EMBEDDING_MODEL_SIZE: int
    
    
@lru_cache
def get_settings() -> Settings:
    return Settings()
    