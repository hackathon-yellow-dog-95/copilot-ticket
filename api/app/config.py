from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    seed_agent_email: str
    seed_agent_password: str
    seed_agent_display_name: str = "Agent"


@lru_cache
def get_settings() -> Settings:
    return Settings()
