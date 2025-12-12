import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings


env_path = Path(__file__).parent.parent / "config" / ".env"
load_dotenv(env_path)


class DatabricksSettings(BaseSettings):
    host: str = Field(default="")
    http_path: str = Field(default="")
    token: str = Field(default="")
    catalog: str = Field(default="")
    schema_name: str = Field(default="", alias="schema")
    table: str = Field(default="apps")


class APISettings(BaseSettings):
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    debug: bool = Field(default=False)


class Settings(BaseSettings):
    databricks: DatabricksSettings = Field(default_factory=DatabricksSettings)
    api: APISettings = Field(default_factory=APISettings)


def _expand_env_vars(config: dict) -> dict:
    """Recursively expand environment variables in config values."""
    result = {}
    for key, value in config.items():
        if isinstance(value, dict):
            result[key] = _expand_env_vars(value)
        elif isinstance(value, str) and value.startswith("${") and value.endswith("}"):
            env_var = value[2:-1]
            result[key] = os.getenv(env_var, "")
        else:
            result[key] = value
    return result


def load_config_from_yaml(config_path: Path | None = None) -> dict:
    """Load configuration from YAML file with environment variable expansion."""
    if config_path is None:
        config_path = Path(__file__).parent.parent / "config" / "settings.yaml"

    if not config_path.exists():
        return {}

    with open(config_path) as f:
        config = yaml.safe_load(f)

    return _expand_env_vars(config)


@lru_cache
def get_settings() -> Settings:
    """Get application settings from config file and environment variables."""
    config = load_config_from_yaml()

    databricks_config = config.get("databricks", {})
    api_config = config.get("api", {})

    return Settings(
        databricks=DatabricksSettings(**databricks_config),
        api=APISettings(**api_config),
    )
