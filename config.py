import os
from dotenv import load_dotenv

load_dotenv()

# Retell
RETELL_API_KEY: str = os.getenv("RETELL_API_KEY", "")

# OpenAI
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Google Calendar
GOOGLE_CALENDAR_ID: str = os.getenv("GOOGLE_CALENDAR_ID", "primary")
GOOGLE_SERVICE_ACCOUNT_FILE: str = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials.json")

# Base de datos
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./correosmartia.db")

# Servidor
HOST: str = os.getenv("HOST", "0.0.0.0")
PORT: int = int(os.getenv("PORT", "8080"))
