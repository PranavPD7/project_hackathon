"""
Central configuration — reads all values from .env
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from functools import lru_cache

# Force-load .env into os.environ BEFORE Settings is instantiated
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ENV_FILE, override=True)


class Settings(BaseSettings):
    # Azure OpenAI
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment_name: str = "gpt-4o"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_api_version: str = "2024-02-15-preview"

    # PostgreSQL
    database_url: str = "postgresql://postgres:password@localhost:5432/workflow_assistant"

    # Microsoft Graph API
    ms_tenant_id: str = ""
    ms_client_id: str = ""
    ms_client_secret: str = ""
    ms_graph_scope: str = "https://graph.microsoft.com/.default"

    # FastAPI
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    secret_key: str = "change_me"

    # Streamlit
    backend_url: str = "http://localhost:8000"

    # Scheduling thresholds
    deadline_risk_threshold: float = 0.75
    escalation_repeat_count: int = 2
    emergency_priority_score: float = 0.90

    # Proxy (HPE corporate network)
    https_proxy: str = ""
    http_proxy: str = ""

    class Config:
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    # Apply proxy immediately so OpenAI SDK picks it up at client creation time
    if settings.https_proxy:
        os.environ["HTTPS_PROXY"] = settings.https_proxy
        os.environ["HTTP_PROXY"] = settings.https_proxy
    return settings
