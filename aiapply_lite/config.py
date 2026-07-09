"""Central configuration for aiapply_lite.

All settings are read from environment variables (optionally loaded from a
local ``.env`` file) so the app runs fully locally by default and can be
pointed at cloud services later without code changes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv is optional
    pass


PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "data"
PROMPTS_DIR = PACKAGE_DIR / "prompts"


def _env(name: str, default: str) -> str:
    value = os.environ.get(name)
    return value if value else default


@dataclass
class Settings:
    """Runtime settings, resolved once from the environment."""

    # --- LLM (local Ollama by default) ---
    ollama_base_url: str = field(default_factory=lambda: _env("OLLAMA_BASE_URL", "http://localhost:11434"))
    llm_model: str = field(default_factory=lambda: _env("AIAPPLY_LLM_MODEL", "qwen2.5:3b"))
    embed_model: str = field(default_factory=lambda: _env("AIAPPLY_EMBED_MODEL", "nomic-embed-text"))
    llm_timeout: int = field(default_factory=lambda: int(_env("AIAPPLY_LLM_TIMEOUT", "120")))

    # --- Job data sources ---
    # Comma-separated list; supported: remotive, remoteok, adzuna, mock
    job_sources: str = field(default_factory=lambda: _env("AIAPPLY_JOB_SOURCES", "remotive,remoteok"))
    adzuna_app_id: str = field(default_factory=lambda: _env("ADZUNA_APP_ID", ""))
    adzuna_app_key: str = field(default_factory=lambda: _env("ADZUNA_APP_KEY", ""))
    adzuna_country: str = field(default_factory=lambda: _env("ADZUNA_COUNTRY", "gb"))

    # --- Web search for company research (optional) ---
    tavily_api_key: str = field(default_factory=lambda: _env("TAVILY_API_KEY", ""))

    # --- Gmail (application-status sync via Gmail API, read-only) ---
    gmail_credentials_path: str = field(
        default_factory=lambda: _env("GMAIL_CREDENTIALS_PATH", str(DATA_DIR / "gmail_credentials.json"))
    )
    gmail_token_path: str = field(
        default_factory=lambda: _env("GMAIL_TOKEN_PATH", str(DATA_DIR / "gmail_token.json"))
    )
    gmail_max_results: int = field(default_factory=lambda: int(_env("GMAIL_MAX_RESULTS", "50")))
    gmail_query: str = field(
        default_factory=lambda: _env(
            "GMAIL_QUERY",
            "newer_than:90d category:primary",
        )
    )

    # --- IMAP (simpler email sync: address + App Password, no OAuth) ---
    imap_host: str = field(default_factory=lambda: _env("IMAP_HOST", "imap.gmail.com"))
    imap_port: int = field(default_factory=lambda: int(_env("IMAP_PORT", "993")))
    imap_user: str = field(default_factory=lambda: _env("IMAP_USER", ""))
    imap_password: str = field(default_factory=lambda: _env("IMAP_PASSWORD", ""))
    imap_mailbox: str = field(default_factory=lambda: _env("IMAP_MAILBOX", "INBOX"))
    imap_days: int = field(default_factory=lambda: int(_env("IMAP_DAYS", "90")))

    # --- Storage ---
    data_dir: Path = field(default_factory=lambda: Path(_env("AIAPPLY_DATA_DIR", str(DATA_DIR))))

    @property
    def job_source_list(self) -> list[str]:
        return [s.strip().lower() for s in self.job_sources.split(",") if s.strip()]

    @property
    def adzuna_enabled(self) -> bool:
        return bool(self.adzuna_app_id and self.adzuna_app_key)

    @property
    def tavily_enabled(self) -> bool:
        return bool(self.tavily_api_key)

    @property
    def gmail_configured(self) -> bool:
        """True if OAuth client credentials or a cached token exist on disk."""
        return Path(self.gmail_credentials_path).exists() or Path(self.gmail_token_path).exists()

    @property
    def imap_enabled(self) -> bool:
        return bool(self.imap_user and self.imap_password)

    @property
    def email_sync_backend(self) -> str:
        """Which mailbox backend is available: 'imap', 'gmail', or ''."""
        if self.imap_enabled:
            return "imap"
        if self.gmail_configured:
            return "gmail"
        return ""


settings = Settings()
