import json
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    openai_api_key: str
    retell_api_key: str
    retell_webhook_secret: str = ""

    google_service_account_json: str
    google_calendar_id: str

    business_name: str = "Reformas y Diseños"
    business_timezone: str = "Europe/Madrid"

    database_url: str = "sqlite+aiosqlite:///./agent_data.db"
    secret_key: str = "dev_secret_key"

    openai_model: str = "gpt-4o-mini"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    def get_google_credentials_dict(self) -> dict:
        return json.loads(self.google_service_account_json)


settings = Settings()
