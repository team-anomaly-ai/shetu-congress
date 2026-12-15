"""Application settings, read from environment variables prefixed with SHETU_."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SHETU_", env_file=".env", extra="ignore")

    environment: Literal["local", "test", "production"] = "local"
    database_url: str = f"sqlite:///{API_ROOT / 'shetu.db'}"
    cors_origins: list[str] = ["http://localhost:3000"]
    # The public web app, linked from the API's status page.
    app_url: str = "https://shetu-congress.vercel.app"
    # Signs session tokens. If unset, a secret is derived from the database URL (itself a secret),
    # so tokens survive restarts without another variable to configure.
    session_secret: str | None = None
    session_hours: int = 12
    # One shared password for the synthetic demo accounts, shown on the sign-in page for judges.
    # A real deployment signs people in through the organization's identity provider instead.
    demo_password: str = "shetu-demo-2026"

    # Mandatory annual leave: days of one unbroken leave a person must take each year. The
    # figure comes from the organization's policy. For banks in Bangladesh, BRPD Circular No. 15 of
    # 25 Oct 2018 sets 10 uninterrupted days a year for branch employees (confirmed from the circular).
    mandatory_leave_days: int = 10

    # AI provider. "replay" serves recorded replies and never calls a network model.
    # "groq" and "local" both use the OpenAI-compatible chat API; "local" means a model running on
    # the organization's own machine (Ollama, LM Studio, llama.cpp, vLLM), so no data leaves it.
    ai_provider: Literal["gemini", "anthropic", "groq", "openrouter", "local", "replay"] = "replay"
    # Comma-separated providers to try, in order, when the main one fails.
    ai_fallback: str = ""
    ai_record: bool = False
    # One model call may take this long, and a whole step with its retry and backups this long.
    ai_timeout_seconds: float = 20
    ai_total_seconds: float = 45
    # A user operation that needs several steps (an interview reply reads, then asks) gets this
    # long in all. The browser gives up after 90 s.
    ai_operation_seconds: float = 80
    # A backup that costs money can be switched off, for a demonstration with no budget. Only a
    # backup is dropped: a provider chosen as the main one stays.
    ai_paid_fallback: bool = True
    ai_paid_providers: str = "anthropic"
    local_timeout_seconds: float = 600
    # For the offline demonstration: a question with no prepared reply fails instead of getting a
    # general one.
    replay_strict: bool = False
    replay_dir: Path = API_ROOT / "fixtures" / "replay"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    groq_api_key: str | None = None
    groq_model: str = "qwen/qwen3.8-27b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    # OpenRouter: one key, many models, same OpenAI-compatible chat API as Groq.
    openrouter_api_key: str | None = None
    openrouter_model: str = "google/gemini-3.8-flash"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    local_base_url: str = "http://localhost:11434/v1"
    local_model: str = "qwen3:4b"
    local_api_key: str = "local"

    # Contextual Retrieval for "Ask the handover": the model writes one line of context for each
    # passage, once per leave, and search reads it together with the passage. If that call fails,
    # search uses the passages alone.
    contextual_retrieval: bool = True
    # Embeddings for "Ask the handover": a meaning search that runs next to the keyword search, so a
    # reworded question still finds the right duty. "none" keeps keyword search only. "local" uses
    # the same Ollama server as the local chat model (no data leaves the machine); "openrouter"
    # sends the leave's passages to a hosted embedding model. Cosine scores sit on a different scale
    # for each model, so embedding_min_cosine is set after measuring (eval/retrieval_eval.py --shipped).
    embedding_provider: Literal["none", "local", "openrouter"] = "none"
    embedding_model_local: str = "bge-m3"
    embedding_model_openrouter: str = "openai/text-embedding-3-small"
    embedding_min_cosine: float = 0.5

    # Demo mode keeps the judge-facing conveniences: the list of demo accounts, the shared demo
    # password, "reset demo data" and "fast-forward to return". Turn it off for a real deployment,
    # which then needs SHETU_SESSION_SECRET and its own sign-in (an identity provider) in place of
    # the demo password.
    demo_mode: bool = True

    seed_on_startup: bool = True

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        # Managed Postgres providers hand out postgres:// or postgresql:// URLs.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
