from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Brahma Studio"
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://brahma:brahma@localhost:5432/brahma"
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    jwt_secret: str = Field(default="change-me")
    local_auth_disabled: bool = True
    llm_provider: str = "llama_cpp"
    llama_model_path: str = "models/model.gguf"
    llama_context_size: int = 8192
    llama_gpu_layers: int = 0
    workspace_root: str = "storage/workspaces"


@lru_cache
def get_settings() -> Settings:
    return Settings()
