from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

CONFIG_DIR = Path.home() / ".wiki-agent"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class Config:
    vault_path: str = ""
    server_port: int = 17389
    db_path: str = str(CONFIG_DIR / "visits.db")
    screenshot_dir: str = str(CONFIG_DIR / "screenshots")
    screenshot_interval_seconds: int = 30
    claude_model: str = "claude-opus-4-7"
    default_lookback_minutes: int = 30
    max_text_chars: int = 8000
    privacy_blocklist: list[str] = field(default_factory=lambda: [
        "mail.google.com",
        "accounts.google.com",
        "calendar.google.com",
        "outlook.live.com",
        "outlook.office.com",
        "login.microsoftonline.com",
    ])


def load_config() -> Config:
    if not CONFIG_FILE.exists():
        return Config()
    data = json.loads(CONFIG_FILE.read_text())
    return Config(**{k: v for k, v in data.items() if k in Config.__dataclass_fields__})


def save_config(cfg: Config) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(asdict(cfg), indent=2))
