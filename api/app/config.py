from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    seed_agent_email: str
    seed_agent_password: str
    seed_agent_display_name: str = "Agent"
    # Set true when the site is served over HTTPS so the session cookie is never sent in clear.
    cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
