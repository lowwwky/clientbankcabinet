from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import BaseModel, PostgresDsn

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

class RedisSettings(BaseModel):
    url: str = "redis://localhost:6379/0"


class AuthSettings(BaseModel):
    cookie_name: str = "bank_session"
    lifetime_seconds: int = 3600
    cookie_secure: bool = False

class DbSettings(BaseModel):
    url: PostgresDsn
    # Абсолютно всего должно быть False.
    echo: bool = False
    echo_pool: bool = False
    pool_size: int = 50
    max_overflow: int = 10

    naming_convention: dict[str,str] = {
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s"
    }


class RunConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000

class ApiPrefix(BaseModel):
    prefix: str = "/api"

class Settings(BaseSettings):
    db: DbSettings
    run: RunConfig = RunConfig()
    api: ApiPrefix = ApiPrefix()
    redis: RedisSettings = RedisSettings()
    auth: AuthSettings = AuthSettings()
    model_config =  SettingsConfigDict(
        env_file= (
            ROOT_DIR / ".env",
            ROOT_DIR / ".env.template",
        ),
        extra="ignore",
        case_sensitive=False,
        env_nested_delimiter="__",
        env_prefix="APP_CONFIG__",
    )


settings = Settings()
