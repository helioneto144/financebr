"""Load/save ~/.financebr/config.json"""
import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path.home() / ".financebr"
CONFIG_FILE = CONFIG_DIR / "config.json"
DB_FILE = CONFIG_DIR / "financebr.db"

DEFAULT_CONFIG: dict[str, Any] = {
    "email": "",
    "groq_api_key": "",
    "sync_interval_minutes": 60,
    "port": 5666,
    "cookies": [],
}


def ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict[str, Any]:
    ensure_config_dir()
    if not CONFIG_FILE.exists():
        return dict(DEFAULT_CONFIG)
    with open(CONFIG_FILE) as f:
        data = json.load(f)
    return {**DEFAULT_CONFIG, **data}


def save_config(config: dict[str, Any]) -> None:
    ensure_config_dir()
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def get(key: str, default: Any = None) -> Any:
    return load_config().get(key, default)


def set_value(key: str, value: Any) -> None:
    config = load_config()
    config[key] = value
    save_config(config)
