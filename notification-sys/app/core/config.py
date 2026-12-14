from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    APP_NAME: str = "notification-sys"
    DEBUG: bool = False

    DATABASE_URL: str
    SQL_ECHO: bool = False                     # true = log every SQL statement

    POSTGRES_USERNAME: Optional[str] = None
    POSTGRES_PASSWORD: Optional[str] = None
    POSTGRES_HOST: Optional[str] = None
    POSTGRES_PORT: Optional[int] = None

    # --- RabbitMQ ---
    RABBITMQ_URL: str                          # required: amqp://user:pass@host:5672/
    RABBITMQ_QUEUE: str = "notifications"      # the one queue for every channel

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
