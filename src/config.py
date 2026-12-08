"""Centralized settings loaded from .env for the Campus Helpdesk Assistant."""

from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM settings
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:latest"
    ollama_embed_model: str = "nomic-embed-text"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Service endpoints
    a2a_server_host: str = "127.0.0.1"
    a2a_server_port: int = 8001
    a2a_server_url: str = "http://127.0.0.1:8001"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    backend_url: str = "http://127.0.0.1:8000"

    # n8n Webhooks
    n8n_base_url: str = "http://127.0.0.1:5678"
    n8n_enquiry_webhook_url: str = "http://127.0.0.1:5678/webhook/campus-enquiry"
    n8n_decision_webhook_url: str = "http://127.0.0.1:5678/webhook/campus-decision"

    # Workflow policy
    auto_send_standard_cases: bool = False

    # Email / Gmail SMTP + IMAP verification
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    imap_host: str = "imap.gmail.com"
    imap_port: int = 993
    gmail_user: str = ""
    gmail_app_password: str = ""
    test_inbox_email: str = ""
    test_inbox_imap_user: str = ""
    test_inbox_app_password: str = ""

    # Paths
    documents_dir: Path = ROOT_DIR / "data" / "documents"
    chroma_dir: Path = ROOT_DIR / "data" / "chroma_db"
    checkpoint_db_path: Path = ROOT_DIR / "data" / "checkpoints" / "campus_workflow.sqlite"
    runtime_log_dir: Path = ROOT_DIR / "data" / "runtime"
    n8n_files_dir: Path = ROOT_DIR / "n8n" / "files"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.documents_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    settings.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.runtime_log_dir.mkdir(parents=True, exist_ok=True)
    settings.n8n_files_dir.mkdir(parents=True, exist_ok=True)
    return settings
