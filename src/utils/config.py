"""Configuration management for the multi-agent system"""

import os
from pathlib import Path
from typing import Optional, Dict, Any
import yaml
from pydantic import BaseSettings
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

class Settings(BaseSettings):
    """Application settings from environment variables"""

    # Database
    DATABASE_URL: str = "postgresql://multi_agent:change_me_in_production@localhost:5432/multi_agent_dev"
    DATABASE_ECHO: bool = False

    # API Keys
    ANTHROPIC_API_KEY: Optional[str] = None

    # Ollama
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/multi_agent.log"

    # Resource Management
    VRAM_BUDGET_MB: int = 11000
    MAX_CONCURRENT_AGENTS: int = 2

    # Workflow
    MAX_ITERATIONS_PER_TASK: int = 3
    TASK_TIMEOUT_MINUTES: int = 30

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def load_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load YAML configuration file

    Args:
        config_path: Path to config file. If None, uses config/default.yaml

    Returns:
        Configuration dictionary
    """
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "config" / "default.yaml"

    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    return config


# Global config instances
settings = Settings()
yaml_config = load_config()

__all__ = ["Settings", "load_config", "settings", "yaml_config"]
